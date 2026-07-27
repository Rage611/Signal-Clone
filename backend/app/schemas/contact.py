from datetime import datetime
from typing import Optional
from pydantic import BaseModel


class UserInContact(BaseModel):
    id: int
    phone_or_username: str
    display_name: str
    avatar_url: Optional[str] = None
    is_online: bool
    last_seen_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class ContactCreateRequest(BaseModel):
    contact_phone_or_username: str


class ContactResponse(BaseModel):
    id: int
    user: UserInContact
    created_at: datetime

    model_config = {"from_attributes": True}
