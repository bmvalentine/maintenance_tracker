from __future__ import annotations

from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class ServiceType(Base):
    """Vocabulary shared by MaintenanceRecord and MaintenanceSchedule (§4.7).

    A table rather than a string so that §4.5 auto-linking is integer equality
    instead of a spelling agreement, and so user-added types are real rows.
    """

    __tablename__ = "service_types"

    id: Mapped[int] = mapped_column(primary_key=True)
    key: Mapped[str] = mapped_column(String(60), unique=True)
    label: Mapped[str] = mapped_column(String(120))
    is_builtin: Mapped[bool] = mapped_column(default=False)
    active: Mapped[bool] = mapped_column(default=True)
    sort_order: Mapped[int] = mapped_column(default=0)

    def __repr__(self) -> str:
        return f"<ServiceType {self.key}>"
