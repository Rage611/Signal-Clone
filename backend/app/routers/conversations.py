from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.conversation import (
    ConversationCreateRequest,
    ConversationListItem,
    ConversationDetail,
    MessageResponse,
    MessageCreateRequest,
    AddParticipantRequest,
    UpdateParticipantRoleRequest,
)
from app.ws.manager import manager as connection_manager
from app.ws.protocol import WSMessage, WSEventType, MessageNewPayload
from app.services import message_service
from app.services.conversation_service import (
    create_conversation,
    list_conversations,
    get_conversation_detail,
    add_participant,
    remove_participant,
    update_participant_role,
    NotAParticipantError,
    NotAuthorizedError,
    InvalidOperationError,
    UserNotFoundError,
)

router = APIRouter(tags=["conversations"])
@router.post("/", response_model=ConversationDetail, status_code=status.HTTP_201_CREATED)
async def create_conversation_route(
    body: ConversationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        conv = await create_conversation(
            db,
            creator_id=current_user.id,
            conv_type=body.type,
            name=body.name,
            participant_user_ids=body.participant_user_ids,
        )
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except InvalidOperationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    detail = await get_conversation_detail(db, conv.id, current_user.id)
    return detail
@router.get("/", response_model=List[ConversationListItem])
async def list_conversations_route(
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    items = await list_conversations(db, current_user.id, search=search)
    return items
@router.get("/{conversation_id}", response_model=ConversationDetail)
async def get_conversation_detail_route(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        detail = await get_conversation_detail(db, conversation_id, current_user.id)
    except NotAParticipantError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))

    return detail


@router.get("/{conversation_id}/messages", response_model=List[MessageResponse])
async def list_conversation_messages_route(
    conversation_id: int,
    limit: int = 100,
    before_id: Optional[int] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await get_conversation_detail(db, conversation_id, current_user.id)
    except NotAParticipantError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))

    messages = await message_service.get_messages_for_conversation(
        db, conversation_id, current_user.id, limit=limit, before_id=before_id
    )
    return messages


@router.post("/{conversation_id}/messages", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def create_message_route(
    conversation_id: int,
    body: MessageCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await get_conversation_detail(db, conversation_id, current_user.id)
    except NotAParticipantError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))

    msg = await message_service.create_message(db, conversation_id, current_user.id, body.content)
    delivered_to = await message_service.mark_delivered_for_online_recipients(db, msg, connection_manager)

    new_msg = WSMessage.from_payload(
        WSEventType.MESSAGE_NEW,
        MessageNewPayload(
            id=msg.id,
            conversation_id=msg.conversation_id,
            sender_id=current_user.id,
            content=msg.content,
            created_at=msg.created_at,
            client_temp_id=None,
        ),
    )
    await connection_manager.broadcast_to_conversation(
        conversation_id, new_msg, db, exclude_user_id=current_user.id
    )

    status_str = "delivered" if delivered_to else "sent"
    return MessageResponse(
        id=msg.id,
        conversation_id=msg.conversation_id,
        sender_id=msg.sender_id,
        content=msg.content,
        created_at=msg.created_at,
        status=status_str,
        client_temp_id=body.client_temp_id,
    )


@router.post("/{conversation_id}/participants", status_code=status.HTTP_200_OK)
async def add_participant_route(
    conversation_id: int,
    body: AddParticipantRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await add_participant(db, conversation_id, current_user.id, body.user_id)
    except NotAuthorizedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except InvalidOperationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))

    return {"message": "Participant added successfully"}
@router.delete("/{conversation_id}/participants/{user_id}", status_code=status.HTTP_200_OK)
async def remove_participant_route(
    conversation_id: int,
    user_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await remove_participant(db, conversation_id, current_user.id, user_id, connection_manager=connection_manager)
    except NotAuthorizedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except InvalidOperationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return {"message": "Participant removed successfully"}


@router.patch("/{conversation_id}/participants/{user_id}", status_code=status.HTTP_200_OK)
async def update_participant_role_route(
    conversation_id: int,
    user_id: int,
    body: UpdateParticipantRoleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        await update_participant_role(db, conversation_id, current_user.id, user_id, body.role)
    except NotAuthorizedError as exc:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    except InvalidOperationError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return {"message": "Participant role updated successfully"}
