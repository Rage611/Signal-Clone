from typing import Optional, List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.models.user import User
from app.models.contact import Contact


# ---------------------------------------------------------------------------
# Custom exceptions
# ---------------------------------------------------------------------------
class UserNotFoundError(Exception):
    """Raised when the target contact user does not exist."""
    pass


class ContactAlreadyExistsError(Exception):
    """Raised when the contact is already added by this user."""
    pass


class CannotAddSelfError(Exception):
    """Raised when a user attempts to add themselves as a contact."""
    pass


# ---------------------------------------------------------------------------
# Service functions
# ---------------------------------------------------------------------------
async def add_contact(
    db: AsyncSession,
    owner_id: int,
    contact_phone_or_username: str,
) -> Contact:
    """
    Add a user as a contact.
    """
    # 1. Lookup target user
    result = await db.execute(
        select(User).where(User.phone_or_username == contact_phone_or_username)
    )
    target_user = result.scalar_one_or_none()
    if target_user is None:
        raise UserNotFoundError(f"User '{contact_phone_or_username}' not found")

    # 2. Cannot add self
    if target_user.id == owner_id:
        raise CannotAddSelfError("Cannot add yourself as a contact")

    # 3. Check duplicate
    existing = await db.execute(
        select(Contact).where(
            Contact.owner_id == owner_id,
            Contact.contact_user_id == target_user.id,
        )
    )
    if existing.scalar_one_or_none() is not None:
        raise ContactAlreadyExistsError(f"'{contact_phone_or_username}' is already in your contacts")

    # 4. Create contact
    contact = Contact(owner_id=owner_id, contact_user_id=target_user.id)
    db.add(contact)
    await db.commit()

    # Re-fetch with contact_user relationship populated
    stmt = (
        select(Contact)
        .options(selectinload(Contact.contact_user))
        .where(Contact.id == contact.id)
    )
    res = await db.execute(stmt)
    return res.scalar_one()


async def list_contacts(
    db: AsyncSession,
    owner_id: int,
    search: Optional[str] = None,
) -> List[Contact]:
    """
    List all contacts for owner_id, optionally filtered by display_name or username.
    """
    query = (
        select(Contact)
        .options(selectinload(Contact.contact_user))
        .join(User, Contact.contact_user_id == User.id)
        .where(Contact.owner_id == owner_id)
    )

    if search:
        search_pattern = f"%{search}%"
        query = query.where(
            (User.display_name.ilike(search_pattern)) | (User.phone_or_username.ilike(search_pattern))
        )

    query = query.order_by(User.display_name.asc())
    result = await db.execute(query)
    return list(result.scalars().all())
