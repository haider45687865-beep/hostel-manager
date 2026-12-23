from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, Optional

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Index,
    String,
    UniqueConstraint,
)
from sqlmodel import Field, SQLModel


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


class AttendanceStatus(str, Enum):
    CHECK_IN = "check_in"
    CHECK_OUT = "check_out"


class AttendancePunctuality(str, Enum):
    ON_TIME = "on_time"
    LATE = "late"


class RoomOccupancyStatus(str, Enum):
    EMPTY = "empty"
    PARTIALLY_OCCUPIED = "partially_occupied"
    FULL = "full"


class Hostel(SQLModel, table=True):  # type: ignore[call-arg]
    __tablename__ = "hostel"

    id: Optional[int] = Field(default=None, primary_key=True)
    name: str = Field(sa_column=Column(String(120), nullable=False))
    owner_user_id: int = Field(foreign_key="auth_user.id", unique=True, index=True)
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class Branch(SQLModel, table=True):  # type: ignore[call-arg]
    __tablename__ = "hostel_branch"
    __table_args__ = (UniqueConstraint("hostel_id", "name", name="uq_hostel_branch_name"),)

    id: Optional[int] = Field(default=None, primary_key=True)
    hostel_id: int = Field(foreign_key="hostel.id", index=True)
    name: str = Field(sa_column=Column(String(120), nullable=False))
    address: Optional[str] = Field(default=None, sa_column=Column(String(500), nullable=True))
    manager_user_id: int = Field(
        foreign_key="auth_user.id",
        unique=True,
        index=True,
    )
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class Room(SQLModel, table=True):  # type: ignore[call-arg]
    __tablename__ = "hostel_room"
    __table_args__ = (
        UniqueConstraint("branch_id", "room_number", name="uq_hostel_room_branch_number"),
        UniqueConstraint("id", "branch_id", name="uq_hostel_room_id_branch"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    branch_id: int = Field(foreign_key="hostel_branch.id", index=True)
    room_number: str = Field(sa_column=Column(String(40), nullable=False))
    floor: Optional[str] = Field(default=None, sa_column=Column(String(40), nullable=True))
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class Bed(SQLModel, table=True):  # type: ignore[call-arg]
    __tablename__ = "hostel_bed"
    __table_args__ = (
        UniqueConstraint("room_id", "label", name="uq_hostel_bed_room_label"),
        ForeignKeyConstraint(
            ["room_id", "branch_id"],
            ["hostel_room.id", "hostel_room.branch_id"],
            name="fk_hostel_bed_room_branch",
        ),
        ForeignKeyConstraint(
            ["student_user_id", "branch_id"],
            ["hostel_student_profile.user_id", "hostel_student_profile.branch_id"],
            name="fk_hostel_bed_student_profile",
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    room_id: int = Field(index=True)
    branch_id: int = Field(foreign_key="hostel_branch.id", index=True)
    label: str = Field(sa_column=Column(String(40), nullable=False))
    student_user_id: Optional[int] = Field(
        default=None,
        unique=True,
        index=True,
    )


class StudentProfile(SQLModel, table=True):  # type: ignore[call-arg]
    __tablename__ = "hostel_student_profile"
    __table_args__ = (UniqueConstraint("user_id", "branch_id", name="uq_hostel_student_branch"),)

    user_id: int = Field(primary_key=True, foreign_key="auth_user.id")
    branch_id: int = Field(foreign_key="hostel_branch.id", index=True)
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class GuardianStudentLink(SQLModel, table=True):  # type: ignore[call-arg]
    __tablename__ = "hostel_guardian_student"
    __table_args__ = (
        UniqueConstraint("guardian_user_id", "student_user_id", name="uq_guardian_student_link"),
        ForeignKeyConstraint(
            ["student_user_id", "branch_id"],
            ["hostel_student_profile.user_id", "hostel_student_profile.branch_id"],
            name="fk_guardian_student_profile",
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    guardian_user_id: int = Field(foreign_key="auth_user.id", index=True)
    student_user_id: int = Field(index=True)
    branch_id: int = Field(foreign_key="hostel_branch.id", index=True)
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class AttendanceRecord(SQLModel, table=True):  # type: ignore[call-arg]
    __tablename__ = "hostel_attendance"
    __table_args__ = (
        ForeignKeyConstraint(
            ["student_user_id", "branch_id"],
            ["hostel_student_profile.user_id", "hostel_student_profile.branch_id"],
            name="fk_attendance_student_profile",
        ),
        CheckConstraint(
            "status IN ('check_in', 'check_out')",
            name="ck_hostel_attendance_status",
        ),
        CheckConstraint(
            "punctuality IN ('on_time', 'late')",
            name="ck_hostel_attendance_punctuality",
        ),
        Index("ix_hostel_attendance_student_time", "student_user_id", "occurred_at", "id"),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    student_user_id: int = Field(index=True)
    branch_id: int = Field(foreign_key="hostel_branch.id", index=True)
    status: AttendanceStatus = Field(sa_column=Column(String(16), nullable=False))
    punctuality: Optional[AttendancePunctuality] = Field(sa_column=Column(String(16), nullable=True))
    occurred_at: datetime = Field(sa_column=Column(DateTime(timezone=True), nullable=False))
    created_by_user_id: int = Field(foreign_key="auth_user.id")
    updated_by_user_id: int = Field(foreign_key="auth_user.id")
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
    updated_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )


class AttendanceAudit(SQLModel, table=True):  # type: ignore[call-arg]
    __tablename__ = "hostel_attendance_audit"
    __table_args__ = (
        CheckConstraint(
            "action IN ('created', 'updated')",
            name="ck_hostel_attendance_audit_action",
        ),
    )

    id: Optional[int] = Field(default=None, primary_key=True)
    attendance_id: int = Field(foreign_key="hostel_attendance.id", index=True)
    student_user_id: int = Field(foreign_key="auth_user.id", index=True)
    branch_id: int = Field(foreign_key="hostel_branch.id", index=True)
    actor_user_id: int = Field(foreign_key="auth_user.id")
    action: str = Field(sa_column=Column(String(16), nullable=False))
    before_state: Optional[Dict[str, Any]] = Field(default=None, sa_column=Column(JSON, nullable=True))
    after_state: Dict[str, Any] = Field(sa_column=Column(JSON, nullable=False))
    created_at: datetime = Field(
        default_factory=utc_now,
        sa_column=Column(DateTime(timezone=True), nullable=False),
    )
