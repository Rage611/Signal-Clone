"""
Typing state tracker — pure in-memory, no DB.

Tracks which users are currently typing in which conversations, with automatic
expiry: if a user disappears (crash/disconnect) without sending TYPING_STOP,
the background task cleans them up and sends a synthetic TYPING_STOP broadcast
after TYPING_TIMEOUT_SECONDS of inactivity.
"""
import asyncio
import logging
from datetime import datetime, timezone
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from app.ws.manager import ConnectionManager

logger = logging.getLogger(__name__)

TYPING_TIMEOUT_SECONDS = 5
CLEANUP_INTERVAL_SECONDS = 2

# (conversation_id, user_id) → timestamp of last TYPING_START
_typing_state: dict[tuple[int, int], datetime] = {}


def start_typing(conversation_id: int, user_id: int) -> None:
    """Record that user_id is typing in conversation_id."""
    _typing_state[(conversation_id, user_id)] = datetime.now(tz=timezone.utc)


def stop_typing(conversation_id: int, user_id: int) -> None:
    """Remove typing state for this (conversation, user) pair."""
    _typing_state.pop((conversation_id, user_id), None)


async def typing_expiry_task(mgr: "ConnectionManager") -> None:
    """
    Background task: runs every CLEANUP_INTERVAL_SECONDS.
    Any typing entry older than TYPING_TIMEOUT_SECONDS is treated as an implicit
    TYPING_STOP — the entry is removed and a synthetic TYPING_STOP is broadcast
    to the conversation. This ensures senders who disconnect without sending
    TYPING_STOP do not leave a persistent typing indicator on the receiver's UI.

    This task is started in the FastAPI lifespan handler.
    """
    from app.ws.protocol import WSMessage, WSEventType, TypingPayload
    from app.db.session import async_session_maker

    logger.info("Typing expiry background task started")
    while True:
        await asyncio.sleep(CLEANUP_INTERVAL_SECONDS)
        now = datetime.now(tz=timezone.utc)
        expired = [
            (conv_id, uid)
            for (conv_id, uid), ts in list(_typing_state.items())
            if (now - ts).total_seconds() > TYPING_TIMEOUT_SECONDS
        ]
        for conv_id, uid in expired:
            stop_typing(conv_id, uid)
            logger.debug("Implicit TYPING_STOP: user %d in conversation %d", uid, conv_id)
            try:
                async with async_session_maker() as db:
                    msg = WSMessage.from_payload(
                        WSEventType.TYPING_STOP,
                        TypingPayload(conversation_id=conv_id, user_id=uid),
                    )
                    await mgr.broadcast_to_conversation(conv_id, msg, db, exclude_user_id=uid)
            except Exception as exc:
                logger.warning("Error broadcasting implicit TYPING_STOP: %s", exc)
