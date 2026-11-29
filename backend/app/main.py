from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.router import router as v1_router
from app.core.config import Settings, get_settings
from app.providers.factory import AppContainer, build_container


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the Lifeline FastAPI application."""
    cfg = settings or get_settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        container: AppContainer = build_container(cfg)
        await container.db.init_models()
        container.telemetry.start()
        app.state.container = container
        try:
            yield
        finally:
            await container.telemetry.close()
            await container.db.close()

    app = FastAPI(
        title="Lifeline Voice Gateway",
        version="0.1.0",
        description="Real-time AI escape-call gateway with Gradium EU, Gemini, Vonage EU, Tavily, and ClickHouse.",
        lifespan=lifespan,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(v1_router)
    return app


app = create_app()
