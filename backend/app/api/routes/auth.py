from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security.utils import get_authorization_scheme_param
from pydantic import BaseModel, ConfigDict, Field, SecretStr
from sqlalchemy import text

from app.core.config import settings
from app.db.session import auth, database
from fastapi_user_auth.auth.auth import AuthBackend
from fastapi_user_auth.auth.models import User, UserRole

router = APIRouter()
AUTH_COOKIE_PATH = "/api/v1"
LEGACY_AUTH_COOKIE_PATH = "/api/v1/auth"
AUTH_TOKEN_TTL_SECONDS = settings.auth_token_ttl_seconds


class LoginRequest(BaseModel):
    username: str
    password: SecretStr


class UserResponse(BaseModel):
    id: int
    username: str
    email: Optional[str] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None
    is_active: bool
    roles: List[str] = Field(default_factory=list)

    model_config = ConfigDict(from_attributes=True)


async def user_response(user: User) -> UserResponse:
    return UserResponse.model_validate(user).model_copy(update={"roles": [UserRole(user.role).value]})


def _set_auth_cookie(response: Response, token: str) -> None:
    response.delete_cookie(
        key="Authorization",
        path=LEGACY_AUTH_COOKIE_PATH,
        samesite="none",
        secure=True,
    )

    response.set_cookie(
        key="Authorization",
        value=f"bearer {token}",
        httponly=True,
        secure=True,
        samesite="none",
        max_age=AUTH_TOKEN_TTL_SECONDS,
        path=AUTH_COOKIE_PATH,
    )


async def get_current_user(request: Request) -> User:
    request.scope["auth"] = auth
    if database.engine.dialect.name == "postgresql":
        token_info = await auth._get_token_info(request)
        if token_info is not None:
            await database.async_execute(
                text(
                    "SELECT set_config('app.user_id', :user_id, true), " "set_config('app.login_username', :login_username, true)"
                ),
                {"user_id": str(token_info.id), "login_username": token_info.username},
            )
    user = await auth.get_current_user(request)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if database.engine.dialect.name == "postgresql":
        await database.async_execute(
            text(
                "SELECT set_config('app.user_id', :user_id, true), "
                "set_config('app.user_role', :user_role, true), "
                "set_config('app.login_username', :login_username, true)"
            ),
            {
                "user_id": str(user.id),
                "user_role": UserRole(user.role).value,
                "login_username": user.username,
            },
        )
    return user


@router.post("/login", response_model=UserResponse)
async def login(payload: LoginRequest, response: Response) -> UserResponse:
    if database.engine.dialect.name == "postgresql":
        await database.async_execute(
            text("SELECT set_config('app.login_username', :login_username, true)"),
            {"login_username": payload.username},
        )
    user = await auth.authenticate_user(payload.username, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = await auth.backend.token_store.write_token(user.dict())
    _set_auth_cookie(response, token)
    return await user_response(user)


@router.get("/me", response_model=UserResponse)
async def me(
    request: Request,
    response: Response,
    user: User = Depends(get_current_user),
) -> UserResponse:
    if not request.headers.get("Authorization"):
        cookie = request.cookies.get("Authorization")
        scheme, token = get_authorization_scheme_param(cookie or "")
        if scheme.lower() == "bearer" and token:
            _set_auth_cookie(response, token)
    return await user_response(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, response: Response) -> Response:
    token = AuthBackend.get_user_token(request)
    if token:
        await auth.backend.token_store.destroy_token(token)
    response.delete_cookie(key="Authorization", path=AUTH_COOKIE_PATH)
    response.delete_cookie(key="Authorization", path=LEGACY_AUTH_COOKIE_PATH)
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
