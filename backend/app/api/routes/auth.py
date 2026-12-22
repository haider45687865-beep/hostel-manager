from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, SecretStr

from app.core.config import settings
from app.db.session import auth, database
from fastapi_user_auth.auth.auth import AuthBackend
from fastapi_user_auth.auth.models import Role, User

router = APIRouter()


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
    role = await database.async_get(Role, user.role_id) if user.role_id is not None else None
    roles = [role.key] if role is not None else []
    return UserResponse.model_validate(user).model_copy(update={"roles": roles})


async def get_current_user(request: Request) -> User:
    request.scope["auth"] = auth
    user = await auth.get_current_user(request)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


@router.post("/login", response_model=UserResponse)
async def login(payload: LoginRequest, response: Response) -> UserResponse:
    user = await auth.authenticate_user(payload.username, payload.password)
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Bearer"},
        )

    token = await auth.backend.token_store.write_token(user.dict())
    response.set_cookie(
        key="Authorization",
        value=f"bearer {token}",
        httponly=True,
        secure=settings.app_env == "production",
        samesite="lax",
        max_age=settings.auth_token_ttl_seconds,
        path="/api/v1/auth",
    )
    return await user_response(user)


@router.get("/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)) -> UserResponse:
    return await user_response(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, response: Response) -> Response:
    token = AuthBackend.get_user_token(request)
    if token:
        await auth.backend.token_store.destroy_token(token)
    response.delete_cookie(key="Authorization", path="/api/v1/auth")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
