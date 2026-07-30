"""Serving the built SPA from the API's own port (§10).

In development the Vite dev server proxies /api to the backend. In a built
install there is no Vite, so the backend serves the compiled frontend itself and
the whole app lives on one port with no CORS or cookie-origin questions.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

# backend/app/static.py -> backend/app -> backend -> repo root
FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def mount_frontend(app: FastAPI, dist: Path = FRONTEND_DIST, *, api_prefix: str = "/api") -> bool:
    """Serve ``dist`` as an SPA, if it has been built. Returns whether it was."""
    dist = dist.resolve()
    index = dist / "index.html"
    if not index.is_file():
        return False

    bundles = dist / "static"
    if bundles.is_dir():
        app.mount("/static", StaticFiles(directory=bundles), name="static")

    @app.get("/{path:path}", include_in_schema=False)
    def serve_spa(path: str) -> FileResponse:
        # Without this an unknown /api route would fall through to index.html,
        # so a typo'd endpoint would answer 200 with HTML instead of 404 JSON.
        if f"/{path}".startswith(f"{api_prefix}/") or f"/{path}" == api_prefix:
            raise HTTPException(status_code=404, detail="Not found")

        # Real files at the root of the build (favicon, manifest) are served as
        # themselves; everything else is a client route and gets the shell.
        if path:
            candidate = (dist / path).resolve()
            if candidate.is_file() and dist in candidate.parents:
                return FileResponse(candidate)

        return FileResponse(index, headers={"cache-control": "no-cache"})

    return True
