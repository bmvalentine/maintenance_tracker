from __future__ import annotations

from fastapi import HTTPException, status


class NotFound(HTTPException):
    def __init__(self, what: str, identifier: object) -> None:
        super().__init__(status.HTTP_404_NOT_FOUND, f"{what} {identifier} not found")


class Conflict(HTTPException):
    def __init__(self, detail: str) -> None:
        super().__init__(status.HTTP_409_CONFLICT, detail)


class BadRequest(HTTPException):
    def __init__(self, detail: str) -> None:
        super().__init__(status.HTTP_400_BAD_REQUEST, detail)


class UnprocessableEntity(HTTPException):
    """Body-shape violation detected below the Pydantic layer.

    Used where a rule can only be checked after merging a partial update with the
    stored row, so that PATCH and POST report the same rule the same way.
    """

    def __init__(self, detail: str) -> None:
        # Literal 422 rather than a starlette constant: the constant was renamed
        # from _ENTITY to _CONTENT, and the number is stable across both.
        super().__init__(422, detail)


class Unauthorized(HTTPException):
    def __init__(self, detail: str = "Not authenticated") -> None:
        super().__init__(status.HTTP_401_UNAUTHORIZED, detail)
