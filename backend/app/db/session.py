from sqlalchemy_database import AsyncDatabase

from app.core.config import settings
from app.db import models  # noqa: F401
from fastapi_user_auth.auth import Auth
from fastapi_user_auth.auth.backends.db import DbTokenStore

database = AsyncDatabase.create(settings.database_url)
auth = Auth(
    db=database,
    token_store=DbTokenStore(database, expire_seconds=settings.auth_token_ttl_seconds),
)
