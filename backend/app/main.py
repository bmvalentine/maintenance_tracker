from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, FastAPI
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from app.api.routes import (
    assets,
    auth,
    dashboard,
    records,
    reference,
    reports,
    schedules,
    transfer,
)
from app.config import Settings, get_settings
from app.static import FRONTEND_DIST, mount_frontend

API_PREFIX = "/api"


def create_app(
    settings: Settings | None = None,
    *,
    frontend_dist: Path | None = FRONTEND_DIST,
) -> FastAPI:
    """Build the API. Pass ``frontend_dist=None`` to serve the API alone."""
    settings = settings or get_settings()
    settings.ensure_directories()

    app = FastAPI(
        title="Maintenance Tracker API",
        version="0.1.0",
        description="Phase 1 JSON API. See docs/PHASE-1-SPEC.md.",
    )

    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.resolved_secret_key(),
        session_cookie=settings.session_cookie,
        max_age=settings.session_max_age,
        same_site="lax",
        # Phase 1 runs over plain HTTP on localhost/LAN (§3). Marking the cookie
        # secure here would stop it being sent at all.
        https_only=False,
    )

    # The Vite dev proxy makes the SPA same-origin, so CORS is only load-bearing
    # when the frontend is reached directly on :5173 over the LAN.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    api = APIRouter(prefix=API_PREFIX)
    api.include_router(auth.router)
    api.include_router(reference.router)
    api.include_router(assets.router)
    api.include_router(records.asset_router)
    api.include_router(records.router)
    api.include_router(schedules.asset_router)
    api.include_router(schedules.router)
    api.include_router(dashboard.router)
    api.include_router(reports.router)
    api.include_router(transfer.router)

    @api.get("/health", tags=["meta"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(api)

    # Last, so the SPA catch-all cannot shadow an API route or the docs.
    if frontend_dist is not None:
        mount_frontend(app, frontend_dist, api_prefix=API_PREFIX)

    return app


app = create_app()
