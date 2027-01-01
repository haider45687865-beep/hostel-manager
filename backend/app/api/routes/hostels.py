from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.api.routes.auth import get_current_user
from app.db.domain_models import Bed, Branch, Hostel, Room, RoomOccupancyStatus, StudentProfile
from app.db.session import database
from app.dependencies.domain_access import (
    get_managed_branch,
    require_roles,
    visible_bed_ids,
    visible_branch_ids,
    visible_hostel_ids,
    visible_room_ids,
    visible_student_ids,
)
from app.schemas.domain import (
    BedAssignment,
    BedCreate,
    BedRead,
    BedUpdate,
    BranchCreate,
    BranchRead,
    BranchUpdate,
    GuardianLinkCreate,
    HostelCreate,
    HostelRead,
    ManagerAccountCreate,
    RoomCreate,
    RoomRead,
    RoomUpdate,
    StaffRead,
    StudentCreate,
    StudentRead,
    StudentUpdate,
)
from app.services.hostel import (
    add_room_bed,
    assign_bed,
    assign_branch_manager,
    create_branch,
    create_hostel,
    create_student,
    deactivate_student,
    delete_bed,
    link_guardian,
    unassign_bed,
    update_bed,
    update_student,
)
from fastapi_user_auth.auth.models import User, UserRole

router = APIRouter()
STAFF_ROLES = {UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.MANAGER}
ALL_ROLES = {*STAFF_ROLES, UserRole.STUDENT, UserRole.PARENT_GUARDIAN}


@router.post("/hostels", response_model=HostelRead, status_code=status.HTTP_201_CREATED)
async def post_hostel(
    payload: HostelCreate,
    user: User = Depends(get_current_user),
) -> Hostel:
    require_roles(user, {UserRole.SUPER_ADMIN})
    return await create_hostel(payload)


@router.get("/hostels", response_model=List[HostelRead])
async def list_hostels(user: User = Depends(get_current_user)) -> list[Hostel]:
    require_roles(user, {UserRole.SUPER_ADMIN, UserRole.ADMIN})
    result = await database.async_scalars(
        select(Hostel).where(Hostel.__table__.c.id.in_(visible_hostel_ids(user))).order_by(Hostel.name, Hostel.id)
    )
    return list(result.all())


@router.post(
    "/hostels/{hostel_id}/branches",
    response_model=BranchRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_branch(
    hostel_id: int,
    payload: BranchCreate,
    user: User = Depends(get_current_user),
) -> Branch:
    require_roles(user, {UserRole.SUPER_ADMIN, UserRole.ADMIN})
    return await create_branch(hostel_id, payload, user)


@router.get("/branches", response_model=List[BranchRead])
async def list_branches(
    hostel_id: Optional[int] = None,
    user: User = Depends(get_current_user),
) -> list[Branch]:
    require_roles(user, {UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.MANAGER})
    statement = select(Branch).where(Branch.__table__.c.id.in_(visible_branch_ids(user))).order_by(Branch.name, Branch.id)
    if hostel_id is not None:
        statement = statement.where(Branch.hostel_id == hostel_id)
    result = await database.async_scalars(statement)
    return list(result.all())


@router.patch("/branches/{branch_id}", response_model=BranchRead)
async def patch_branch(
    branch_id: int,
    payload: BranchUpdate,
    user: User = Depends(get_current_user),
) -> Branch:
    require_roles(user, {UserRole.SUPER_ADMIN, UserRole.ADMIN})
    branch = await get_managed_branch(user, branch_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(branch, key, value.strip() if isinstance(value, str) else value)
    database.add(branch)
    await database.async_flush()
    return branch


@router.put("/branches/{branch_id}/manager", response_model=BranchRead)
async def put_branch_manager(
    branch_id: int,
    payload: ManagerAccountCreate,
    user: User = Depends(get_current_user),
) -> Branch:
    return await assign_branch_manager(branch_id, payload, user)


@router.post(
    "/branches/{branch_id}/students",
    response_model=StudentRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_student(
    branch_id: int,
    payload: StudentCreate,
    user: User = Depends(get_current_user),
) -> StudentRead:
    require_roles(user, STAFF_ROLES)
    student, profile = await create_student(branch_id, payload, user)
    return StudentRead(
        user_id=student.id,
        branch_id=profile.branch_id,
        username=student.username,
        nickname=student.nickname,
        email=student.email,
        is_active=student.is_active,
    )


@router.get("/students", response_model=List[StudentRead])
async def list_students(
    branch_id: Optional[int] = None,
    user: User = Depends(get_current_user),
) -> list[StudentRead]:
    require_roles(user, ALL_ROLES)
    statement = (
        select(User.id, User.username, User.nickname, User.email, User.is_active, StudentProfile.branch_id)
        .join(StudentProfile, StudentProfile.user_id == User.id)
        .where(StudentProfile.__table__.c.user_id.in_(visible_student_ids(user)))
        .where(User.role == UserRole.STUDENT)
        .order_by(User.username, User.id)
    )
    if branch_id is not None:
        statement = statement.where(StudentProfile.branch_id == branch_id)
    rows = (await database.async_execute(statement)).all()
    return [
        StudentRead(
            user_id=row.id,
            username=row.username,
            nickname=row.nickname,
            branch_id=row.branch_id,
            email=row.email if user.role in STAFF_ROLES else None,
            is_active=row.is_active,
        )
        for row in rows
    ]


@router.patch("/students/{student_user_id}", response_model=StudentRead)
async def patch_student(
    student_user_id: int,
    payload: StudentUpdate,
    user: User = Depends(get_current_user),
) -> StudentRead:
    require_roles(user, STAFF_ROLES)
    student, profile = await update_student(student_user_id, payload, user)
    return StudentRead(
        user_id=student.id,
        branch_id=profile.branch_id,
        username=student.username,
        nickname=student.nickname,
        email=student.email,
        is_active=student.is_active,
    )


@router.delete("/students/{student_user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_student(
    student_user_id: int,
    user: User = Depends(get_current_user),
) -> None:
    require_roles(user, STAFF_ROLES)
    await deactivate_student(student_user_id, user)


@router.post("/students/{student_user_id}/guardians", status_code=status.HTTP_201_CREATED)
async def post_guardian_link(
    student_user_id: int,
    payload: GuardianLinkCreate,
    user: User = Depends(get_current_user),
) -> dict[str, int]:
    require_roles(user, STAFF_ROLES)
    link = await link_guardian(student_user_id, payload, user)
    if link.id is None:
        raise RuntimeError("Guardian link was saved without an identifier.")
    return {"id": link.id, "guardian_user_id": link.guardian_user_id, "student_user_id": link.student_user_id}


@router.put("/students/{student_user_id}/bed", response_model=BedRead)
async def put_student_bed(
    student_user_id: int,
    payload: BedAssignment,
    user: User = Depends(get_current_user),
) -> Bed:
    require_roles(user, STAFF_ROLES)
    return await assign_bed(student_user_id, payload.bed_id, user)


@router.get("/beds", response_model=List[BedRead])
async def list_beds(
    branch_id: Optional[int] = None,
    room_id: Optional[int] = None,
    user: User = Depends(get_current_user),
) -> list[Bed]:
    require_roles(user, ALL_ROLES)
    statement = (
        select(Bed).where(Bed.__table__.c.id.in_(visible_bed_ids(user))).order_by(Bed.branch_id, Bed.room_id, Bed.label, Bed.id)
    )
    if branch_id is not None:
        statement = statement.where(Bed.branch_id == branch_id)
    if room_id is not None:
        statement = statement.where(Bed.room_id == room_id)
    return list((await database.async_scalars(statement)).all())


@router.patch("/beds/{bed_id}", response_model=BedRead)
async def patch_bed(
    bed_id: int,
    payload: BedUpdate,
    user: User = Depends(get_current_user),
) -> Bed:
    require_roles(user, STAFF_ROLES)
    return await update_bed(bed_id, payload, user)


@router.delete("/beds/{bed_id}/assignment", status_code=status.HTTP_204_NO_CONTENT)
async def delete_bed_assignment(
    bed_id: int,
    user: User = Depends(get_current_user),
) -> None:
    require_roles(user, STAFF_ROLES)
    await unassign_bed(bed_id, user)


@router.delete("/beds/{bed_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_bed(
    bed_id: int,
    user: User = Depends(get_current_user),
) -> None:
    require_roles(user, STAFF_ROLES)
    await delete_bed(bed_id, user)


@router.get("/staff", response_model=List[StaffRead])
async def list_staff(user: User = Depends(get_current_user)) -> list[StaffRead]:
    require_roles(user, {UserRole.SUPER_ADMIN, UserRole.ADMIN})
    staff: list[StaffRead] = []
    hostels = list(
        (
            await database.async_scalars(
                select(Hostel).where(Hostel.__table__.c.id.in_(visible_hostel_ids(user))).order_by(Hostel.name, Hostel.id)
            )
        ).all()
    )
    for hostel in hostels:
        owner = await database.async_scalar(select(User).where(User.id == hostel.owner_user_id))
        if owner is not None:
            staff.append(
                StaffRead(
                    user_id=owner.id,
                    username=owner.username,
                    nickname=owner.nickname,
                    role=UserRole(owner.role).value,
                    hostel_id=hostel.id,
                    title=f"Admin of {hostel.name}",
                )
            )
    hostel_ids = [hostel.id for hostel in hostels]
    branches = list(
        (
            await database.async_scalars(
                select(Branch).where(Branch.__table__.c.hostel_id.in_(hostel_ids)).order_by(Branch.name, Branch.id)
            )
        ).all()
    )
    for branch in branches:
        manager = await database.async_scalar(select(User).where(User.id == branch.manager_user_id))
        if manager is not None:
            staff.append(
                StaffRead(
                    user_id=manager.id,
                    username=manager.username,
                    nickname=manager.nickname,
                    role=UserRole(manager.role).value,
                    hostel_id=branch.hostel_id,
                    branch_id=branch.id,
                    title=f"Manager of {branch.name}",
                )
            )
    return staff


@router.get("/rooms", response_model=List[RoomRead])
async def list_rooms(
    branch_id: Optional[int] = None,
    occupancy_status: Optional[RoomOccupancyStatus] = Query(default=None),
    user: User = Depends(get_current_user),
) -> list[RoomRead]:
    require_roles(user, ALL_ROLES)
    include_occupancy = UserRole(user.role) in STAFF_ROLES
    if occupancy_status is not None and not include_occupancy:
        raise HTTPException(status_code=403, detail="Room occupancy filters are only available to staff.")
    statement = (
        select(Room).where(Room.__table__.c.id.in_(visible_room_ids(user))).order_by(Room.branch_id, Room.room_number, Room.id)
    )
    if branch_id is not None:
        statement = statement.where(Room.branch_id == branch_id)
    rooms = (await database.async_scalars(statement)).all()
    return await _room_reads(rooms, include_occupancy, occupancy_status, user)


@router.get("/rooms/{room_id}", response_model=RoomRead)
async def get_room(
    room_id: int,
    user: User = Depends(get_current_user),
) -> RoomRead:
    require_roles(user, ALL_ROLES)
    room = await database.async_scalar(select(Room).where(Room.id == room_id, Room.__table__.c.id.in_(visible_room_ids(user))))
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found.")
    include_occupancy = UserRole(user.role) in STAFF_ROLES
    return (await _room_reads([room], include_occupancy, None, user))[0]


@router.post(
    "/rooms/{room_id}/beds",
    response_model=BedRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_room_bed(
    room_id: int,
    payload: BedCreate,
    user: User = Depends(get_current_user),
) -> Bed:
    require_roles(user, STAFF_ROLES)
    return await add_room_bed(room_id, payload, user)


@router.post(
    "/branches/{branch_id}/rooms",
    response_model=RoomRead,
    status_code=status.HTTP_201_CREATED,
)
async def post_room(
    branch_id: int,
    payload: RoomCreate,
    user: User = Depends(get_current_user),
) -> RoomRead:
    require_roles(user, STAFF_ROLES)
    branch = await get_managed_branch(user, branch_id)
    room = Room(branch_id=branch.id, room_number=payload.room_number.strip(), floor=payload.floor)
    database.add(room)
    try:
        await database.async_flush()
    except IntegrityError as error:
        await database.async_rollback()
        raise HTTPException(status_code=409, detail="A room with that number already exists in this branch.") from error

    for label in payload.bed_labels:
        database.add(Bed(room_id=room.id, branch_id=branch.id, label=label))
    await database.async_flush()
    return (await _room_reads([room], True, None, user))[0]


@router.patch("/rooms/{room_id}", response_model=RoomRead)
async def patch_room(
    room_id: int,
    payload: RoomUpdate,
    user: User = Depends(get_current_user),
) -> RoomRead:
    require_roles(user, STAFF_ROLES)
    room = await database.async_scalar(select(Room).where(Room.id == room_id))
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found.")
    await get_managed_branch(user, room.branch_id)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(room, key, value.strip() if isinstance(value, str) else value)
    database.add(room)
    await database.async_flush()
    return (await _room_reads([room], True, None, user))[0]


@router.delete("/rooms/{room_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_room(
    room_id: int,
    user: User = Depends(get_current_user),
) -> None:
    require_roles(user, STAFF_ROLES)
    room = await database.async_scalar(select(Room).where(Room.id == room_id).with_for_update())
    if room is None:
        raise HTTPException(status_code=404, detail="Room not found.")
    await get_managed_branch(user, room.branch_id)
    beds = (await database.async_scalars(select(Bed).where(Bed.room_id == room.id).with_for_update())).all()
    if any(bed.student_user_id is not None for bed in beds):
        raise HTTPException(status_code=409, detail="Occupied rooms cannot be deleted.")
    for bed in beds:
        await database.async_delete(bed)
    await database.async_delete(room)


async def _room_reads(
    rooms: list[Room],
    include_occupancy: bool,
    occupancy_filter: Optional[RoomOccupancyStatus],
    user: User,
) -> list[RoomRead]:
    if not rooms:
        return []

    room_ids = [room.id for room in rooms if room.id is not None]
    bed_statement = select(Bed).where(Bed.__table__.c.room_id.in_(room_ids))
    if UserRole(user.role) not in STAFF_ROLES:
        bed_statement = bed_statement.where(Bed.__table__.c.id.in_(visible_bed_ids(user)))
    beds = (await database.async_scalars(bed_statement.order_by(Bed.room_id, Bed.label, Bed.id))).all()
    beds_by_room: dict[int, list[Bed]] = {}
    for bed in beds:
        beds_by_room.setdefault(bed.room_id, []).append(bed)

    room_reads = []
    for room in rooms:
        if room.id is None:
            raise RuntimeError("A persisted room is missing its identifier.")
        room_reads.append(_room_read(room, beds_by_room.get(room.id, []), include_occupancy))
    if occupancy_filter is not None:
        room_reads = [room for room in room_reads if room.occupancy_status == occupancy_filter]
    return room_reads


def _room_read(room: Room, beds: list[Bed], include_occupancy: bool) -> RoomRead:
    capacity = len(beds)
    occupied_beds = sum(bed.student_user_id is not None for bed in beds)
    available_beds = capacity - occupied_beds
    if occupied_beds == 0:
        occupancy_status = RoomOccupancyStatus.EMPTY
    elif available_beds == 0:
        occupancy_status = RoomOccupancyStatus.FULL
    else:
        occupancy_status = RoomOccupancyStatus.PARTIALLY_OCCUPIED

    return RoomRead(
        id=room.id,
        branch_id=room.branch_id,
        room_number=room.room_number,
        floor=room.floor,
        beds=[BedRead.model_validate(bed) for bed in beds],
        capacity=capacity if include_occupancy else None,
        occupied_beds=occupied_beds if include_occupancy else None,
        available_beds=available_beds if include_occupancy else None,
        occupancy_status=occupancy_status if include_occupancy else None,
        is_full=capacity > 0 and available_beds == 0 if include_occupancy else None,
    )
