"""Schemas des reponses IA (phase 12) : documentation OpenAPI et validation des sorties."""
from typing import Any, Literal

from pydantic import BaseModel, Field

ModuleName = Literal["performance", "profile", "vigilance", "fatigue"]


class AIModule(BaseModel):
    """Resultat d'un module IA. ``data`` est vide si le module n'a rien calcule (jamais de valeur fictive)."""

    module: ModuleName
    status: str = Field(description="ok, atypical, partial, insufficient_history, no_upcoming_match, position_not_covered, "
                                    "position_unknown, no_wellness_today, no_data, incompatible_scale, model_unavailable, error")
    available: bool = Field(description="Vrai seulement si un resultat exploitable est fourni")
    message: str
    computed_at: str = Field(description="Date et heure du calcul (ISO 8601, UTC)")
    data: dict[str, Any] = Field(default_factory=dict, description="Contenu propre au module (voir docs/ai-integration.md)")
    limits: list[str] = Field(default_factory=list, description="Limites scientifiques a afficher avec le resultat")
    model: dict[str, Any] = Field(default_factory=dict, description="Version et caracteristiques du modele ou des regles")


class AIPlayerRef(BaseModel):
    id: str
    name: str
    position: str | None


class AIRecommendation(BaseModel):
    id: str = Field(description="Theme de la recommandation (une seule par theme)")
    category: Literal["charge", "sommeil", "recuperation", "performance", "profil"]
    priority: Literal["haute", "moyenne", "info"]
    priority_reason: str = Field(description="Justification de la priorite")
    title: str
    description: str
    triggers: list[str] = Field(description="Facteurs declencheurs chiffres")
    sources: list[str] = Field(description="Sources de donnees autorisees utilisees")
    source_labels: list[str]
    computed_at: str


class AIRecommendations(BaseModel):
    computed_at: str
    items: list[AIRecommendation]
    rules: list[dict[str, Any]] = Field(default_factory=list, description="Rappels par regles non couverts (joueur)")
    absorbed_rules: list[str] = Field(default_factory=list, description="Rappels fusionnes dans une recommandation")
    engine: str
    disclaimer: str


class AIInsights(BaseModel):
    """Resultats IA d'un joueur, limites aux modules autorises pour le role demandeur."""

    player: AIPlayerRef
    computed_at: str
    modules: dict[str, AIModule] = Field(description="Modules autorises uniquement (un module interdit est absent)")
    recommendations: AIRecommendations
    access: dict[str, Any] = Field(description="Role et modules accessibles")


class AITeamRow(BaseModel):
    player: AIPlayerRef
    profile: str | None = None
    profile_status: str | None = None
    fatigue_level: str | None = None
    fatigue_status: str | None = None
    vigilance_level: str | None = None
    vigilance_status: str | None = None


class AITeamOverview(BaseModel):
    computed_at: str
    modules: list[str]
    players: list[AITeamRow]


class AIStatus(BaseModel):
    modules: dict[str, Any]
    versions: dict[str, str | None]
    notes: list[str]


class AIAdminOverview(BaseModel):
    computed_at: str
    status: AIStatus
    players_analysed: int
    profiles: dict[str, int] = Field(description="Effectif par profil (joueurs avec historique suffisant)")
    profile_groups: dict[str, dict[str, int]] = Field(default_factory=dict,
                                                      description="Effectif par profil dans chaque groupe de postes du modele (DF, MD, FW)")
    statuses: dict[str, dict[str, int]] = Field(description="Repartition des statuts par module")
    fatigue_levels: dict[str, int]
    vigilance_levels: dict[str, int]
