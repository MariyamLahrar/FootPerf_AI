"""Schemas et validateurs partages."""
import re
from typing import Annotated, Generic, TypeVar

from pydantic import AfterValidator, BaseModel, BeforeValidator

T = TypeVar("T")

SEASON_PATTERN = re.compile(r"^(\d{4})-(\d{4})$")


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int


def _strip(value: object) -> object:
    if isinstance(value, str):
        value = value.strip()
        return value or None
    return value


def _check_season(value: str) -> str:
    match = SEASON_PATTERN.match(value)
    if not match or int(match.group(2)) != int(match.group(1)) + 1:
        raise ValueError("La saison doit respecter le format AAAA-AAAA (ex. 2026-2027)")
    return value


# Chaine nettoyee : espaces retires, chaine vide convertie en None.
CleanStr = Annotated[str, BeforeValidator(_strip)]
Season = Annotated[str, BeforeValidator(_strip), AfterValidator(_check_season)]

# Image facultative transmise en data URL (logo, photo) : limitee a ~400 Ko.
MAX_IMAGE_LENGTH = 550_000


def _check_image(value: str | None) -> str | None:
    if value is None:
        return None
    if not re.match(r"^data:image/(png|jpeg|jpg|webp|gif|svg\+xml);base64,", value):
        raise ValueError("L'image doit etre un fichier PNG, JPEG, WEBP, GIF ou SVG")
    if len(value) > MAX_IMAGE_LENGTH:
        raise ValueError("L'image ne doit pas depasser 400 Ko")
    return value


ImageData = Annotated[str | None, BeforeValidator(_strip), AfterValidator(_check_image)]
