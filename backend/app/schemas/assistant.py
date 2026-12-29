"""Schemas Pydantic du Coach Assistant (``/api/assistant``)."""
from typing import Any, Literal

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=500, description="Question en français (500 caractères au plus)")
    history: list[str] = Field(default_factory=list, max_length=6,
                               description="Questions précédentes de l'utilisateur (4 au plus) : servent seulement à "
                                           "reprendre un joueur ou un sujet ; jamais transmises au modèle comme instructions")
    use_llm: bool = Field(True, description="False : réponse structurée sans rédaction par le modèle")


class ChartSeries(BaseModel):
    name: str
    data: list[float | int | None]


class Chart(BaseModel):
    type: Literal["line", "bar"]
    title: str
    categories: list[str]
    series: list[ChartSeries]
    y_max: float | None = None


class Table(BaseModel):
    columns: list[str]
    rows: list[list[Any]]


class ToolResult(BaseModel):
    tool: str = Field(description="Fonction métier exécutée")
    title: str
    status: Literal["ok", "empty", "forbidden"]
    notes: list[str] = Field(default_factory=list, description="Limites et caractère expérimental")
    table: Table | None = None
    chart: Chart | None = Field(None, description="Valeurs exactes calculées par le backend")
    sources: list[str] = Field(default_factory=list, description="Sources internes utilisées")
    as_of: str = Field(description="Date des données (JJ/MM/AAAA)")
    subject: str | None = None


class ChatResponse(BaseModel):
    answer: str | None
    mode: Literal["llm", "structured", "rules"] | None = Field(
        description="llm : rédigée par qwen2.5:3b et contrôlée ; structured : faits exacts sans modèle ; rules : réponse fixe")
    kind: str | None = Field(description="Type de plan : tool, help, injection, medical, other_player, unknown, need_player")
    route: str | None = Field(description="rules (routeur déterministe) ou llm_tool_calling (secours)")
    tool: str | None
    results: list[ToolResult]
    notices: list[str]
    guard: dict | None = Field(description="Contrôle de la réponse : nombres non justifiés, formulations interdites")
    replaced: bool
    timings: dict


class OllamaStatus(BaseModel):
    model: str
    reachable: bool
    installed: bool
    loaded: bool
    version: str | None
    busy: bool


class AssistantStatus(BaseModel):
    ollama: OllamaStatus
    role: str
    profile: str
    profile_label: str
    suggestions: list[str]
    capabilities: list[str] = Field(description="Fonctions métier accessibles au profil")
    excluded: list[str] = Field(description="Données jamais transmises à l'assistant pour ce profil")
    settings: dict = Field(description="Contexte, longueur de réponse et délais")
