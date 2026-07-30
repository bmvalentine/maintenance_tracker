from __future__ import annotations

from fastapi import APIRouter, Request, status
from sqlalchemy import select

from app.api.deps import CurrentUser, DbSession
from app.core.errors import Unauthorized
from app.models import User
from app.schemas.auth import (
    DisplayNameUpdate,
    LoginRequest,
    PasswordChangeRequest,
    UserRead,
)
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=UserRead)
def login(payload: LoginRequest, request: Request, db: DbSession) -> UserRead:
    user = auth_service.authenticate(db, username=payload.username, password=payload.password)
    if user is None:
        raise Unauthorized("Invalid username or password")

    # Rotate the session on login so a pre-login cookie can't be replayed.
    request.session.clear()
    request.session[auth_service.SESSION_USER_KEY] = user.id
    return UserRead.model_validate(user)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(request: Request) -> None:
    request.session.clear()


@router.get("/me", response_model=UserRead)
def me(current_user: CurrentUser) -> UserRead:
    return UserRead.model_validate(current_user)


@router.get("/users", response_model=list[UserRead])
def list_users(current_user: CurrentUser, db: DbSession) -> list[UserRead]:
    """The accounts sharing this install (§3: two fixed accounts, full sharing)."""
    users = db.scalars(select(User).order_by(User.display_name))
    return [UserRead.model_validate(user) for user in users]


@router.post("/password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: PasswordChangeRequest, current_user: CurrentUser, db: DbSession
) -> None:
    verified = auth_service.authenticate(
        db, username=current_user.username, password=payload.current_password
    )
    if verified is None:
        raise Unauthorized("Current password is incorrect")

    auth_service.set_password(db, current_user, payload.new_password)


@router.patch("/me", response_model=UserRead)
def update_display_name(
    payload: DisplayNameUpdate, current_user: CurrentUser, db: DbSession
) -> UserRead:
    current_user.display_name = payload.display_name
    db.commit()
    db.refresh(current_user)
    return UserRead.model_validate(current_user)
