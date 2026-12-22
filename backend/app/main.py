from contextlib import asynccontextmanager
from typing import AsyncIterator, Dict

from fastapi import FastAPI
from starlette.middleware.cors import CORSMiddleware

from app.api.routes.auth import router as auth_router
from app.core.config import settings
from app.db.session import auth, database


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await auth.enforcer.load_policy()
    try:
        yield
    finally:
        await database.async_close()


app = FastAPI(title="Hostel Manager API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(database.asgi_middleware)
app.include_router(auth_router, prefix="/api/v1/auth", tags=["auth"])


@app.get("/health", tags=["health"])
async def health() -> Dict[str, str]:
    return {"status": "ok"}
