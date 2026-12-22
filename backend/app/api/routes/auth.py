from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, ConfigDict, SecretStr

from app.core.config import settings
from app.db.session import auth
from fastapi_user_auth.auth.auth import AuthBackend
from fastapi_user_auth.auth.models import User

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

    model_config = ConfigDict(from_attributes=True)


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
async def login(payload: LoginRequest, response: Response) -> User:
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
    return user


@router.get("/me", response_model=UserResponse)
async def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(request: Request, response: Response) -> Response:
    token = AuthBackend.get_user_token(request)
    if token:
        await auth.backend.token_store.destroy_token(token)
    response.delete_cookie(key="Authorization", path="/api/v1/auth")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response
