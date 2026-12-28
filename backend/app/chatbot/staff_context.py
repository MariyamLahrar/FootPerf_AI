"""Perimetre autorise du Coach Assistant STAFF (affiche sur la page Coach Assistant).

Le chatbot STAFF recevra UNIQUEMENT les domaines de donnees autorises par le profil interne
(matrice ``PROFILE_CAPABILITIES``) et limites aux equipes affectees. Il n'aura jamais acces
aux dossiers medicaux detailles sans la capacite ``view_medical``. Aucun appel a un modele de
langage n'est effectue a ce stade et aucune reponse n'est simulee.
"""
from sqlalchemy.orm import Session

from app.chatbot.assistant import SUGGESTIONS as ASSISTANT_SUGGESTIONS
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

SUGGESTIONS = {key: ASSISTANT_SUGGESTIONS[key][:3] for key in ("coach", "physical_trainer", "performance_analyst", "medical")}


def build_staff_scope(db: Session, ctx: StaffContext) -> dict:
    summary = staff_context_summary(db, ctx)
    return {
        "status": "connected",
        "message": "Coach Assistant local (Ollama, qwen2.5:3b) : réponses limitées à votre profil et à vos équipes affectées.",
        "profile": ctx.member.profile,
        "profile_label": PROFILE_LABELS[ctx.member.profile],
        "teams": [t["name"] for t in summary["teams"]],
        # dossiers medicaux : jamais transmis au chatbot, meme au staff medical (refus par defaut)
        "allowed": [{"key": key, "label": label} for cap, key, label in DOMAINS if ctx.can(cap) and cap != Capability.VIEW_MEDICAL],
        "forbidden": [{"key": key, "label": label} for cap, key, label in DOMAINS if not ctx.can(cap) or cap == Capability.VIEW_MEDICAL],
        "suggestions": SUGGESTIONS[ctx.member.profile.value],
        "rules": [
            "Les réponses respectent exactement les droits du profil connecté et ses équipes affectées (contrôle côté serveur).",
            "L'assistant n'utilise que des fonctions métier prédéfinies en lecture seule : aucun accès SQL libre.",
            "Les dossiers médicaux détaillés et les commentaires libres des questionnaires ne sont jamais transmis au modèle.",
            "Aucun diagnostic médical, aucune prescription, aucune probabilité de blessure ; chaque chiffre est vérifié dans les données.",
        ],
    }
