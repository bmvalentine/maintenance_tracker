"""Single-port serving of the built SPA.

The suite builds a stand-in dist directory rather than depending on a real Vite
build, so it runs without node and without the frontend having been compiled.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.main import create_app
from app.static import mount_frontend

INDEX_HTML = "<!doctype html><title>Maintenance Tracker</title><div id=root></div>"


@pytest.fixture
def dist(tmp_path: Path) -> Path:
    build = tmp_path / "dist"
    (build / "static").mkdir(parents=True)
    (build / "index.html").write_text(INDEX_HTML, encoding="utf-8")
    (build / "static" / "index-abc123.js").write_text("console.log(1)", encoding="utf-8")
    (build / "favicon.svg").write_text("<svg/>", encoding="utf-8")
    return build


@pytest.fixture
def served(dist: Path) -> Iterator[TestClient]:
    with TestClient(create_app(frontend_dist=dist)) as client:
        yield client


class TestWithoutABuild:
    def test_nothing_is_mounted(self, tmp_path: Path) -> None:
        assert mount_frontend(FastAPI(), tmp_path / "missing") is False

    def test_api_still_works(self, client: TestClient) -> None:
        """The default app is used in development, where dist may not exist."""
        assert client.get("/api/health").json() == {"status": "ok"}


class TestSpaFallback:
    def test_root_serves_the_shell(self, served: TestClient) -> None:
        response = served.get("/")
        assert response.status_code == 200
        assert "Maintenance Tracker" in response.text

    @pytest.mark.parametrize(
        "path",
        ["/reports", "/settings", "/assets/new", "/assets/1", "/assets/1/schedules/2/edit"],
    )
    def test_client_routes_serve_the_shell(self, served: TestClient, path: str) -> None:
        """A deep link or a refresh has to reach the SPA, not a 404."""
        response = served.get(path)
        assert response.status_code == 200
        assert "<div id=root>" in response.text

    def test_bundles_are_served_from_static(self, served: TestClient) -> None:
        response = served.get("/static/index-abc123.js")
        assert response.status_code == 200
        assert response.text == "console.log(1)"

    def test_asset_route_is_not_shadowed_by_the_bundle_directory(self, served: TestClient) -> None:
        """Vite's output goes to /static precisely so /assets/1 stays a car page."""
        assert "<div id=root>" in served.get("/assets/1").text

    def test_root_files_are_served_as_themselves(self, served: TestClient) -> None:
        response = served.get("/favicon.svg")
        assert response.status_code == 200
        assert response.text == "<svg/>"

    def test_shell_is_not_cached(self, served: TestClient) -> None:
        """A stale shell would keep pointing at bundles that no longer exist."""
        assert served.get("/").headers["cache-control"] == "no-cache"


class TestApiIsNotShadowed:
    def test_health_still_answers(self, served: TestClient) -> None:
        assert served.get("/api/health").json() == {"status": "ok"}

    def test_unknown_api_route_is_a_json_404(self, served: TestClient) -> None:
        """Falling through to index.html would answer 200 HTML for a typo."""
        response = served.get("/api/nope")
        assert response.status_code == 404
        assert response.headers["content-type"].startswith("application/json")

    def test_bare_api_path_is_a_404(self, served: TestClient) -> None:
        assert served.get("/api").status_code == 404

    def test_protected_routes_still_require_auth(self, served: TestClient) -> None:
        assert served.get("/api/dashboard").status_code == 401

    def test_docs_are_reachable(self, served: TestClient) -> None:
        assert served.get("/openapi.json").status_code == 200


class TestPathTraversal:
    def test_cannot_escape_the_build_directory(self, served: TestClient, dist: Path) -> None:
        secret = dist.parent / "secret.txt"
        secret.write_text("not for the browser", encoding="utf-8")

        # Whatever the client sends, it must never read outside dist.
        for attempt in ("/../secret.txt", "/%2e%2e/secret.txt", "/static/../../secret.txt"):
            response = served.get(attempt)
            assert "not for the browser" not in response.text, attempt
