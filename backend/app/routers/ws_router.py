"""
WebSocket router — handles the /api/ws endpoint.

Authentication: token is passed as a query parameter (?token=<jwt>).
The connection is closed with code 4001 (unauthorized) if the token is missing,
invalid, expired, or the user doesn't exist.

Message loop:
- Parses each incoming frame into a WSMessage envelope.
- Dispatches based on type to the appropriate handler.
- DB sessions are opened FRESH per event/dispatch (and per connect/disconnect call),
  ensuring no long-lived AsyncSession or DB pool connection is held idle during the loop.
- Sends ERROR events back to the specific connection on protocol/validation failures
  without terminating the loop (so one bad frame doesn't kill the session).
"""
import logging
from typing import Any

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.core.security import decode_token, InvalidTokenError
from app.db.session import async_session_maker
from app.models.user import User
from app.models.conversation_participant import ConversationParticipant
from app.ws.protocol import (
    WSMessage,
    WSEventType,
    MessageSendPayload,
    MessageAckPayload,
    MessageNewPayload,
    MessageStatusPayload,
    TypingPayload,
    MessageReadPayload,
    ErrorPayload,
)
from app.ws.manager import manager
from app.ws import typing_tracker
from app.services import message_service

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _error(code: str, msg: str) -> WSMessage:
    return WSMessage.from_payload(WSEventType.ERROR, ErrorPayload(code=code, message=msg))


async def _get_user(db: AsyncSession, user_id: int) -> User | None:
    result = await db.execute(select(User).where(User.id == user_id))
    return result.scalar_one_or_none()


async def _is_active_participant(db: AsyncSession, conversation_id: int, user_id: int) -> bool:
    result = await db.execute(
        select(ConversationParticipant).where(
            ConversationParticipant.conversation_id == conversation_id,
            ConversationParticipant.user_id == user_id,
            ConversationParticipant.left_at.is_(None),
        )
    )
    return result.scalar_one_or_none() is not None


# ---------------------------------------------------------------------------
# Dispatch handlers
# ---------------------------------------------------------------------------

async def _handle_message_send(
    raw_payload: dict[str, Any],
    sender_id: int,
    websocket: WebSocket,
    db: AsyncSession,
) -> None:
    try:
        payload = MessageSendPayload(**raw_payload)
    except Exception as exc:
        await manager.send_to_connection(websocket, _error("INVALID_PAYLOAD", str(exc)))
        return

    # Authorization: sender must be an active participant
    if not await _is_active_participant(db, payload.conversation_id, sender_id):
        await manager.send_to_connection(websocket, _error(
            "NOT_A_PARTICIPANT",
            f"You are not an active participant in conversation {payload.conversation_id}",
        ))
        return

    # Persist message
    msg = await message_service.create_message(
        db, payload.conversation_id, sender_id, payload.content
    )

    # 1. Send MESSAGE_ACK to the originating connection only
    ack = WSMessage.from_payload(
        WSEventType.MESSAGE_ACK,
        MessageAckPayload(
            client_temp_id=payload.client_temp_id,
            message_id=msg.id,
            created_at=msg.created_at,
        ),
    )
    await manager.send_to_connection(websocket, ack)

    # 2. Broadcast MESSAGE_NEW to all OTHER participants (online ones will receive it;
    #    offline ones will pick it up via REST on next login — no-op in send_to_user)
    new_msg = WSMessage.from_payload(
        WSEventType.MESSAGE_NEW,
        MessageNewPayload(
            id=msg.id,
            conversation_id=msg.conversation_id,
            sender_id=sender_id,
            content=msg.content,
            created_at=msg.created_at,
            client_temp_id=None,  # not echoed with temp_id to recipients
        ),
    )
    await manager.broadcast_to_conversation(
        payload.conversation_id, new_msg, db, exclude_user_id=sender_id
    )

    # 3. Echo MESSAGE_NEW to sender's OTHER connections (e.g. second tab)
    #    Include client_temp_id so those tabs can reconcile the optimistic UI update.
    other_conns = manager.get_connections(sender_id) - {websocket}
    if other_conns:
        new_msg_with_temp = WSMessage.from_payload(
            WSEventType.MESSAGE_NEW,
            MessageNewPayload(
                id=msg.id,
                conversation_id=msg.conversation_id,
                sender_id=sender_id,
                content=msg.content,
                created_at=msg.created_at,
                client_temp_id=payload.client_temp_id,
            ),
        )
        for other_ws in other_conns:
            await manager.send_to_connection(other_ws, new_msg_with_temp)

    # 4. Create DELIVERED receipts for online recipients, then send MESSAGE_STATUS back to sender
    delivered_to = await message_service.mark_delivered_for_online_recipients(
        db, msg, manager
    )
    for uid in delivered_to:
        status_msg = WSMessage.from_payload(
            WSEventType.MESSAGE_STATUS,
            MessageStatusPayload(
                message_id=msg.id,
                user_id=uid,
                status="delivered",
            ),
        )
        await manager.send_to_user(sender_id, status_msg)


async def _handle_typing(
    event_type: WSEventType,
    raw_payload: dict[str, Any],
    sender_id: int,
    websocket: WebSocket,
    db: AsyncSession,
) -> None:
    # Client sends only conversation_id; server fills in user_id authoritatively
    conversation_id = raw_payload.get("conversation_id")
    if not isinstance(conversation_id, int):
        await manager.send_to_connection(websocket, _error("INVALID_PAYLOAD", "conversation_id is required"))
        return

    try:
        payload = TypingPayload(conversation_id=conversation_id, user_id=sender_id)
    except Exception as exc:
        await manager.send_to_connection(websocket, _error("INVALID_PAYLOAD", str(exc)))
        return

    if not await _is_active_participant(db, payload.conversation_id, sender_id):
        await manager.send_to_connection(websocket, _error(
            "NOT_A_PARTICIPANT",
            f"You are not a participant in conversation {payload.conversation_id}",
        ))
        return

    if event_type == WSEventType.TYPING_START:
        typing_tracker.start_typing(payload.conversation_id, sender_id)
    else:
        typing_tracker.stop_typing(payload.conversation_id, sender_id)

    # Broadcast to everyone else in the conversation (not the sender)
    msg = WSMessage.from_payload(event_type, payload)
    await manager.broadcast_to_conversation(
        payload.conversation_id, msg, db, exclude_user_id=sender_id
    )


async def _handle_message_read(
    raw_payload: dict[str, Any],
    reader_id: int,
    websocket: WebSocket,
    db: AsyncSession,
) -> None:
    try:
        payload = MessageReadPayload(**raw_payload)
    except Exception as exc:
        await manager.send_to_connection(websocket, _error("INVALID_PAYLOAD", str(exc)))
        return

    if not await _is_active_participant(db, payload.conversation_id, reader_id):
        await manager.send_to_connection(websocket, _error(
            "NOT_A_PARTICIPANT",
            f"You are not a participant in conversation {payload.conversation_id}",
        ))
        return

    highest_msg_id = await message_service.mark_messages_read(
        db, payload.conversation_id, reader_id, payload.up_to_message_id
    )
    if highest_msg_id > 0:
        # Broadcast MESSAGE_STATUS(read) so senders see the read receipt checkmark
        status_msg = WSMessage.from_payload(
            WSEventType.MESSAGE_STATUS,
            MessageStatusPayload(
                message_id=highest_msg_id,
                user_id=reader_id,
                status="read",
            ),
        )
        await manager.broadcast_to_conversation(
            payload.conversation_id, status_msg, db, exclude_user_id=reader_id
        )


# ---------------------------------------------------------------------------
# Main WebSocket endpoint
# ---------------------------------------------------------------------------

@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    # 1. Extract and validate token BEFORE accepting the connection
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=4001)
        return

    try:
        payload = decode_token(token)
    except InvalidTokenError:
        await websocket.close(code=4001)
        return

    if payload.get("type") != "access":
        await websocket.close(code=4001)
        return

    user_id_str = payload.get("sub")
    if not user_id_str:
        await websocket.close(code=4001)
        return
    user_id = int(user_id_str)

    # 2. Verify user exists in a short-lived DB session
    async with async_session_maker() as db:
        user = await _get_user(db, user_id)
        if user is None:
            await websocket.close(code=4001)
            return

    # 3. Accept and register connection in a short-lived DB session
    async with async_session_maker() as db:
        await manager.connect(user_id, websocket, db)

    # 4. Receive loop — NO outer DB session held open while idle
    try:
        while True:
            try:
                raw = await websocket.receive_json()
                msg = WSMessage(**raw)
            except WebSocketDisconnect:
                raise  # propagate to outer handler
            except Exception as exc:
                logger.warning("WS parse error from user %d: %s", user_id, exc)
                await manager.send_to_connection(
                    websocket, _error("PARSE_ERROR", f"Could not parse message: {exc}")
                )
                continue

            t = msg.type
            p = msg.payload

            # Open a fresh DB session scoped strictly to this received event
            if t == WSEventType.MESSAGE_SEND:
                async with async_session_maker() as db:
                    await _handle_message_send(p, user_id, websocket, db)
            elif t in (WSEventType.TYPING_START, WSEventType.TYPING_STOP):
                async with async_session_maker() as db:
                    await _handle_typing(t, p, user_id, websocket, db)
            elif t == WSEventType.MESSAGE_READ:
                async with async_session_maker() as db:
                    await _handle_message_read(p, user_id, websocket, db)
            else:
                await manager.send_to_connection(
                    websocket, _error("UNKNOWN_EVENT", f"Unhandled event type: {t}")
                )

    except WebSocketDisconnect:
        logger.info("User %d WebSocket disconnected", user_id)
    except Exception as exc:
        logger.exception("Unexpected error in WS loop for user %d: %s", user_id, exc)
    finally:
        # Disconnect & update presence in a fresh short-lived DB session
        async with async_session_maker() as db:
            await manager.disconnect(user_id, websocket, db)
