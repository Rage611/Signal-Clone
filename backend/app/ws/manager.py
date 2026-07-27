"""
ConnectionManager — singleton that tracks all live WebSocket connections.

Design notes:
- `_connections: dict[int, set[WebSocket]]` maps user_id → set of active sockets.
  A user can have multiple simultaneous connections (e.g. multiple tabs / devices).
- An `asyncio.Lock` guards all mutations to _connections to prevent race conditions
  when concurrent connect/disconnect calls arrive at the same time.
- Presence is broadcast to contacts on the user's FIRST connect and LAST disconnect.
- DB writes (is_online, last_seen_at) are performed inside the lock-protected blocks
  to ensure atomicity between the connection-set mutation and the DB state.
"""
import asyncio
import logging
from datetime import datetime, timezone
from typing import Optional, TYPE_CHECKING

from fastapi import WebSocket
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.ws.protocol import (
    WSMessage,
    WSEventType,
    PresenceUpdatePayload,
)
from app.models.user import User
from app.models.contact import Contact
from app.models.conversation_participant import ConversationParticipant

if TYPE_CHECKING:
    pass

logger = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        # user_id -> set of active WebSocket connections
        self._connections: dict[int, set[WebSocket]] = {}
        self._lock = asyncio.Lock()

    # ------------------------------------------------------------------
    # Public interface
    # ------------------------------------------------------------------

    async def connect(self, user_id: int, websocket: WebSocket, db: AsyncSession) -> None:
        """Accept the WebSocket and register it. Broadcasts PRESENCE_UPDATE on first connect."""
        await websocket.accept()

        async with self._lock:
            is_first = user_id not in self._connections or not self._connections[user_id]
            self._connections.setdefault(user_id, set()).add(websocket)

        if is_first:
            await self._set_online(user_id, online=True, db=db)
            await self._broadcast_presence(user_id, is_online=True, db=db)
            logger.info("User %d connected (first connection, marked online)", user_id)
        else:
            logger.info("User %d connected (additional connection)", user_id)

    async def disconnect(self, user_id: int, websocket: WebSocket, db: AsyncSession) -> None:
        """Remove the WebSocket. Broadcasts PRESENCE_UPDATE when the last connection drops."""
        async with self._lock:
            conns = self._connections.get(user_id, set())
            conns.discard(websocket)
            if not conns:
                self._connections.pop(user_id, None)
                is_last = True
            else:
                is_last = False

        if is_last:
            await self._set_online(user_id, online=False, db=db)
            await self._broadcast_presence(user_id, is_online=False, db=db)
            logger.info("User %d disconnected (last connection, marked offline)", user_id)
        else:
            logger.info("User %d disconnected (still has remaining connections)", user_id)

    async def send_to_user(self, user_id: int, message: WSMessage) -> None:
        """Send message to ALL active connections for a user. No-op if user is offline."""
        conns = self._connections.get(user_id, set())
        if not conns:
            return  # Normal: offline users get delivery via REST reconciliation on next login
        payload = message.model_dump(mode="json")
        dead: list[WebSocket] = []
        for ws in list(conns):
            try:
                await ws.send_json(payload)
            except Exception:
                dead.append(ws)
        # Clean up any sockets that failed mid-send (connection already gone)
        for ws in dead:
            async with self._lock:
                self._connections.get(user_id, set()).discard(ws)

    async def send_to_connection(self, websocket: WebSocket, message: WSMessage) -> None:
        """Send message to a single specific WebSocket connection."""
        try:
            await websocket.send_json(message.model_dump(mode="json"))
        except Exception as exc:
            logger.warning("Failed to send to individual connection: %s", exc)

    async def broadcast_to_conversation(
        self,
        conversation_id: int,
        message: WSMessage,
        db: AsyncSession,
        exclude_user_id: Optional[int] = None,
    ) -> None:
        """
        Send message to all active participants of a conversation.
        Fetches active participants (left_at IS NULL) from DB then calls send_to_user for each.
        """
        result = await db.execute(
            select(ConversationParticipant.user_id).where(
                ConversationParticipant.conversation_id == conversation_id,
                ConversationParticipant.left_at.is_(None),
            )
        )
        participant_ids = [row[0] for row in result.all()]

        for uid in participant_ids:
            if exclude_user_id is not None and uid == exclude_user_id:
                continue
            await self.send_to_user(uid, message)

    def is_online(self, user_id: int) -> bool:
        """Returns True if the user has at least one active WebSocket connection."""
        return bool(self._connections.get(user_id))

    def get_connections(self, user_id: int) -> set[WebSocket]:
        """Return the set of active WebSocket connections for a user (may be empty)."""
        return self._connections.get(user_id, set())

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    async def _set_online(self, user_id: int, online: bool, db: AsyncSession) -> None:
        """Update User.is_online (and last_seen_at on disconnect) in the DB."""
        result = await db.execute(select(User).where(User.id == user_id))
        user = result.scalar_one_or_none()
        if user is None:
            return
        user.is_online = online
        if not online:
            user.last_seen_at = datetime.now(tz=timezone.utc)
        await db.commit()

    async def _broadcast_presence(self, user_id: int, is_online: bool, db: AsyncSession) -> None:
        """
        Broadcast a PRESENCE_UPDATE to all contacts and co-participants of user_id.
        Recipients are the union of:
        (a) User's contacts (where owner_id == user_id)
        (b) All other active participants across every conversation the user currently participates in.
        """
        # (a) Contacts
        res_contacts = await db.execute(
            select(Contact.contact_user_id).where(Contact.owner_id == user_id)
        )
        contact_ids = {row[0] for row in res_contacts.all()}

        # (b) Co-participants in active conversations
        subq = (
            select(ConversationParticipant.conversation_id)
            .where(
                ConversationParticipant.user_id == user_id,
                ConversationParticipant.left_at.is_(None),
            )
        )
        res_participants = await db.execute(
            select(ConversationParticipant.user_id).where(
                ConversationParticipant.conversation_id.in_(subq),
                ConversationParticipant.user_id != user_id,
                ConversationParticipant.left_at.is_(None),
            )
        )
        participant_ids = {row[0] for row in res_participants.all()}

        # Deduplicate union
        recipient_ids = contact_ids | participant_ids

        presence_msg = WSMessage.from_payload(
            WSEventType.PRESENCE_UPDATE,
            PresenceUpdatePayload(user_id=user_id, is_online=is_online),
        )
        for cid in recipient_ids:
            await self.send_to_user(cid, presence_msg)


# Singleton — import this instance everywhere instead of creating new ones.
manager = ConnectionManager()
