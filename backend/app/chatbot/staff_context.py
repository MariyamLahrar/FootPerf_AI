"""Perimetre autorise du futur Coach Assistant STAFF (bloc IA).

Le chatbot STAFF recevra UNIQUEMENT les domaines de donnees autorises par le profil interne
(matrice ``PROFILE_CAPABILITIES``) et limites aux equipes affectees. Il n'aura jamais acces
aux dossiers medicaux detailles sans la capacite ``view_medical``. Aucun appel a un modele de
langage n'est effectue a ce stade et aucune reponse n'est simulee.
"""
from sqlalchemy.orm import Session

from app.permissions.scopes import PROFILE_LABELS, Capability
from app.permissions.staff_context import StaffContext
from app.services.staff_space import context as staff_context_summary

DOMAINS = [
    (Capability.VIEW_TEAM, "teams", "Équipes affectées, effectif, calendrier"),
    (Capability.VIEW_PERFORMANCE, "performance", "Statistiques, sept dimensions, comparaisons"),
    (Capability.VIEW_LOAD, "load", "Charge d'entraînement, GPS, ACWR"),
    (Capability.VIEW_WELLNESS, "wellness", "Questionnaires de bien-être, fatigue, récupération"),
    (Capability.VIEW_AVAILABILITY, "availability", "Disponibilité partageable (sans détail médical)"),
    (Capability.VIEW_MEDICAL, "medical", "Dossiers médicaux détaillés"),
]

SUGGESTIONS = {
    "coach": ["Résume l'état de mon équipe avant le prochain match", "Quels joueurs sont disponibles ce week-end ?"],
    "physical_trainer": ["Quels joueurs ont un ACWR supérieur à 1,5 ?", "Comment évolue la fatigue déclarée cette semaine ?"],
    "performance_analyst": ["Compare les milieux sur la précision des passes", "Qui a fait la différence lors du dernier match ?"],
    "medical": ["Quels dossiers ont un retour prévisionnel dépassé ?", "Qui est en reprise de l'entraînement ?"],
}


def build_staff_scope(db: Session, ctx: StaffContext) -> dict:
    summary = staff_context_summary(db, ctx)
    return {
        "status": "not_connected",
        "message": "Le Coach Assistant sera connecté au modèle local (Ollama) dans le bloc IA. Aucune réponse n'est simulée.",
        "profile": ctx.member.profile,
        "profile_label": PROFILE_LABELS[ctx.member.profile],
        "teams": [t["name"] for t in summary["teams"]],
        "allowed": [{"key": key, "label": label} for cap, key, label in DOMAINS if ctx.can(cap)],
        "forbidden": [{"key": key, "label": label} for cap, key, label in DOMAINS if not ctx.can(cap)],
        "suggestions": SUGGESTIONS[ctx.member.profile.value],
        "rules": [
            "Les réponses respecteront exactement les droits du profil connecté et ses équipes affectées.",
            "Aucun diagnostic médical ni prédiction ne sera produit sans les modèles validés du bloc IA.",
        ],
    }
