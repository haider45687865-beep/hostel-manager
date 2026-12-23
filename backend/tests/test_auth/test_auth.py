import pytest

from fastapi_user_auth.auth import Auth
from fastapi_user_auth.auth.models import UserRole


async def test_create_role_user(auth: Auth):
    user = await auth.create_role_user("manager", username="manager_test")
    await auth.db.async_refresh(user)
    assert user.username == "manager_test"
    assert user.role == UserRole.MANAGER
    result = await auth.has_role_for_user(user.username, roles="manager")
    assert result


async def test_create_role_user_rejects_unsupported_roles(auth: Auth):
    with pytest.raises(ValueError):
        await auth.create_role_user("admin2")


async def test_authenticate_user(fake_auth: Auth):
    # error
    user = await fake_auth.authenticate_user("admin", "admin1")
    assert user is None

    # admin
    user = await fake_auth.authenticate_user("admin", "admin")
    assert user.username == "admin"
