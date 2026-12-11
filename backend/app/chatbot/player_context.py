"""Contexte autorise du futur Coach Assistant (bloc IA) pour un joueur.

Le chatbot PLAYER ne recevra QUE ce contexte, construit a partir du profil resolu depuis le
jeton d'authentification : profil, statistiques, performances, entrainements, bien-etre,
objectifs et recommandations du joueur connecte. Aucune donnee d'un autre joueur n'y figure
(les seules informations collectives sont le calendrier et les resultats de son equipe).
Aucun appel a un modele de langage n'est effectue a ce stade.
"""
from sqlalchemy.orm import Session

from app.models.sport import Player
from app.models.user import User
from app.services import player_space

ALLOWED_SCOPES = (
    "profile", "statistics", "performance", "trainings", "wellness", "goals", "recommendations",
)


def build_player_context(db: Session, user: User) -> dict:
    player: Player = player_space.current_player(db, user)
    stats = player_space.statistics(db, player)
    training = player_space.trainings(db, player)
    return {
        "scopes": list(ALLOWED_SCOPES),
        "player_id": str(player.id),
        "profile": player_space.profile(db, player, user),
        "statistics": {"totals": stats["totals"], "matches": stats["matches"][:10]},
        "performance": {
            d["key"]: {"score": d["score"], "indicators": {i["key"]: i["value"] for i in d["indicators"]}}
            for d in player_space.performance(db, player)["dimensions"]
        },
        "trainings": training["summary"],
        "wellness": player_space.wellness_overview(db, player, days=14)["averages_7d"],
        "goals": player_space.refresh_goals(db, player),
        "recommendations": player_space.recommendations(db, player),
    }
