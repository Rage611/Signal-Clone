from datetime import datetime
from typing import Optional, List, TYPE_CHECKING
from sqlalchemy import String, Boolean, DateTime, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base

if TYPE_CHECKING:
    from app.models.contact import Contact
    from app.models.conversation import Conversation
    from app.models.conversation_participant import ConversationParticipant
    from app.models.message import Message


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    phone_or_username: Mapped[str] = mapped_column(String, unique=True, index=True, nullable=False)
    display_name: Mapped[str] = mapped_column(String, nullable=False)
    avatar_url: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    password_hash: Mapped[str] = mapped_column(String, nullable=False)
    is_online: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    otp_code: Mapped[Optional[str]] = mapped_column(String, nullable=True)
    last_seen_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)

    # Relationships
    contacts: Mapped[List["Contact"]] = relationship(
        "Contact",
        foreign_keys="[Contact.owner_id]",
        back_populates="owner",
        cascade="all, delete-orphan"
    )
    conversations_created: Mapped[List["Conversation"]] = relationship(
        "Conversation",
        back_populates="creator"
    )
    participations: Mapped[List["ConversationParticipant"]] = relationship(
        "ConversationParticipant",
        back_populates="user",
        cascade="all, delete-orphan"
    )
    messages_sent: Mapped[List["Message"]] = relationship(
        "Message",
        back_populates="sender"
    )

    def __repr__(self) -> str:
        return f"<User(id={self.id}, phone_or_username='{self.phone_or_username}', display_name='{self.display_name}')>"
