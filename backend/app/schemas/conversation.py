from datetime import datetime
from typing import Optional, List, Literal
from pydantic import BaseModel, field_validator
from app.models.conversation import ConversationType
from app.models.conversation_participant import ParticipantRole


class ConversationCreateRequest(BaseModel):
    type: Literal["DIRECT", "GROUP", "direct", "group"]
    name: Optional[str] = None
    participant_user_ids: List[int]

    @field_validator("type", mode="before")
    @classmethod
    def normalize_type(cls, v: str) -> str:
        if isinstance(v, str):
            return v.upper()
        return v


class MessageSummary(BaseModel):
    content: str
    sender_id: int
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationListItem(BaseModel):
    id: int
    type: ConversationType
    name: Optional[str] = None
    avatar_url: Optional[str] = None
    last_message: Optional[MessageSummary] = None
    unread_count: int
    updated_at: datetime

    model_config = {"from_attributes": True}


class ParticipantSummary(BaseModel):
    user_id: int
    display_name: str
    avatar_url: Optional[str] = None
    role: ParticipantRole
    is_online: bool
    joined_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ConversationDetail(BaseModel):
    id: int
    type: ConversationType
    name: Optional[str] = None
    avatar_url: Optional[str] = None
    created_by: int
    created_at: datetime
    participants: List[ParticipantSummary]

    model_config = {"from_attributes": True}


class AddParticipantRequest(BaseModel):
    user_id: int


class UpdateParticipantRoleRequest(BaseModel):
    role: Literal["ADMIN", "MEMBER", "admin", "member"]

    @field_validator("role", mode="before")
    @classmethod
    def normalize_role(cls, v: str) -> str:
        if isinstance(v, str):
            return v.upper()
        return v


class MessageResponse(BaseModel):
    id: int
    conversation_id: int
    sender_id: int
    content: str
    created_at: datetime
    status: Literal["sent", "delivered", "read", "sending"] = "sent"
    client_temp_id: Optional[str] = None

    model_config = {"from_attributes": True}


class MessageCreateRequest(BaseModel):
    content: str
    client_temp_id: Optional[str] = None


