from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.sql import Select

from app.db.domain_models import Bed, Branch, GuardianStudentLink, Hostel, Room, StudentProfile
from app.db.session import database
from fastapi_user_auth.auth.models import User, UserRole

STAFF_ROLES = {UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.MANAGER}


def require_roles(user: User, roles: set[UserRole]) -> None:
    if UserRole(user.role) not in roles:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")


def require_staff(user: User) -> None:
    require_roles(user, STAFF_ROLES)


def visible_hostel_ids(user: User) -> Select:
    role = UserRole(user.role)
    if role not in {UserRole.SUPER_ADMIN, UserRole.ADMIN}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")

    statement = select(Hostel.id)
    if role == UserRole.ADMIN:
        statement = statement.where(Hostel.owner_user_id == user.id)
    return statement


def visible_branch_ids(user: User) -> Select:
    role = UserRole(user.role)
    if role not in STAFF_ROLES:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")

    statement = select(Branch.id)
    if role == UserRole.ADMIN:
        statement = statement.join(Hostel, Hostel.id == Branch.hostel_id).where(Hostel.owner_user_id == user.id)
    elif role == UserRole.MANAGER:
        statement = statement.where(Branch.manager_user_id == user.id)
    return statement


def visible_student_ids(user: User) -> Select:
    role = UserRole(user.role)
    if role in STAFF_ROLES:
        return select(StudentProfile.user_id).where(StudentProfile.__table__.c.branch_id.in_(visible_branch_ids(user)))
    if role == UserRole.STUDENT:
        return select(StudentProfile.user_id).where(StudentProfile.user_id == user.id)
    if role == UserRole.PARENT_GUARDIAN:
        return select(GuardianStudentLink.student_user_id).where(GuardianStudentLink.guardian_user_id == user.id)
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")


def visible_bed_ids(user: User) -> Select:
    role = UserRole(user.role)
    statement = select(Bed.id)
    if role in STAFF_ROLES:
        return statement.where(Bed.__table__.c.branch_id.in_(visible_branch_ids(user)))
    if role in {UserRole.STUDENT, UserRole.PARENT_GUARDIAN}:
        return statement.where(Bed.__table__.c.student_user_id.in_(visible_student_ids(user)))
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")


def visible_room_ids(user: User) -> Select:
    role = UserRole(user.role)
    if role in STAFF_ROLES:
        return select(Room.id).where(Room.__table__.c.branch_id.in_(visible_branch_ids(user)))
    if role in {UserRole.STUDENT, UserRole.PARENT_GUARDIAN}:
        return select(Bed.room_id).where(Bed.__table__.c.id.in_(visible_bed_ids(user)))
    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions.")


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
