from fastapi import HTTPException, status
from sqlalchemy import select

from app.db.domain_models import Branch, Hostel
from app.db.session import database
from fastapi_user_auth.auth.models import User, UserRole

STAFF_ROLES = {UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.MANAGER}


def require_roles(user: User, roles: set[UserRole]) -> None:
    if UserRole(user.role) not in roles:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")


def require_staff(user: User) -> None:
    require_roles(user, STAFF_ROLES)


async def get_managed_branch(user: User, branch_id: int) -> Branch:
    role = UserRole(user.role)
    if role not in STAFF_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")

    statement = select(Branch).where(Branch.id == branch_id)
    if role == UserRole.ADMIN:
        statement = statement.join(Hostel, Hostel.id == Branch.hostel_id).where(Hostel.owner_user_id == user.id)
    elif role == UserRole.MANAGER:
        statement = statement.where(Branch.manager_user_id == user.id)

    branch = await database.async_scalar(statement)
    if branch is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Branch not found.")
    return branch


async def get_visible_hostel(user: User, hostel_id: int) -> Hostel:
    role = UserRole(user.role)
    if role not in {UserRole.SUPER_ADMIN, UserRole.ADMIN}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")

    statement = select(Hostel).where(Hostel.id == hostel_id)
    if role == UserRole.ADMIN:
        statement = statement.where(Hostel.owner_user_id == user.id)

    hostel = await database.async_scalar(statement)
    if hostel is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Hostel not found.")
    return hostel
