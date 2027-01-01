from datetime import date, datetime
from typing import Optional

import pytest
from fastapi import Depends
from fastapi_amis_admin.models import Field
from sqlmodel import SQLModel

from fastapi_user_auth.auth.models import User, UserRole


# Custom auth model with additional profile fields.
class MyUser(SQLModel, table=True):
    __tablename__ = "auth_user_custom"

    id: Optional[int] = Field(default=None, primary_key=True)
    create_time: datetime = Field(default_factory=datetime.now)
    username: str = Field(unique=True, index=True, nullable=False)
    password: str
    role: UserRole = UserRole.STUDENT
    is_active: bool = True
    delete_time: Optional[datetime] = None
    nickname: Optional[str] = None
    avatar: Optional[str] = None
    point: float = Field(default=0, title="积分", description="用户积分")
    phone: str = Field("", title="手机号", max_length=15)
    parent_id: Optional[int] = Field(None, title="上级", foreign_key="auth_user.id")
    birthday: Optional[date] = Field(None, title="出生日期")
    location: str = Field("", title="位置")

    @property
    def is_authenticated(self) -> bool:
        return self.is_active and self.delete_time is None


@pytest.mark.parametrize("logins", ["admin"], indirect=True)
async def test_custom_user_model(fake_auth, logins):
    # 使用自定义的`User`模型,创建auth对象
    fake_auth.user_model = MyUser
    fake_auth.db.add(
        MyUser(
            id=logins.user.id,
            username=logins.user.username,
            password="unused",
            role=logins.user.role,
            is_active=logins.user.is_active,
            nickname=logins.user.nickname,
            avatar=logins.user.avatar,
        )
    )
    await fake_auth.db.async_commit()
    app = logins.app
    client = logins.client

    #  注册auth用户管理路由
    @app.get("/get_user")
    async def get_user(user: MyUser = Depends(fake_auth.get_current_user)):
        assert isinstance(user, MyUser)
        user.point = 100
        user.phone = "123456789"
        return user

    try:
        response = client.get("/get_user")
        data = response.json()
        assert "parent_id" in data
        assert data["point"] == 100
        assert data["phone"] == "123456789"
    finally:
        fake_auth.user_model = User
