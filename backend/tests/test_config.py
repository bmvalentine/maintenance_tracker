from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.config import DEFAULT_DATA_DIR, Settings


class TestDatabaseLabel:
    """The label is the guardrail against experimenting on the real database."""

    def test_default_is_named_as_such(self) -> None:
        settings = Settings(data_dir=DEFAULT_DATA_DIR)
        label = settings.database_label()

        assert "maintenance.db" in label
        assert "(default)" in label

    def test_override_is_called_out(self, tmp_path: Path) -> None:
        label = Settings(data_dir=tmp_path).database_label()

        assert str(tmp_path) in label
        assert "MT_DATA_DIR override" in label
        assert "(default)" not in label

    def test_explicit_url_is_shown_verbatim(self, tmp_path: Path) -> None:
        url = "sqlite+pysqlite:////tmp/elsewhere.db"
        label = Settings(data_dir=tmp_path, database_url=url).database_label()

        assert url in label
        assert "MT_DATABASE_URL" in label

    def test_default_detection_survives_an_unnormalised_path(self) -> None:
        """`data/../data` is still the real database and must not read as a copy."""
        settings = Settings(data_dir=DEFAULT_DATA_DIR / ".." / "data")

        assert settings.is_default_data_dir is True
        # Shown normalised, so the reader isn't left resolving `..` by eye.
        assert ".." not in settings.database_label()

    def test_a_sibling_directory_is_not_the_default(self) -> None:
        settings = Settings(data_dir=DEFAULT_DATA_DIR.parent / "data-dev")
        assert settings.is_default_data_dir is False


class TestDataDirLayout:
    def test_everything_moves_together(self, tmp_path: Path) -> None:
        """A scratch install must not share the backups or session key."""
        settings = Settings(data_dir=tmp_path)

        assert settings.db_path == tmp_path / "maintenance.db"
        assert settings.backups_dir == tmp_path / "backups"
        assert settings.resolved_database_url().endswith(str(tmp_path / "maintenance.db"))

    def test_system_endpoint_needs_no_login(self, client: TestClient) -> None:
        """The login screen shows the badge, so this answers before sign-in."""
        response = client.get("/api/system")

        assert response.status_code == 200
        assert set(response.json()) == {"database_name", "is_default_database"}

    def test_system_endpoint_never_leaks_the_path(self, client: TestClient) -> None:
        """It is unauthenticated, so it gives the directory name and nothing more."""
        body = client.get("/api/system").json()

        # The tests run against a temp directory, so the name is not "data" —
        # what matters is that no path separator comes back.
        assert "/" not in body["database_name"]
        assert body["is_default_database"] is False

    def test_secret_key_is_generated_per_data_dir(self, tmp_path: Path) -> None:
        # secret_key=None explicitly, since the test environment sets MT_SECRET_KEY
        # and we want the generated-on-first-run path.
        one = Settings(data_dir=tmp_path / "a", secret_key=None).resolved_secret_key()
        two = Settings(data_dir=tmp_path / "b", secret_key=None).resolved_secret_key()

        # Different installs, different signing keys: a session from one is not
        # valid against the other.
        assert one != two
        assert (tmp_path / "a" / ".secret_key").is_file()
