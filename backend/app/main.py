"""Point d'entree FastAPI de FootPerf AI.

Lancement (depuis backend/) :
    ..\\.venv\\Scripts\\python.exe -m uvicorn app.main:app --reload
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.router import api_router
from app.core.config import get_settings
from app.core.db_safety import assert_test_database
from app.core.errors import register_exception_handlers
from app.core.logging import setup_logging

settings = get_settings()
setup_logging(settings.debug)

# Une instance de test (ENVIRONMENT=test) ne demarre jamais sur la base principale.
if settings.environment.lower() == "test":
    assert_test_database(settings.database_url, "Instance backend de test")

app = FastAPI(
    title=f"{settings.app_name} API",
    version="0.1.0",
    description="API de la plateforme d'analyse des performances FootPerf AI.",
    # Swagger desactive en production
    docs_url=None if settings.is_production else "/docs",
    redoc_url=None,
    openapi_url=None if settings.is_production else "/openapi.json",
)

# CORS restrictif : uniquement les origines listees dans CORS_ORIGINS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,  # necessaire pour le cookie httpOnly du refresh token
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

register_exception_handlers(app)
app.include_router(api_router, prefix=settings.api_prefix)
