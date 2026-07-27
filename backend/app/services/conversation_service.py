from datetime import datetime, timezone
from typing import Optional, List, Dict, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, case
from sqlalchemy.orm import selectinload, aliased

from app.models.conversation import Conversation, ConversationType
from app.models.conversation_participant import ConversationParticipant, ParticipantRole
from app.models.message import Message
from app.models.user import User


# ---------------------------------------------------------------------------
# Custom domain exceptions
# ---------------------------------------------------------------------------
class NotAParticipantError(Exception):
    """Raised when a user attempts to access a conversation they are not an active participant of."""
    pass


class NotAuthorizedError(Exception):
    """Raised when a non-admin attempts an admin-only operation."""
    pass


class InvalidOperationError(Exception):
    """Raised for invalid operations (e.g. adding participants to a direct chat)."""
    pass


class UserNotFoundError(Exception):
    """Raised when a specified target user does not exist."""
    pass


# ---------------------------------------------------------------------------
# Service functions
# ---------------------------------------------------------------------------

async def create_conversation(
    db: AsyncSession,
    creator_id: int,
    conv_type: str,
    name: Optional[str],
    participant_user_ids: List[int],
) -> Conversation:
    """
    Create a new conversation or return an existing direct conversation.

    For DIRECT:
    - participant_user_ids must contain 1 other user id.
    - If a direct conversation between creator_id and other_id already exists (with both active),
      returns that existing conversation instead of creating a duplicate.

    For GROUP:
    - name is required.
    - participant_user_ids must have at least 1 other user.
    - Creator is added as ADMIN, others as MEMBER.
    """
    # Normalize string type to ConversationType enum
    type_enum = ConversationType(conv_type.upper())

    # Ensure creator is not duplicated in participant_user_ids list
    other_user_ids = [uid for uid in set(participant_user_ids) if uid != creator_id]

    if not other_user_ids:
        raise InvalidOperationError("At least one other participant is required")

    # Verify all specified participant users exist
    user_check = await db.execute(
        select(User.id).where(User.id.in_(other_user_ids))
    )
    found_user_ids = set(user_check.scalars().all())
    if len(found_user_ids) != len(other_user_ids):
        raise UserNotFoundError("One or more specified participant users do not exist")

    if type_enum == ConversationType.DIRECT:
        if len(other_user_ids) != 1:
            raise InvalidOperationError("Direct conversations must have exactly 1 other participant")

        other_id = other_user_ids[0]

        # Check if an existing direct conversation between creator_id and other_id exists
        cp1 = aliased(ConversationParticipant)
        cp2 = aliased(ConversationParticipant)

        existing_stmt = (
            select(Conversation)
            .join(cp1, Conversation.id == cp1.conversation_id)
            .join(cp2, Conversation.id == cp2.conversation_id)
            .where(
                Conversation.type == ConversationType.DIRECT,
                cp1.user_id == creator_id,
                cp1.left_at.is_(None),
                cp2.user_id == other_id,
                cp2.left_at.is_(None),
            )
        )
        res = await db.execute(existing_stmt)
        existing_conv = res.scalar_one_or_none()
        if existing_conv is not None:
            return existing_conv

    elif type_enum == ConversationType.GROUP:
        if not name or not name.strip():
            raise InvalidOperationError("Group name is required for group conversations")

    # Create new Conversation row
    conv = Conversation(
        type=type_enum,
        name=name.strip() if name else None,
        created_by=creator_id,
    )
    db.add(conv)
    await db.flush()  # get conv.id

    # Add creator as ADMIN
    creator_part = ConversationParticipant(
        conversation_id=conv.id,
        user_id=creator_id,
        role=ParticipantRole.ADMIN,
    )
    db.add(creator_part)

    # Add other participants as MEMBER
    for uid in other_user_ids:
        part = ConversationParticipant(
            conversation_id=conv.id,
            user_id=uid,
            role=ParticipantRole.MEMBER,
        )
        db.add(part)

    await db.commit()
    await db.refresh(conv)
    return conv


async def list_conversations(
    db: AsyncSession,
    user_id: int,
    search: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    List all active conversations for a user.

    SQL Strategy:
    We retrieve all active conversation memberships for `user_id`. For each conversation,
    we query the single most recent non-deleted message and compute the unread message count
    (messages created after or with id > participant's last_read_message_id).
    This avoids N+1 queries while maintaining full compatibility with async SQLAlchemy and SQLite.
    """
    # 1. Fetch active conversation participant records for this user
    cp_stmt = (
        select(ConversationParticipant)
        .options(selectinload(ConversationParticipant.conversation))
        .where(
            ConversationParticipant.user_id == user_id,
            ConversationParticipant.left_at.is_(None),
        )
    )
    cp_res = await db.execute(cp_stmt)
    participations = list(cp_res.scalars().all())

    if not participations:
        return []

    conv_map = {cp.conversation_id: (cp.conversation, cp.last_read_message_id) for cp in participations}
    conv_ids = list(conv_map.keys())

    # 2. For each conversation, fetch the latest message (if any)
    # Using a clean grouped subquery to get max message id per conversation_id
    latest_msg_sub = (
        select(
            Message.conversation_id,
            func.max(Message.id).label("max_msg_id")
        )
        .where(
            Message.conversation_id.in_(conv_ids),
            Message.deleted_at.is_(None)
        )
        .group_by(Message.conversation_id)
        .subquery()
    )

    latest_msg_stmt = (
        select(Message)
        .join(latest_msg_sub, Message.id == latest_msg_sub.c.max_msg_id)
    )
    latest_msgs_res = await db.execute(latest_msg_stmt)
    latest_msgs = {m.conversation_id: m for m in latest_msgs_res.scalars().all()}

    # 3. Calculate unread message counts for ALL conversations in a SINGLE aggregated query
    unread_stmt = (
        select(
            ConversationParticipant.conversation_id,
            func.count(Message.id).label("unread_count"),
        )
        .join(
            Message,
            and_(
                Message.conversation_id == ConversationParticipant.conversation_id,
                Message.deleted_at.is_(None),
                or_(
                    ConversationParticipant.last_read_message_id.is_(None),
                    Message.id > ConversationParticipant.last_read_message_id,
                ),
            ),
        )
        .where(
            ConversationParticipant.user_id == user_id,
            ConversationParticipant.left_at.is_(None),
            ConversationParticipant.conversation_id.in_(conv_ids),
        )
        .group_by(ConversationParticipant.conversation_id)
    )
    unread_res = await db.execute(unread_stmt)
    unread_counts = {row.conversation_id: row.unread_count for row in unread_res.all()}

    # 4. Fetch other participant display names for DIRECT conversation search / display
    direct_conv_ids = [c_id for c_id, (c_obj, _) in conv_map.items() if c_obj.type == ConversationType.DIRECT]
    other_participants = {}
    if direct_conv_ids:
        other_cp_stmt = (
            select(ConversationParticipant)
            .options(selectinload(ConversationParticipant.user))
            .where(
                ConversationParticipant.conversation_id.in_(direct_conv_ids),
                ConversationParticipant.user_id != user_id,
                ConversationParticipant.left_at.is_(None)
            )
        )
        other_cp_res = await db.execute(other_cp_stmt)
        for cp in other_cp_res.scalars().all():
            other_participants[cp.conversation_id] = cp.user

    # 5. Assemble list items
    items = []
    for c_id, (conv_obj, _) in conv_map.items():
        last_msg = latest_msgs.get(c_id)
        updated_at = last_msg.created_at if last_msg else conv_obj.created_at
        
        # Display name for direct chats defaults to other user's display_name
        conv_name = conv_obj.name
        avatar_url = conv_obj.avatar_url
        other_user = other_participants.get(c_id)

        if conv_obj.type == ConversationType.DIRECT and other_user:
            conv_name = other_user.display_name
            avatar_url = other_user.avatar_url

        # Search filter
        if search:
            search_lower = search.lower()
            match_name = (conv_name and search_lower in conv_name.lower())
            if not match_name:
                continue

        last_msg_summary = None
        if last_msg:
            last_msg_summary = {
                "content": last_msg.content,
                "sender_id": last_msg.sender_id,
                "created_at": last_msg.created_at,
            }

        items.append({
            "id": conv_obj.id,
            "type": conv_obj.type,
            "name": conv_name,
            "avatar_url": avatar_url,
            "last_message": last_msg_summary,
            "unread_count": unread_counts.get(c_id, 0),
            "updated_at": updated_at,
        })

    # Sort descending by updated_at
    items.sort(key=lambda x: x["updated_at"], reverse=True)
    return items


async def get_conversation_detail(
    db: AsyncSession,
    conversation_id: int,
    requesting_user_id: int,
) -> Dict[str, Any]:
    """
    Get conversation details with active participants.
    Raises NotAParticipantError if requesting_user_id is not an active participant.
    """
    # 1. Authorization check
    part_stmt = select(ConversationParticipant).where(
        ConversationParticipant.conversation_id == conversation_id,
        ConversationParticipant.user_id == requesting_user_id,
        ConversationParticipant.left_at.is_(None),
    )
    part_res = await db.execute(part_stmt)
    if part_res.scalar_one_or_none() is None:
        raise NotAParticipantError("You are not an active participant in this conversation")

    # 2. Fetch conversation with participants and their User data
    conv_stmt = (
        select(Conversation)
        .where(Conversation.id == conversation_id)
    )
    conv_res = await db.execute(conv_stmt)
    conv = conv_res.scalar_one_or_none()
    if conv is None:
        raise NotAParticipantError("Conversation not found")

    participants_stmt = (
        select(ConversationParticipant)
        .options(selectinload(ConversationParticipant.user))
        .where(
            ConversationParticipant.conversation_id == conversation_id,
            ConversationParticipant.left_at.is_(None),
        )
    )
    parts_res = await db.execute(participants_stmt)
    active_participants = list(parts_res.scalars().all())

    # Build participant summary shapes
    p_summaries = []
    other_user = None
    for p in active_participants:
        p_summaries.append({
            "user_id": p.user_id,
            "display_name": p.user.display_name,
            "avatar_url": p.user.avatar_url,
            "role": p.role,
            "is_online": p.user.is_online,
            "joined_at": p.joined_at,
        })
        if p.user_id != requesting_user_id:
            other_user = p.user

    conv_name = conv.name
    conv_avatar = conv.avatar_url
    if conv.type == ConversationType.DIRECT and other_user:
        conv_name = other_user.display_name
        conv_avatar = other_user.avatar_url

    return {
        "id": conv.id,
        "type": conv.type,
        "name": conv_name,
        "avatar_url": conv_avatar,
        "created_by": conv.created_by,
        "created_at": conv.created_at,
        "participants": p_summaries,
    }


async def add_participant(
    db: AsyncSession,
    conversation_id: int,
    requesting_user_id: int,
    new_user_id: int,
) -> None:
    """
    Add a user to a group conversation.
    Must be called by an active admin.
    """
    # 1. Fetch conversation
    conv_res = await db.execute(select(Conversation).where(Conversation.id == conversation_id))
    conv = conv_res.scalar_one_or_none()
    if conv is None or conv.type != ConversationType.GROUP:
        raise InvalidOperationError("Participants can only be added to group conversations")

    # 2. Check requesting user is admin
    req_part_res = await db.execute(
        select(ConversationParticipant).where(
            ConversationParticipant.conversation_id == conversation_id,
            ConversationParticipant.user_id == requesting_user_id,
            ConversationParticipant.left_at.is_(None),
        )
    )
    req_part = req_part_res.scalar_one_or_none()
    if req_part is None or req_part.role != ParticipantRole.ADMIN:
        raise NotAuthorizedError("Only group admins can add participants")

    # 3. Check target user exists
    user_res = await db.execute(select(User).where(User.id == new_user_id))
    if user_res.scalar_one_or_none() is None:
        raise UserNotFoundError("User to add does not exist")

    # 4. Check if already active or needs reactivation
    target_part_res = await db.execute(
        select(ConversationParticipant).where(
            ConversationParticipant.conversation_id == conversation_id,
            ConversationParticipant.user_id == new_user_id,
        )
    )
    target_part = target_part_res.scalar_one_or_none()
    if target_part is not None:
        if target_part.left_at is None:
            raise InvalidOperationError("User is already an active participant in this conversation")
        # Reactivate participant
        target_part.left_at = None
        target_part.joined_at = datetime.now(timezone.utc)
        target_part.role = ParticipantRole.MEMBER
    else:
        new_part = ConversationParticipant(
            conversation_id=conversation_id,
            user_id=new_user_id,
            role=ParticipantRole.MEMBER,
        )
        db.add(new_part)

    await db.commit()


async def remove_participant(
    db: AsyncSession,
    conversation_id: int,
    requesting_user_id: int,
    target_user_id: int,
    connection_manager=None,
) -> None:
    """
    Soft-remove a participant by setting left_at = now().
    Allowed if requesting_user_id is target_user_id (leaving voluntarily) or requesting_user_id is an admin.

    Auto-promotion rule (GROUP conversations only):
    If the participant being removed is the last active admin in the group, and at least one
    other active participant remains, we automatically promote the longest-tenured remaining
    active participant (lowest joined_at) to ADMIN in the same commit. This prevents the group
    from entering a leaderless state where no one can manage it.

    If the departing admin is also the very last active participant overall (no one left to
    promote), they are simply removed and the group enters a terminal empty state — this is
    valid and no promotion is attempted.

    After committing, a PARTICIPANT_ROLE_CHANGED WebSocket event is broadcast to all remaining
    active participants so connected clients see the promotion in real time.
    """
    # 1. Fetch target participant
    target_part_res = await db.execute(
        select(ConversationParticipant).where(
            ConversationParticipant.conversation_id == conversation_id,
            ConversationParticipant.user_id == target_user_id,
            ConversationParticipant.left_at.is_(None),
        )
    )
    target_part = target_part_res.scalar_one_or_none()
    if target_part is None:
        raise InvalidOperationError("Target user is not an active participant in this conversation")

    # 2. Authorization check: if target != requesting, requesting must be admin
    if requesting_user_id != target_user_id:
        req_part_res = await db.execute(
            select(ConversationParticipant).where(
                ConversationParticipant.conversation_id == conversation_id,
                ConversationParticipant.user_id == requesting_user_id,
                ConversationParticipant.left_at.is_(None),
            )
        )
        req_part = req_part_res.scalar_one_or_none()
        if req_part is None or req_part.role != ParticipantRole.ADMIN:
            raise NotAuthorizedError("Only admins can remove other participants from a conversation")

    # 3. Auto-promote logic (GROUP only)
    #
    # Business rule: A group conversation must always have at least one admin if any active
    # members remain. When the departing participant is the LAST active admin, we promote the
    # longest-tenured remaining active participant (lowest joined_at, excluding the one leaving)
    # so the group is never left in an unmanageable state.
    #
    # Why this happens as a side effect of remove_participant: this service owns the full
    # lifecycle of participant membership. Doing both the removal and the promotion in a single
    # commit ensures the group is never transiently without an admin between two separate calls.
    promoted_user_id: Optional[int] = None
    conv_res = await db.execute(select(Conversation).where(Conversation.id == conversation_id))
    conv = conv_res.scalar_one_or_none()

    if conv is not None and conv.type == ConversationType.GROUP and target_part.role == ParticipantRole.ADMIN:
        # Count remaining active admins (excluding the one being removed)
        admin_count_res = await db.execute(
            select(func.count()).where(
                ConversationParticipant.conversation_id == conversation_id,
                ConversationParticipant.left_at.is_(None),
                ConversationParticipant.role == ParticipantRole.ADMIN,
                ConversationParticipant.user_id != target_user_id,
            )
        )
        remaining_admin_count = admin_count_res.scalar_one()

        if remaining_admin_count == 0:
            # This departing participant IS the last admin — find longest-tenured remaining member
            successor_res = await db.execute(
                select(ConversationParticipant)
                .where(
                    ConversationParticipant.conversation_id == conversation_id,
                    ConversationParticipant.left_at.is_(None),
                    ConversationParticipant.user_id != target_user_id,
                )
                .order_by(ConversationParticipant.joined_at.asc())
                .limit(1)
            )
            successor = successor_res.scalar_one_or_none()

            if successor is not None:
                # Promote the longest-tenured remaining participant to ADMIN
                # in the same transaction as the removal (atomicity)
                successor.role = ParticipantRole.ADMIN
                promoted_user_id = successor.user_id

    # 4. Soft-remove the target participant
    target_part.left_at = datetime.now(timezone.utc)
    await db.commit()

    # 5. Broadcast PARTICIPANT_ROLE_CHANGED if a promotion occurred
    if promoted_user_id is not None and connection_manager is not None:
        from app.ws.protocol import WSMessage, WSEventType, ParticipantRoleChangedPayload
        from app.db.session import async_session_maker

        role_msg = WSMessage.from_payload(
            WSEventType.PARTICIPANT_ROLE_CHANGED,
            ParticipantRoleChangedPayload(
                conversation_id=conversation_id,
                user_id=promoted_user_id,
                new_role="ADMIN",
            ),
        )
        # Open a fresh short-lived session for the broadcast
        # (the original db session is already committed and closed above)
        async with async_session_maker() as broadcast_db:
            await connection_manager.broadcast_to_conversation(
                conversation_id, role_msg, broadcast_db
            )


async def update_participant_role(
    db: AsyncSession,
    conversation_id: int,
    requesting_user_id: int,
    target_user_id: int,
    new_role: str,
) -> None:
    """
    Update a participant's role (ADMIN or MEMBER).
    Must be called by an active admin.
    """
    role_enum = ParticipantRole(new_role.upper())

    # 1. Check requesting user is admin
    req_part_res = await db.execute(
        select(ConversationParticipant).where(
            ConversationParticipant.conversation_id == conversation_id,
            ConversationParticipant.user_id == requesting_user_id,
            ConversationParticipant.left_at.is_(None),
        )
    )
    req_part = req_part_res.scalar_one_or_none()
    if req_part is None or req_part.role != ParticipantRole.ADMIN:
        raise NotAuthorizedError("Only admins can update participant roles")

    # 2. Fetch target participant
    target_part_res = await db.execute(
        select(ConversationParticipant).where(
            ConversationParticipant.conversation_id == conversation_id,
            ConversationParticipant.user_id == target_user_id,
            ConversationParticipant.left_at.is_(None),
        )
    )
    target_part = target_part_res.scalar_one_or_none()
    if target_part is None:
        raise InvalidOperationError("Target user is not an active participant in this conversation")

    target_part.role = role_enum
    await db.commit()
