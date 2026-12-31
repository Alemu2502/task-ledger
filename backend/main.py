"""Application entrypoint and Dependency Injection composition root."""

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.config import Settings
from backend.controllers import get_transfer_service, router
from backend.middleware import TraceContextMiddleware
from backend.repository import SqliteLedgerRepository
from backend.service import ConsoleNotificationSink, TransferService

def create_app(db_path: str | None = None) -> FastAPI:
    settings = Settings.load()
    resolved_db = db_path if db_path is not None else settings.database_url

    repository = SqliteLedgerRepository(db_path=resolved_db)
    sink = ConsoleNotificationSink()
    service = TransferService(
        repository=repository,
        sink=sink,
        max_notification_concurrency=settings.max_concurrency,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
        await repository.init_schema()
        yield

    app = FastAPI(title="TaskLedger API", version="1.0.0", lifespan=lifespan)

    app.add_middleware(TraceContextMiddleware)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
        expose_headers=["X-Trace-ID", "X-Process-Time-Ms"],
    )

    app.dependency_overrides[get_transfer_service] = lambda: service
    app.include_router(router)
    return app

app = create_app()
