from datetime import datetime, time, timedelta, timezone
from typing import Optional

from fastapi import HTTPException, status
from sqlalchemy import desc, select

from app.db.domain_models import (
    AttendanceAudit,
    AttendancePunctuality,
    AttendanceRecord,
    AttendanceStatus,
    StudentProfile,
)
from app.db.session import database
from app.dependencies.domain_access import get_managed_branch, visible_branch_ids, visible_student_ids
from app.schemas.domain import AttendanceUpdate
from fastapi_user_auth.auth.models import User, UserRole

LOCAL_TIMEZONE = timezone(timedelta(hours=5))
QUIET_HOURS_START = time(0, 0)
QUIET_HOURS_END = time(5, 0)
LATE_AFTER = time(22, 0)


def _is_quiet_hours(value: datetime) -> bool:
    local_time = value.astimezone(LOCAL_TIMEZONE).timetz().replace(tzinfo=None)
    return QUIET_HOURS_START <= local_time < QUIET_HOURS_END


def _ensure_marking_allowed(now: datetime) -> None:
    if _is_quiet_hours(now):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Attendance cannot be marked or updated between 12:00 AM and 5:00 AM (UTC+05:00).",
        )


def _status_after(previous: Optional[AttendanceStatus]) -> AttendanceStatus:
    if previous is None or previous == AttendanceStatus.CHECK_OUT:
        return AttendanceStatus.CHECK_IN
    return AttendanceStatus.CHECK_OUT


def _punctuality_for(status_value: AttendanceStatus, occurred_at: datetime) -> Optional[AttendancePunctuality]:
    if status_value != AttendanceStatus.CHECK_IN:
        return None
    local_time = occurred_at.astimezone(LOCAL_TIMEZONE).timetz().replace(tzinfo=None)
    return AttendancePunctuality.LATE if local_time > LATE_AFTER else AttendancePunctuality.ON_TIME


def _snapshot(record: AttendanceRecord) -> dict[str, object]:
    return {
        "id": record.id,
        "student_user_id": record.student_user_id,
        "branch_id": record.branch_id,
        "status": AttendanceStatus(record.status).value,
        "punctuality": AttendancePunctuality(record.punctuality).value if record.punctuality else None,
        "occurred_at": record.occurred_at.isoformat(),
        "created_by_user_id": record.created_by_user_id,
        "updated_by_user_id": record.updated_by_user_id,
    }


def _add_audit(
    record: AttendanceRecord,
    actor_user_id: int,
    action: str,
    before: Optional[dict[str, object]],
) -> None:
    database.add(
        AttendanceAudit(
            attendance_id=record.id,
            student_user_id=record.student_user_id,
            branch_id=record.branch_id,
            actor_user_id=actor_user_id,
            action=action,
            before_state=before,
            after_state=_snapshot(record),
        )
    )


async def mark_attendance(student_user_id: int, actor: User) -> AttendanceRecord:
    now = datetime.now(timezone.utc)
    _ensure_marking_allowed(now)

    profile = await database.async_scalar(
        select(StudentProfile).where(StudentProfile.user_id == student_user_id).with_for_update()
    )
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    await get_managed_branch(actor, profile.branch_id)

    previous = await database.async_scalar(
        select(AttendanceRecord)
        .where(AttendanceRecord.student_user_id == student_user_id)
        .order_by(desc(AttendanceRecord.occurred_at), desc(AttendanceRecord.id))
        .limit(1)
    )
    next_status = _status_after(AttendanceStatus(previous.status) if previous else None)
    record = AttendanceRecord(
        student_user_id=student_user_id,
        branch_id=profile.branch_id,
        status=next_status,
        punctuality=_punctuality_for(next_status, now),
        occurred_at=now,
        created_by_user_id=actor.id,
        updated_by_user_id=actor.id,
        created_at=now,
        updated_at=now,
    )
    database.add(record)
    await database.async_flush()
    _add_audit(record, actor.id, "created", None)
    await database.async_flush()
    return record


async def update_attendance(
    attendance_id: int,
    payload: AttendanceUpdate,
    actor: User,
) -> AttendanceRecord:
    now = datetime.now(timezone.utc)
    _ensure_marking_allowed(now)
    occurred_at = payload.occurred_at.astimezone(timezone.utc)
    if occurred_at > now:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Attendance cannot be recorded in the future.",
        )
    _ensure_marking_allowed(occurred_at)

    record = await database.async_scalar(select(AttendanceRecord).where(AttendanceRecord.id == attendance_id).with_for_update())
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance record not found.")
    await get_managed_branch(actor, record.branch_id)

    profile = await database.async_scalar(
        select(StudentProfile).where(StudentProfile.user_id == record.student_user_id).with_for_update()
    )
    if profile is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Student not found.")
    before_target = _snapshot(record)
    record.occurred_at = occurred_at

    records = (
        await database.async_scalars(
            select(AttendanceRecord)
            .where(AttendanceRecord.student_user_id == record.student_user_id)
            .order_by(AttendanceRecord.occurred_at, AttendanceRecord.id)
            .with_for_update()
        )
    ).all()
    previous_status = None
    changed_records = []
    for item in records:
        old_snapshot = _snapshot(item)
        expected_status = _status_after(previous_status)
        item.status = expected_status
        item.punctuality = _punctuality_for(expected_status, item.occurred_at)
        previous_status = expected_status

        if item.id == record.id or old_snapshot != _snapshot(item):
            item.updated_by_user_id = actor.id
            item.updated_at = now
            database.add(item)
            changed_records.append((item, before_target if item.id == record.id else old_snapshot))

    await database.async_flush()
    for changed, before in changed_records:
        _add_audit(changed, actor.id, "updated", before)
    await database.async_flush()
    return record


async def list_attendance(
    actor: User,
    student_user_id: Optional[int] = None,
    branch_id: Optional[int] = None,
    limit: int = 100,
    offset: int = 0,
) -> list[AttendanceRecord]:
    statement = select(AttendanceRecord).order_by(
        desc(AttendanceRecord.occurred_at),
        desc(AttendanceRecord.id),
    )
    if UserRole(actor.role) in {UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.MANAGER}:
        statement = statement.where(AttendanceRecord.__table__.c.branch_id.in_(visible_branch_ids(actor)))
    else:
        statement = statement.where(AttendanceRecord.__table__.c.student_user_id.in_(visible_student_ids(actor)))
    if student_user_id is not None:
        statement = statement.where(AttendanceRecord.student_user_id == student_user_id)
    if branch_id is not None:
        statement = statement.where(AttendanceRecord.branch_id == branch_id)
    statement = statement.limit(limit).offset(offset)
    result = await database.async_scalars(statement)
    return list(result.all())


async def list_attendance_audit(attendance_id: int, actor: User) -> list[AttendanceAudit]:
    record = await database.async_scalar(select(AttendanceRecord).where(AttendanceRecord.id == attendance_id))
    if record is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Attendance record not found.")
    await get_managed_branch(actor, record.branch_id)

    result = await database.async_scalars(
        select(AttendanceAudit)
        .where(
            AttendanceAudit.attendance_id == attendance_id,
            AttendanceAudit.branch_id == record.branch_id,
            AttendanceAudit.student_user_id == record.student_user_id,
        )
        .order_by(AttendanceAudit.created_at, AttendanceAudit.id)
    )
    return list(result.all())
