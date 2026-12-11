from fastapi import APIRouter

from app.core.config import get_settings
from app.core.database import check_database

router = APIRouter(tags=["Systeme"])


@router.get("/health", summary="Etat de l'API et de la base de donnees")
def health() -> dict:
    db_ok = check_database()
    return {
        "status": "ok" if db_ok else "degraded",
        "app": get_settings().app_name,
        # Permet aux scripts de test de verifier qu'ils visent l'instance de test.
        "environment": get_settings().environment,
        "database": "up" if db_ok else "down",
    }
