from __future__ import annotations

from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.errors import Unauthorized
from app.db import get_db
from app.models import User
from app.services import auth as auth_service

DbSession = Annotated[Session, Depends(get_db)]


def get_current_user(request: Request, db: DbSession) -> User:
    user_id = request.session.get(auth_service.SESSION_USER_KEY)
    if user_id is None:
        raise Unauthorized()

    user = auth_service.get_by_id(db, user_id)
    if user is None:
        # Cookie outlived the account it points at, e.g. after a JSON restore
        # replaced the user table. Clear it rather than 500 on every request.
        request.session.clear()
        raise Unauthorized()

    return user


CurrentUser = Annotated[User, Depends(get_current_user)]
