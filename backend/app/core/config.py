"""Configuration centralisee, lue depuis les variables d'environnement / backend/.env.

Aucun secret n'a de valeur par defaut : l'application refuse de demarrer
si DATABASE_URL ou JWT_SECRET_KEY sont absents.
"""
import os
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


def env_file_path() -> Path:
    """Fichier de configuration : backend/.env par defaut, backend/.env.test pour l'instance de test.

    FOOTPERF_ENV_FILE ne peut designer qu'un fichier du dossier backend/ (ex. ``.env.test``).
    """
    name = os.environ.get("FOOTPERF_ENV_FILE", ".env")
    path = (BACKEND_DIR / name).resolve()
    if path.parent != BACKEND_DIR.resolve() or not path.name.startswith(".env"):
        raise RuntimeError("FOOTPERF_ENV_FILE doit designer un fichier .env* du dossier backend/")
    return path


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=env_file_path(),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "FootPerf AI"
    environment: str = "development"
    debug: bool = False
    api_prefix: str = "/api"

    database_url: str = Field(..., description="URL SQLAlchemy vers PostgreSQL")

    # Chaine "a,b,c" dans le .env -> liste Python
    cors_origins: str = "http://localhost:5173"

    jwt_secret_key: str = Field(..., min_length=32)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 15
    refresh_token_expire_days: int = 7

    # Fichier local (ignore par Git) recevant les identifiants des comptes de demonstration.
    demo_credentials_file: str = ".env.demo"

    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:3b"

    @field_validator("jwt_secret_key")
    @classmethod
    def reject_placeholder(cls, value: str) -> str:
        if value.upper().startswith("CHANGE_ME"):
            raise ValueError("JWT_SECRET_KEY doit etre remplace par une vraie cle secrete")
        return value

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
