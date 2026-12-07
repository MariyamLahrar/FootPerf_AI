"""Reponses des tableaux de bord selon le role."""
from pydantic import BaseModel

from app.models.user import UserRole
from app.schemas.auth import UserRead


class DashboardSummary(BaseModel):
    role: UserRole
    kpis: dict[str, int]
    recent_users: list[UserRead] = []
    empty_message: str | None = None
