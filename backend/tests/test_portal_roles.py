from datetime import datetime

import pytest
from sqlalchemy import create_engine, insert
from sqlalchemy.exc import IntegrityError
from sqlmodel import SQLModel

from fastapi_user_auth.auth.models import User, UserRole


def test_user_role_is_stored_directly_on_user() -> None:
    role = User.__table__.c.role

    assert not role.nullable
    assert not role.foreign_keys
    assert {value.value for value in UserRole} == {
        "super_admin",
        "admin",
        "manager",
        "student",
        "parent_guardian",
    }


def test_user_rejects_unsupported_role() -> None:
    engine = create_engine("sqlite://")
    SQLModel.metadata.create_all(engine)
    with engine.begin() as connection:
        with pytest.raises(IntegrityError):
            connection.execute(
                insert(User.__table__).values(
                    create_time=datetime.now(),
                    username="invalid_role",
                    password="secret",
                    role="custom_role",
                    is_active=True,
                )
            )
