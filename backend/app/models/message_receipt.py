from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING
from sqlalchemy import ForeignKey, DateTime, Enum as SQLEnum, UniqueConstraint, func
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base

if TYPE_CHECKING:
    from app.models.message import Message
    from app.models.user import User


class ReceiptStatus(str, Enum):
    DELIVERED = "DELIVERED"
    READ = "READ"


class MessageReceipt(Base):
    __tablename__ = "message_receipts"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    message_id: Mapped[int] = mapped_column(ForeignKey("messages.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    status: Mapped[ReceiptStatus] = mapped_column(SQLEnum(ReceiptStatus), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        UniqueConstraint("message_id", "user_id", name="uq_receipt_message_user"),
    )

    # Relationships
    message: Mapped["Message"] = relationship("Message", back_populates="receipts")
    user: Mapped["User"] = relationship("User")

    def __repr__(self) -> str:
        return f"<MessageReceipt(id={self.id}, message_id={self.message_id}, user_id={self.user_id}, status='{self.status}')>"
