from datetime import datetime
from enum import Enum
from typing import Any, Dict, Literal, Optional
from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Event Types (unified client → server and server → client)
# ---------------------------------------------------------------------------
class WSEventType(str, Enum):
    MESSAGE_SEND   = "MESSAGE_SEND"   # client → server: send a message
    MESSAGE_NEW    = "MESSAGE_NEW"    # server → client: new message arrived
    MESSAGE_ACK    = "MESSAGE_ACK"    # server → sender: message persisted, ack temp id
    MESSAGE_STATUS = "MESSAGE_STATUS" # server → client: delivered / read receipt update
    TYPING_START   = "TYPING_START"   # bidirectional: user is typing
    TYPING_STOP    = "TYPING_STOP"    # bidirectional: user stopped typing
    PRESENCE_UPDATE = "PRESENCE_UPDATE" # server → client: user online/offline
    MESSAGE_READ   = "MESSAGE_READ"   # client → server: mark messages as read
    ERROR          = "ERROR"          # server → client: protocol/validation error
    PARTICIPANT_ROLE_CHANGED = "PARTICIPANT_ROLE_CHANGED"  # server → client: a participant's role changed


# ---------------------------------------------------------------------------
# Payload models
# ---------------------------------------------------------------------------

class MessageSendPayload(BaseModel):
    """client → server: send a new message."""
    conversation_id: int
    content: str
    client_temp_id: str  # client-generated temp ID for optimistic UI


class MessageNewPayload(BaseModel):
    """server → client: a new message arrived in a conversation."""
    id: int
    conversation_id: int
    sender_id: int
    content: str
    created_at: datetime
    # Only present when echoed back to the SENDER's own other connections (not the originating tab).
    client_temp_id: Optional[str] = None


class MessageAckPayload(BaseModel):
    """server → sender (originating connection only): message persisted, confirms temp_id."""
    client_temp_id: str   # matches what the client sent
    message_id: int       # the real DB-assigned ID
    created_at: datetime


class MessageStatusPayload(BaseModel):
    """server → client: a message was delivered or read by a specific user."""
    message_id: int
    user_id: int
    status: Literal["delivered", "read"]


class TypingPayload(BaseModel):
    """bidirectional: typing indicator. Server fills in user_id from the auth context."""
    conversation_id: int
    user_id: int  # server always authoritative — clients send without this; server adds it


class MessageReadPayload(BaseModel):
    """client → server: mark all messages up to up_to_message_id as read."""
    conversation_id: int
    up_to_message_id: int


class PresenceUpdatePayload(BaseModel):
    """server → client: a contact's online/offline status changed."""
    user_id: int
    is_online: bool


class ParticipantRoleChangedPayload(BaseModel):
    """server → client: a participant's role was changed (e.g. auto-promotion on admin departure)."""
    conversation_id: int
    user_id: int        # the participant whose role changed
    new_role: str       # "ADMIN" or "MEMBER"


class ErrorPayload(BaseModel):
    """server → client: protocol-level or validation error."""
    code: str
    message: str


# ---------------------------------------------------------------------------
# Top-level envelope
# ---------------------------------------------------------------------------

class WSMessage(BaseModel):
    """All WebSocket messages are wrapped in this envelope."""
    type: WSEventType
    payload: Dict[str, Any]
    meta: Dict[str, Any] = Field(default_factory=dict)

    @classmethod
    def from_payload(
        cls,
        event_type: WSEventType,
        payload: BaseModel,
        meta: Optional[Dict[str, Any]] = None,
    ) -> "WSMessage":
        """Convenience constructor: build envelope from a typed payload model."""
        return cls(
            type=event_type,
            payload=payload.model_dump(mode="json"),
            meta=meta or {},
        )
