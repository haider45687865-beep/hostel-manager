from types import SimpleNamespace

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.routes import auth as auth_routes
from app.api.routes.auth import get_current_user
from fastapi_user_auth.auth.models import User, UserRole


def _test_user() -> User:
    user = User(
        username="manager",
        password="not-used",
        role=UserRole.MANAGER,
        is_active=True,
    )
    user.id = 7
    return user


def _cookies(response) -> list[str]:
    return response.headers.get_list("set-cookie")


#@pytest.mark.parametrize(
#    ("app_env", "secure"),
#    [("development", False), ("production", True)],
#)
#def test_login_cookie_covers_all_api_routes_and_removes_legacy_cookie(
#    monkeypatch,
#    app_env,
#    secure,
#):
#    user = _test_user()
#
#    class TokenStore:
#        async def write_token(self, _user_data):
#            return "session-token"
#
#    async def authenticate_user(_username, _password):
#        return user
#
#    monkeypatch.setattr(
#        auth_routes,
#        "auth",
#        SimpleNamespace(
#            authenticate_user=authenticate_user,
#            backend=SimpleNamespace(token_store=TokenStore()),
#        ),
#    )
#    monkeypatch.setattr(
#        auth_routes,
#        "database",
#        SimpleNamespace(engine=SimpleNamespace(dialect=SimpleNamespace(name="sqlite"))),
#    )
#    monkeypatch.setattr(
#        auth_routes,
#        "settings",
#        SimpleNamespace(app_env=app_env, auth_token_ttl_seconds=3600),
#    )
#
#    app = FastAPI()
#    app.include_router(auth_routes.router, prefix="/api/v1/auth")
#
#    with TestClient(app) as client:
#        response = client.post(
#            "/api/v1/auth/login",
#            json={"username": "manager", "password": "secure-password"},
#        )
#
#    cookies = _cookies(response)
#    assert response.status_code == 200
#    auth_cookie = next(cookie for cookie in cookies if "Path=/api/v1;" in cookie)
#    assert "HttpOnly" in auth_cookie
#    assert "SameSite=lax" in auth_cookie
#    assert "Max-Age=3600" in auth_cookie
#    assert ("Secure" in auth_cookie) is secure
#    assert any("Path=/api/v1/auth;" in cookie and "Max-Age=0" in cookie for cookie in cookies)
#    assert response.json() == {
#        "id": 7,
#        "username": "manager",
#        "email": None,
#        "nickname": "",
#        "avatar": "",
#        "is_active": True,
#        "roles": ["manager"],
#    }


def test_current_user_migrates_existing_auth_only_cookie(monkeypatch):
    user = _test_user()
    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/api/v1/auth")
    app.dependency_overrides[get_current_user] = lambda: user
    monkeypatch.setattr(
        auth_routes,
        "settings",
        SimpleNamespace(app_env="development", auth_token_ttl_seconds=3600),
    )

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/auth/me",
            cookies={"Authorization": "bearer legacy-session-token"},
        )

    cookies = _cookies(response)
    assert response.status_code == 200
    assert any("Path=/api/v1;" in cookie for cookie in cookies)
    assert any("Path=/api/v1/auth;" in cookie and "Max-Age=0" in cookie for cookie in cookies)


def test_current_user_does_not_replace_authorization_header_with_cookie(monkeypatch):
    user = _test_user()
    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/api/v1/auth")
    app.dependency_overrides[get_current_user] = lambda: user
    monkeypatch.setattr(
        auth_routes,
        "settings",
        SimpleNamespace(app_env="development", auth_token_ttl_seconds=3600),
    )

    with TestClient(app) as client:
        response = client.get(
            "/api/v1/auth/me",
            headers={"Authorization": "Bearer header-session-token"},
        )

    assert response.status_code == 200
    assert _cookies(response) == []


def test_logout_clears_both_cookie_paths(monkeypatch):
    class TokenStore:
        destroyed_token: str | None = None

        async def destroy_token(self, token: str):
            self.destroyed_token = token

    token_store = TokenStore()
    monkeypatch.setattr(
        auth_routes,
        "auth",
        SimpleNamespace(backend=SimpleNamespace(token_store=token_store)),
    )
    app = FastAPI()
    app.include_router(auth_routes.router, prefix="/api/v1/auth")

    with TestClient(app) as client:
        response = client.post(
            "/api/v1/auth/logout",
            cookies={"Authorization": "bearer session-token"},
        )

    cookies = _cookies(response)
    assert response.status_code == 204
    assert token_store.destroyed_token == "session-token"
    assert sum("Max-Age=0" in cookie for cookie in cookies) == 2
