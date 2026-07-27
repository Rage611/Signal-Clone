import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.routers import health
from app.routers import auth as auth_router
from app.routers import contacts as contacts_router
from app.routers import conversations as conversations_router
from app.routers import ws_router
from app.ws.manager import manager as connection_manager
from app.ws import typing_tracker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("app.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Start the background typing expiry task
    task = asyncio.create_task(typing_tracker.typing_expiry_task(connection_manager))
    logger.info("Server started — typing expiry task running")
    yield
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        pass
    logger.info("Server shutdown")


app = FastAPI(
    title="Signal Clone API",
    version="0.1.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS if isinstance(settings.CORS_ORIGINS, list) else [settings.CORS_ORIGINS],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(auth_router.router, prefix="/api/auth")
app.include_router(contacts_router.router, prefix="/api/contacts")
app.include_router(conversations_router.router, prefix="/api/conversations")
app.include_router(ws_router.router, prefix="/api")
