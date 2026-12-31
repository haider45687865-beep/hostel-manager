from datetime import datetime, timezone

from fastapi import HTTPException, status
from sqlalchemy import or_, select, text
from sqlalchemy.exc import IntegrityError

from app.db.domain_models import Bed, Branch, GuardianStudentLink, Hostel, Room, StudentProfile
from app.db.session import auth, database
from app.dependencies.domain_access import get_managed_branch, get_visible_hostel, require_roles
from app.schemas.domain import (
    AdminAccountCreate,
    BedCreate,
    BedUpdate,
    BranchCreate,
    GuardianLinkCreate,
    HostelCreate,
    ManagerAccountCreate,
    StudentCreate,
    StudentUpdate,
)
from fastapi_user_auth.auth.models import User, UserRole


async def _create_user(
    account: AdminAccountCreate,
    role: UserRole,
    nickname: str = "",
) -> User:
    if database.engine.dialect.name == "postgresql":
        await database.async_execute(
            text("SELECT set_config('app.login_username', :login_username, true)"),
            {"login_username": account.username},
        )
    conditions = [User.username == account.username]
    if account.email is not None:
        conditions.append(User.email == str(account.email))
    existing = await database.async_scalar(select(User.id).where(or_(*conditions)))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A user with that username or email already exists.")

    user = User(
        username=account.username,
        email=str(account.email) if account.email is not None else None,
        password=auth.get_password_hash(account.password),
        nickname=nickname,
        role=role,
    )
    database.add(user)
    await database.async_flush()
    return user


async def create_hostel(payload: HostelCreate) -> Hostel:
    user = await _create_user(payload.admin, UserRole.ADMIN)
    hostel = Hostel(name=payload.name.strip(), owner_user_id=user.id)
    database.add(hostel)
    try:
        await database.async_flush()
    except IntegrityError as error:
        await database.async_rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="The hostel could not be created.") from error
    return hostel


async def create_branch(hostel_id: int, payload: BranchCreate, actor: User) -> Branch:
    await get_visible_hostel(actor, hostel_id)
    manager = await _create_user(payload.manager, UserRole.MANAGER)
    branch = Branch(
        hostel_id=hostel_id,
        name=payload.name.strip(),
        address=payload.address.strip() if payload.address else None,
        manager_user_id=manager.id,
    )
    database.add(branch)
    try:
        await database.async_flush()
    except IntegrityError as error:
        await database.async_rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="The branch name or manager assignment already exists."
        ) from error
    return branch


async def assign_branch_manager(branch_id: int, account: ManagerAccountCreate, actor: User) -> Branch:
    require_roles(actor, {UserRole.SUPER_ADMIN, UserRole.ADMIN})
    branch = await get_managed_branch(actor, branch_id)
    manager = await _create_user(account, UserRole.MANAGER)

    branch.manager_user_id = manager.id
    database.add(branch)
    try:
        await database.async_flush()
    except IntegrityError as error:
        await database.async_rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="That manager is already assigned to another branch.",
        ) from error
    return branch


async def create_student(branch_id: int, payload: StudentCreate, actor: User) -> tuple[User, StudentProfile]:
    branch = await get_managed_branch(actor, branch_id)
    student = await _create_user(payload, UserRole.STUDENT, payload.nickname or "")
    profile = StudentProfile(user_id=student.id, branch_id=branch.id)
    database.add(profile)
    await database.async_flush()
    return student, profile


async def link_guardian(student_user_id: int, payload: GuardianLinkCreate, actor: User) -> GuardianStudentLink:
    profile = await database.async_scalar(select(StudentProfile).where(StudentProfile.user_id == student_user_id))
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    await get_managed_branch(actor, profile.branch_id)

    if payload.new_guardian is not None:
        guardian = await _create_user(payload.new_guardian, UserRole.PARENT_GUARDIAN)
    else:
        guardian = await database.async_scalar(select(User).where(User.id == payload.guardian_user_id))
        if guardian is None or UserRole(guardian.role) != UserRole.PARENT_GUARDIAN:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guardian not found.")

    existing = await database.async_scalar(
        select(GuardianStudentLink.id).where(
            GuardianStudentLink.guardian_user_id == guardian.id,
            GuardianStudentLink.student_user_id == student_user_id,
        )
    )
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Guardian is already linked to this student.")

    link = GuardianStudentLink(
        guardian_user_id=guardian.id,
        student_user_id=student_user_id,
        branch_id=profile.branch_id,
    )
    database.add(link)
    await database.async_flush()
    return link


async def assign_bed(student_user_id: int, bed_id: int, actor: User) -> Bed:
    profile = await database.async_scalar(
        select(StudentProfile).where(StudentProfile.user_id == student_user_id).with_for_update()
    )
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    await get_managed_branch(actor, profile.branch_id)

    bed = await database.async_scalar(select(Bed).where(Bed.id == bed_id).with_for_update())
    if bed is None or bed.branch_id != profile.branch_id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found.")
    if bed.student_user_id not in (None, student_user_id):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Bed is already occupied.")

    previous_bed = await database.async_scalar(select(Bed).where(Bed.student_user_id == student_user_id).with_for_update())
    if previous_bed is not None and previous_bed.id != bed.id:
        previous_bed.student_user_id = None
        database.add(previous_bed)
    bed.student_user_id = student_user_id
    database.add(bed)
    try:
        await database.async_flush()
    except IntegrityError as error:
        await database.async_rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Student or bed assignment conflicts with an existing assignment."
        ) from error
    return bed


async def add_room_bed(room_id: int, payload: BedCreate, actor: User) -> Bed:
    room = await database.async_scalar(select(Room).where(Room.id == room_id).with_for_update())
    if room is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Room not found.")
    branch = await get_managed_branch(actor, room.branch_id)

    bed = Bed(room_id=room.id, branch_id=branch.id, label=payload.label.strip())
    database.add(bed)
    try:
        await database.async_flush()
    except IntegrityError as error:
        await database.async_rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A bed with that label already exists in this room.",
        ) from error
    return bed


async def _get_managed_student(student_user_id: int, actor: User) -> tuple[User, StudentProfile]:
    profile = await database.async_scalar(select(StudentProfile).where(StudentProfile.user_id == student_user_id))
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    await get_managed_branch(actor, profile.branch_id)
    student = await database.async_scalar(select(User).where(User.id == student_user_id))
    if student is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    return student, profile


async def update_student(student_user_id: int, payload: StudentUpdate, actor: User) -> tuple[User, StudentProfile]:
    student, profile = await _get_managed_student(student_user_id, actor)
    updates = payload.model_dump(exclude_unset=True)
    if "nickname" in updates:
        student.nickname = updates["nickname"] or ""
    if "email" in updates:
        student.email = str(updates["email"]) if updates["email"] is not None else None
    if "password" in updates and updates["password"]:
        student.password = auth.get_password_hash(updates["password"])
    if "is_active" in updates and updates["is_active"] is not None:
        student.is_active = updates["is_active"]
        if updates["is_active"] is False:
            student.delete_time = datetime.now(timezone.utc)
        else:
            student.delete_time = None
    database.add(student)
    try:
        await database.async_flush()
    except IntegrityError as error:
        await database.async_rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="A user with that email already exists.") from error
    return student, profile


async def deactivate_student(student_user_id: int, actor: User) -> None:
    student, _profile = await _get_managed_student(student_user_id, actor)
    assigned = await database.async_scalar(select(Bed).where(Bed.student_user_id == student_user_id).with_for_update())
    if assigned is not None:
        assigned.student_user_id = None
        database.add(assigned)
    student.is_active = False
    student.delete_time = datetime.now(timezone.utc)
    database.add(student)
    await database.async_flush()


async def update_bed(bed_id: int, payload: BedUpdate, actor: User) -> Bed:
    bed = await database.async_scalar(select(Bed).where(Bed.id == bed_id).with_for_update())
    if bed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found.")
    await get_managed_branch(actor, bed.branch_id)
    if payload.label is not None:
        bed.label = payload.label
    database.add(bed)
    try:
        await database.async_flush()
    except IntegrityError as error:
        await database.async_rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A bed with that label already exists in this room.",
        ) from error
    return bed


async def unassign_bed(bed_id: int, actor: User) -> Bed:
    bed = await database.async_scalar(select(Bed).where(Bed.id == bed_id).with_for_update())
    if bed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found.")
    await get_managed_branch(actor, bed.branch_id)
    bed.student_user_id = None
    database.add(bed)
    await database.async_flush()
    return bed


async def delete_bed(bed_id: int, actor: User) -> None:
    bed = await database.async_scalar(select(Bed).where(Bed.id == bed_id).with_for_update())
    if bed is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Bed not found.")
    await get_managed_branch(actor, bed.branch_id)
    if bed.student_user_id is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Occupied beds cannot be deleted.")
    await database.async_delete(bed)
