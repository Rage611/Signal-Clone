"""
Message service — handles creating new messages and setting delivery receipts.

Receipt strategy:
- DELIVERED receipts are created immediately only for OTHER active participants who have
  an open WebSocket connection at the time of send. This is intentional:
  * Online recipients get a receipt right away, enabling the sender's UI to show ✓✓ instantly.
  * Offline recipients get no receipt row yet. Their DELIVERED receipt will be created
    when they next open the conversation (via the REST conversation-detail or message-list
    endpoint), at which point the app can backfill receipts and update the UI.
  This avoids creating stale DELIVERED rows for users who may never reconnect, while
  ensuring accurate delivery tracking for the common online case.
- READ receipts are created separately when the client sends MESSAGE_READ.
"""
import logging
from typing import TYPE_CHECKING, List
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, and_, or_
from sqlalchemy.orm import selectinload
from sqlalchemy.dialects.sqlite import insert as sqlite_insert

from app.models.message import Message
from app.models.message_receipt import MessageReceipt, ReceiptStatus
from app.models.conversation_participant import ConversationParticipant

if TYPE_CHECKING:
    from app.ws.manager import ConnectionManager

logger = logging.getLogger(__name__)


async def create_message(
    db: AsyncSession,
    conversation_id: int,
    sender_id: int,
    content: str,
) -> Message:
    """
    Persist a new message row.
    Does NOT handle receipts — see mark_delivered_for_online_recipients.
    """
    msg = Message(
        conversation_id=conversation_id,
        sender_id=sender_id,
        content=content,
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return msg


async def mark_delivered_for_online_recipients(
    db: AsyncSession,
    message: Message,
    connection_manager: "ConnectionManager",
) -> List[int]:
    """
    Create DELIVERED receipt rows for all active participants (excluding sender)
    who currently have at least one open WebSocket connection.

    Returns the list of user_ids who received an immediate delivery receipt.
    This list is used by the WS handler to know who to send MESSAGE_STATUS(delivered)
    back to the sender for.
    """
    # Fetch all active participants in this conversation (excluding sender)
    result = await db.execute(
        select(ConversationParticipant.user_id).where(
            ConversationParticipant.conversation_id == message.conversation_id,
            ConversationParticipant.user_id != message.sender_id,
            ConversationParticipant.left_at.is_(None),
        )
    )
    other_participant_ids = [row[0] for row in result.all()]

    delivered_to: List[int] = []
    for uid in other_participant_ids:
        if connection_manager.is_online(uid):
            # Create DELIVERED receipt for this online participant
            receipt = MessageReceipt(
                message_id=message.id,
                user_id=uid,
                status=ReceiptStatus.DELIVERED,
            )
            db.add(receipt)
            delivered_to.append(uid)

    if delivered_to:
        await db.commit()

    return delivered_to


async def mark_messages_read(
    db: AsyncSession,
    conversation_id: int,
    reader_user_id: int,
    up_to_message_id: int,
) -> int:
    """
    Create or update READ receipts for all messages in the conversation
    up to and including up_to_message_id, sent by OTHER users.

    Also updates the participant's last_read_message_id cursor.

    Returns the highest message_id that was marked read, or 0 if none.
    """
    # 1. Fetch all eligible messages (not by reader, not deleted, within range)
    eligible_msgs_result = await db.execute(
        select(Message.id).where(
            Message.conversation_id == conversation_id,
            Message.sender_id != reader_user_id,
            Message.deleted_at.is_(None),
            Message.id <= up_to_message_id,
        ).order_by(Message.id.asc())
    )
    eligible_ids = [row[0] for row in eligible_msgs_result.all()]

    if not eligible_ids:
        return 0

    # 2. Fetch existing receipts for this reader
    existing_result = await db.execute(
        select(MessageReceipt).where(
            MessageReceipt.message_id.in_(eligible_ids),
            MessageReceipt.user_id == reader_user_id,
        )
    )
    existing_receipts = {r.message_id: r for r in existing_result.scalars().all()}

    # 3. Upsert: create READ receipts for new ones, upgrade DELIVERED → READ for existing ones
    now = datetime.now(tz=timezone.utc)
    for msg_id in eligible_ids:
        if msg_id in existing_receipts:
            existing_receipts[msg_id].status = ReceiptStatus.READ
            existing_receipts[msg_id].updated_at = now
        else:
            db.add(MessageReceipt(
                message_id=msg_id,
                user_id=reader_user_id,
                status=ReceiptStatus.READ,
                updated_at=now,
            ))

    # 4. Update the participant's last_read_message_id cursor
    part_result = await db.execute(
        select(ConversationParticipant).where(
            ConversationParticipant.conversation_id == conversation_id,
            ConversationParticipant.user_id == reader_user_id,
        )
    )
    participant = part_result.scalar_one_or_none()
    if participant is not None:
        current = participant.last_read_message_id or 0
        participant.last_read_message_id = max(current, up_to_message_id)

    await db.commit()
    return max(eligible_ids)


async def get_messages_for_conversation(
    db: AsyncSession,
    conversation_id: int,
    current_user_id: int,
    limit: int = 100,
    before_id: int | None = None,
) -> List[dict]:
    """
    Fetch message history for a conversation and compute each message's status.
    Also backfills DELIVERED receipts for messages received by current_user_id that lack a receipt.
    """
    query = (
        select(Message)
        .options(selectinload(Message.receipts))
        .where(
            Message.conversation_id == conversation_id,
            Message.deleted_at.is_(None),
        )
        .order_by(Message.id.asc())
    )
    if before_id is not None:
        query = query.where(Message.id < before_id)
    if limit:
        query = query.limit(limit)

    result = await db.execute(query)
    messages = result.scalars().all()

    # Backfill DELIVERED receipts for messages NOT sent by current_user_id
    now = datetime.now(tz=timezone.utc)
    new_receipts_added = False
    for msg in messages:
        if msg.sender_id != current_user_id:
            has_receipt = any(r.user_id == current_user_id for r in msg.receipts)
            if not has_receipt:
                receipt = MessageReceipt(
                    message_id=msg.id,
                    user_id=current_user_id,
                    status=ReceiptStatus.DELIVERED,
                    updated_at=now,
                )
                db.add(receipt)
                msg.receipts.append(receipt)
                new_receipts_added = True

    if new_receipts_added:
        await db.commit()

    response_list = []
    for msg in messages:
        status = "sent"
        if msg.sender_id == current_user_id:
            if any(r.status == ReceiptStatus.READ for r in msg.receipts):
                status = "read"
            elif any(r.status == ReceiptStatus.DELIVERED for r in msg.receipts):
                status = "delivered"
            else:
                status = "sent"
        else:
            my_receipt = next((r for r in msg.receipts if r.user_id == current_user_id), None)
            if my_receipt and my_receipt.status == ReceiptStatus.READ:
                status = "read"
            else:
                status = "delivered"

        response_list.append({
            "id": msg.id,
            "conversation_id": msg.conversation_id,
            "sender_id": msg.sender_id,
            "content": msg.content,
            "created_at": msg.created_at,
            "status": status,
            "client_temp_id": None,
        })

    return response_list

