"""Dependances de controle d'acces basees sur les roles."""
from collections.abc import Callable
from typing import Annotated

from fastapi import Depends

from app.auth.dependencies import get_current_user
from app.core.errors import AppError
from app.models.user import User, UserRole


def require_roles(*allowed_roles: UserRole) -> Callable:
    def role_dependency(
        user: Annotated[User, Depends(get_current_user)],
    ) -> User:
        if user.role not in allowed_roles:
            raise AppError(403, "forbidden", "Vous n'avez pas les droits necessaires")
        return user

    return role_dependency
