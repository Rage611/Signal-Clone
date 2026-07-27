from typing import Optional, List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.core.deps import get_current_user
from app.models.user import User
from app.schemas.contact import ContactCreateRequest, ContactResponse, UserInContact
from app.services.contact_service import (
    add_contact,
    list_contacts,
    UserNotFoundError,
    ContactAlreadyExistsError,
    CannotAddSelfError,
)

router = APIRouter(tags=["contacts"])


@router.post("/", response_model=ContactResponse, status_code=status.HTTP_201_CREATED)
async def create_contact_route(
    body: ContactCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    try:
        contact = await add_contact(db, current_user.id, body.contact_phone_or_username)
    except UserNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    except ContactAlreadyExistsError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    except CannotAddSelfError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc))

    return ContactResponse(
        id=contact.id,
        user=UserInContact.model_validate(contact.contact_user),
        created_at=contact.created_at,
    )


@router.get("/", response_model=List[ContactResponse])
async def list_contacts_route(
    search: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    contacts = await list_contacts(db, current_user.id, search=search)
    return [
        ContactResponse(
            id=c.id,
            user=UserInContact.model_validate(c.contact_user),
            created_at=c.created_at,
        )
        for c in contacts
    ]
