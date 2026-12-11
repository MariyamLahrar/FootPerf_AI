"""Notifications du staff, generees a la demande depuis PostgreSQL.

Meme table et meme mecanisme anti-doublon (``dedup_key`` unique par utilisateur) que
l'espace PLAYER. Le contenu respecte le profil : aucune information medicale detaillee
n'est jamais placee dans une notification (seulement « Raison médicale »).
"""
from datetime import date, timedelta

from sqlalchemy import select

from app.models.medical import Injury, InjuryStatus
from app.models.player_space import Notification, WellnessEntry
from app.models.sport import Match, MatchStatus, PlayerAbsence, TrainingSession, TrainingStatus
from app.permissions.scopes import Capability
from app.permissions.staff_context import StaffContext
from app.services import notifications as base
from app.services.staff_analytics import alerts
from app.services.staff_space import ABSENCE_LABELS, full_name, now_utc, team_players


def _candidates(db, ctx: StaffContext) -> list[dict]:
    if not ctx.team_ids:
        return []
    moment = now_utc()
    today = date.today()
    teams = list(ctx.team_ids)
    items = []
    for match in db.scalars(select(Match).where(
        Match.team_id.in_(teams), Match.status == MatchStatus.SCHEDULED, Match.archived_at.is_(None),
        Match.kickoff_at >= moment, Match.kickoff_at <= moment + timedelta(days=7),
    )):
        items.append({"kind": "match", "dedup_key": f"match:{match.id}", "title": f"Match à venir : {match.team.name} – {match.opponent}",
                      "body": f"{match.kickoff_at:%d/%m/%Y à %H:%M}{' · ' + match.venue if match.venue else ''}",
                      "link": f"/staff/matchs/{match.id}"})
    for session in db.scalars(select(TrainingSession).where(
        TrainingSession.team_id.in_(teams), TrainingSession.status == TrainingStatus.PLANNED, TrainingSession.archived_at.is_(None),
        TrainingSession.starts_at >= moment, TrainingSession.starts_at <= moment + timedelta(hours=48),
    )):
        items.append({"kind": "training", "dedup_key": f"training:{session.id}", "title": f"Séance à venir : {session.team.name}",
                      "body": f"{session.starts_at:%d/%m à %H:%M} · {session.duration_min} min"
                              f"{' · ' + session.objective if session.objective else ''}",
                      "link": f"/staff/entrainements/{session.id}"})
    roster = team_players(db, teams)
    ids = [p.id for p in roster]
    names = {p.id: full_name(p) for p in roster}
    if ids:
        for absence in db.scalars(select(PlayerAbsence).where(
            PlayerAbsence.player_id.in_(ids), PlayerAbsence.start_date >= today - timedelta(days=3), PlayerAbsence.start_date <= today,
        )):
            items.append({"kind": "availability", "dedup_key": f"absence:{absence.id}:{absence.start_date}",
                          "title": f"Indisponibilité : {names[absence.player_id]}",
                          "body": f"{ABSENCE_LABELS[absence.type]}"
                                  f"{' · retour prévu le ' + (absence.end_date + timedelta(days=1)).strftime('%d/%m') if absence.end_date else ''}",
                          "link": "/staff/disponibilite"})
        for absence in db.scalars(select(PlayerAbsence).where(
            PlayerAbsence.player_id.in_(ids), PlayerAbsence.end_date >= today - timedelta(days=3), PlayerAbsence.end_date < today,
        )):
            items.append({"kind": "availability", "dedup_key": f"return:{absence.id}:{absence.end_date}",
                          "title": f"De nouveau disponible : {names[absence.player_id]}",
                          "body": f"Fin d'indisponibilité le {absence.end_date:%d/%m}", "link": "/staff/disponibilite"})
    if ctx.can(Capability.VIEW_WELLNESS) and ids:
        count = len(list(db.scalars(select(WellnessEntry.id).where(WellnessEntry.player_id.in_(ids), WellnessEntry.entry_date == today))))
        if count:
            items.append({"kind": "wellness", "dedup_key": f"wellness:{today}",
                          "title": "Nouveaux questionnaires de bien-être",
                          "body": f"{count} réponse(s) reçue(s) aujourd'hui sur {len(ids)} joueurs.", "link": "/staff/bien-etre"})
    if ctx.can(Capability.VIEW_MEDICAL) and ids:
        for injury in db.scalars(select(Injury).where(Injury.player_id.in_(ids), Injury.status != InjuryStatus.FIT)):
            if injury.expected_return_date and injury.expected_return_date <= today + timedelta(days=2):
                items.append({"kind": "followup", "dedup_key": f"followup:{injury.id}:{injury.expected_return_date}",
                              "title": f"Rappel de suivi : {names.get(injury.player_id, 'joueur')}",
                              "body": f"Retour prévisionnel le {injury.expected_return_date:%d/%m} : actualisez le dossier.",
                              "link": f"/staff/suivi-medical?dossier={injury.id}"})
    if ctx.can(Capability.VIEW_WELLNESS) or ctx.can(Capability.VIEW_LOAD):
        for alert in alerts(db, ctx)["items"]:
            if alert["level"] == "critical" and alert["category"] in ("wellness", "load"):
                items.append({"kind": "alert", "dedup_key": f"alert:{alert['category']}:{alert['player_id']}:{alert['rule']}:{today}"[:120],
                              "title": f"{alert['title']} : {alert['player_name']}", "body": f"{alert['detail']} — règle : {alert['rule']}",
                              "link": "/staff/alertes"})
    return items


def sync(db, ctx: StaffContext) -> int:
    candidates = _candidates(db, ctx)
    if not candidates:
        return 0
    keys = [c["dedup_key"] for c in candidates]
    existing = set(db.scalars(select(Notification.dedup_key).where(Notification.user_id == ctx.user.id, Notification.dedup_key.in_(keys))))
    created = 0
    for candidate in candidates:
        if candidate["dedup_key"] in existing:
            continue
        db.add(Notification(user_id=ctx.user.id, created_at=now_utc(), **candidate))
        existing.add(candidate["dedup_key"])
        created += 1
    if created:
        db.commit()
    return created


def listing(db, ctx: StaffContext, unread_only: bool = False, limit: int = 50) -> dict:
    sync(db, ctx)
    return base.listing(db, ctx.user, unread_only, limit)


mark_read = base.mark_read
mark_all_read = base.mark_all_read
__all__ = ["listing", "mark_all_read", "mark_read", "sync"]
