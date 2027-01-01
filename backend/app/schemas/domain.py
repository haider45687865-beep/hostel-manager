from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.db.domain_models import RoomOccupancyStatus


class AdminAccountCreate(BaseModel):
    username: str = Field(min_length=3, max_length=40)
    password: str = Field(min_length=12, max_length=128)
    email: Optional[EmailStr] = None


class ManagerAccountCreate(AdminAccountCreate):
    pass


class HostelCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    admin: AdminAccountCreate


class HostelRead(BaseModel):
    id: int
    name: str
    owner_user_id: int

    model_config = ConfigDict(from_attributes=True)


class BranchCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    address: Optional[str] = Field(default=None, max_length=500)
    manager: ManagerAccountCreate


class BranchRead(BaseModel):
    id: int
    hostel_id: int
    name: str
    address: Optional[str]
    manager_user_id: int

    model_config = ConfigDict(from_attributes=True)


class BranchUpdate(BaseModel):
    name: Optional[str] = Field(default=None, min_length=1, max_length=120)
    address: Optional[str] = Field(default=None, max_length=500)


class StudentCreate(AdminAccountCreate):
    nickname: Optional[str] = Field(default=None, max_length=40)


class GuardianLinkCreate(BaseModel):
    guardian_user_id: Optional[int] = None
    new_guardian: Optional[AdminAccountCreate] = None

    @model_validator(mode="after")
    def require_one_guardian_source(self):
        if (self.guardian_user_id is None) == (self.new_guardian is None):
            raise ValueError("Provide either guardian_user_id or new_guardian.")
        return self


class StudentRead(BaseModel):
    user_id: int
    branch_id: int
    username: str
    nickname: Optional[str]
    email: Optional[str] = None
    is_active: bool = True


class StudentUpdate(BaseModel):
    nickname: Optional[str] = Field(default=None, max_length=40)
    email: Optional[EmailStr] = None
    password: Optional[str] = Field(default=None, min_length=12, max_length=128)
    is_active: Optional[bool] = None


class BedCreate(BaseModel):
    label: str = Field(min_length=1, max_length=40)

    @field_validator("label")
    @classmethod
    def normalize_label(cls, label: str) -> str:
        normalized = label.strip()
        if not normalized:
            raise ValueError("Bed labels cannot be empty.")
        return normalized


class BedRead(BaseModel):
    id: int
    room_id: int
    branch_id: int
    label: str
    student_user_id: Optional[int]

    model_config = ConfigDict(from_attributes=True)


class RoomCreate(BaseModel):
    room_number: str = Field(min_length=1, max_length=40)
    floor: Optional[str] = Field(default=None, max_length=40)
    bed_labels: List[str] = Field(min_length=1, max_length=100)

    @field_validator("bed_labels")
    @classmethod
    def validate_unique_bed_labels(cls, labels: List[str]) -> List[str]:
        normalized = [label.strip() for label in labels]
        if any(not label for label in normalized):
            raise ValueError("Bed labels cannot be empty.")
        if len(set(normalized)) != len(normalized):
            raise ValueError("Bed labels must be unique within a room.")
        return normalized


class RoomUpdate(BaseModel):
    room_number: Optional[str] = Field(default=None, min_length=1, max_length=40)
    floor: Optional[str] = Field(default=None, max_length=40)


class RoomRead(BaseModel):
    id: int
    branch_id: int
    room_number: str
    floor: Optional[str]
    beds: List[BedRead]
    capacity: Optional[int] = None
    occupied_beds: Optional[int] = None
    available_beds: Optional[int] = None
    occupancy_status: Optional[RoomOccupancyStatus] = None
    is_full: Optional[bool] = None


class BedUpdate(BaseModel):
    label: Optional[str] = Field(default=None, min_length=1, max_length=40)

    @field_validator("label")
    @classmethod
    def normalize_update_label(cls, label: Optional[str]) -> Optional[str]:
        if label is None:
            return None
        normalized = label.strip()
        if not normalized:
            raise ValueError("Bed labels cannot be empty.")
        return normalized


class BedAssignment(BaseModel):
    bed_id: int


class StaffRead(BaseModel):
    user_id: int
    username: str
    nickname: Optional[str]
    role: str
    hostel_id: Optional[int] = None
    branch_id: Optional[int] = None
    title: str


class AttendanceMark(BaseModel):
    student_user_id: int


class AttendanceUpdate(BaseModel):
    occurred_at: datetime

    @field_validator("occurred_at")
    @classmethod
    def require_timezone(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("occurred_at must include a timezone.")
        return value


class AttendanceRead(BaseModel):
    id: int
    student_user_id: int
    branch_id: int
    status: str
    punctuality: Optional[str]
    occurred_at: datetime
    created_by_user_id: int
    updated_by_user_id: int

    model_config = ConfigDict(from_attributes=True)


class AttendanceAuditRead(BaseModel):
    id: int
    attendance_id: int
    student_user_id: int
    branch_id: int
    actor_user_id: int
    action: str
    before_state: Optional[dict]
    after_state: dict
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
