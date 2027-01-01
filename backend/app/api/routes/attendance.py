from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.routes.auth import get_current_user
from app.db.domain_models import AttendanceAudit, AttendanceRecord
from app.dependencies.domain_access import get_managed_branch, require_roles
from app.schemas.domain import AttendanceAuditRead, AttendanceMark, AttendanceRead, AttendanceUpdate
from app.services.attendance import list_attendance, list_attendance_audit, mark_attendance, update_attendance
from fastapi_user_auth.auth.models import User, UserRole

router = APIRouter()
ALL_ROLES = {
    UserRole.SUPER_ADMIN,
    UserRole.ADMIN,
    UserRole.MANAGER,
    UserRole.STUDENT,
    UserRole.PARENT_GUARDIAN,
}
STAFF_ROLES = {UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.MANAGER}


@router.get("/attendance", response_model=List[AttendanceRead])
async def get_attendance(
    student_user_id: Optional[int] = None,
    branch_id: Optional[int] = None,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    user: User = Depends(get_current_user),
) -> list[AttendanceRecord]:
    role = UserRole(user.role)
    require_roles(user, ALL_ROLES)

    if role == UserRole.STUDENT:
        if student_user_id is not None and student_user_id != user.id:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance not found.")
        student_user_id = user.id
    elif role in {UserRole.ADMIN, UserRole.MANAGER, UserRole.SUPER_ADMIN} and branch_id is not None:
        await get_managed_branch(user, branch_id)

    return await list_attendance(
        actor=user,
        student_user_id=student_user_id,
        branch_id=branch_id,
        limit=limit,
        offset=offset,
    )


@router.post("/attendance/mark", response_model=AttendanceRead, status_code=status.HTTP_201_CREATED)
async def post_attendance_mark(
    payload: AttendanceMark,
    user: User = Depends(get_current_user),
) -> AttendanceRecord:
    require_roles(user, STAFF_ROLES)
    return await mark_attendance(payload.student_user_id, user)


@router.patch("/attendance/{attendance_id}", response_model=AttendanceRead)
async def patch_attendance(
    attendance_id: int,
    payload: AttendanceUpdate,
    user: User = Depends(get_current_user),
) -> AttendanceRecord:
    require_roles(user, STAFF_ROLES)
    return await update_attendance(attendance_id, payload, user)


@router.get("/attendance/{attendance_id}/audit", response_model=List[AttendanceAuditRead])
async def get_attendance_audit(
    attendance_id: int,
    user: User = Depends(get_current_user),
) -> list[AttendanceAudit]:
    require_roles(user, STAFF_ROLES)
    return await list_attendance_audit(attendance_id, user)
