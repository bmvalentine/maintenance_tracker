from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.security import hash_password, verify_password
from app.models import User
from app.services import auth as auth_service
from tests.conftest import TEST_PASSWORD, TEST_USERNAME


class TestPasswordHashing:
    def test_hash_is_not_the_plaintext(self) -> None:
        hashed = hash_password("hunter2hunter2")
        assert hashed != "hunter2hunter2"
        assert hashed.startswith("$argon2")

    def test_verify_accepts_correct_and_rejects_wrong(self) -> None:
        hashed = hash_password("hunter2hunter2")
        assert verify_password("hunter2hunter2", hashed)
        assert not verify_password("hunter3hunter3", hashed)

    def test_same_password_hashes_differently(self) -> None:
        assert hash_password("hunter2hunter2") != hash_password("hunter2hunter2")

    def test_malformed_hash_is_rejected_not_raised(self) -> None:
        assert not verify_password("anything", "not-a-real-hash")


class TestLogin:
    def test_login_returns_user_and_sets_cookie(self, client: TestClient, user: User) -> None:
        response = client.post(
            "/api/auth/login", json={"username": TEST_USERNAME, "password": TEST_PASSWORD}
        )
        assert response.status_code == 200
        body = response.json()
        assert body["username"] == TEST_USERNAME
        assert body["display_name"] == "Barry"
        assert "password_hash" not in body
        assert "mt_session" in response.cookies

    def test_wrong_password_rejected(self, client: TestClient, user: User) -> None:
        response = client.post(
            "/api/auth/login", json={"username": TEST_USERNAME, "password": "wrong-password"}
        )
        assert response.status_code == 401

    def test_unknown_username_rejected(self, client: TestClient, user: User) -> None:
        response = client.post(
            "/api/auth/login", json={"username": "nobody", "password": TEST_PASSWORD}
        )
        assert response.status_code == 401

    def test_failure_message_does_not_reveal_which_field_was_wrong(
        self, client: TestClient, user: User
    ) -> None:
        wrong_user = client.post(
            "/api/auth/login", json={"username": "nobody", "password": TEST_PASSWORD}
        )
        wrong_password = client.post(
            "/api/auth/login", json={"username": TEST_USERNAME, "password": "nope"}
        )
        assert wrong_user.json()["detail"] == wrong_password.json()["detail"]


class TestSession:
    def test_me_requires_authentication(self, client: TestClient) -> None:
        assert client.get("/api/auth/me").status_code == 401

    def test_me_returns_the_logged_in_user(self, auth_client: TestClient) -> None:
        response = auth_client.get("/api/auth/me")
        assert response.status_code == 200
        assert response.json()["username"] == TEST_USERNAME

    def test_logout_ends_the_session(self, auth_client: TestClient) -> None:
        assert auth_client.post("/api/auth/logout").status_code == 204
        assert auth_client.get("/api/auth/me").status_code == 401

    def test_session_for_deleted_user_is_rejected_and_cleared(
        self, auth_client: TestClient, db: Session, user: User
    ) -> None:
        """A JSON restore (§8) can replace the user table under a live session."""
        db.delete(db.get(User, user.id))
        db.commit()
        assert auth_client.get("/api/auth/me").status_code == 401


class TestPasswordChange:
    def test_change_password_then_login_with_the_new_one(
        self, auth_client: TestClient, client: TestClient
    ) -> None:
        response = auth_client.post(
            "/api/auth/password",
            json={"current_password": TEST_PASSWORD, "new_password": "a-brand-new-password"},
        )
        assert response.status_code == 204

        auth_client.post("/api/auth/logout")
        assert (
            client.post(
                "/api/auth/login",
                json={"username": TEST_USERNAME, "password": TEST_PASSWORD},
            ).status_code
            == 401
        )
        assert (
            client.post(
                "/api/auth/login",
                json={"username": TEST_USERNAME, "password": "a-brand-new-password"},
            ).status_code
            == 200
        )

    def test_wrong_current_password_rejected(self, auth_client: TestClient) -> None:
        response = auth_client.post(
            "/api/auth/password",
            json={"current_password": "not-it", "new_password": "a-brand-new-password"},
        )
        assert response.status_code == 401

    def test_short_new_password_rejected(self, auth_client: TestClient) -> None:
        response = auth_client.post(
            "/api/auth/password",
            json={"current_password": TEST_PASSWORD, "new_password": "short"},
        )
        assert response.status_code == 422


class TestUserService:
    def test_usernames_are_unique(self, db: Session, user: User) -> None:
        assert auth_service.get_by_username(db, TEST_USERNAME) is not None
        assert auth_service.get_by_username(db, "someone-else") is None

    def test_authenticate_returns_none_for_unknown_user(self, db: Session) -> None:
        assert auth_service.authenticate(db, username="ghost", password="whatever") is None


def test_health_endpoint_needs_no_auth(client: TestClient) -> None:
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}
