"""Notifications personnelles du joueur.

Generees a la demande a partir des donnees PostgreSQL ; la cle ``dedup_key`` (unique par
utilisateur) garantit qu'un meme evenement ne cree qu'une seule notification.
"""
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models.player_space import GoalStatus, Notification, PlayerGoal, WellnessEntry
from app.models.sport import Match, MatchPlayerStat, MatchStatus, Player, TrainingSession, TrainingStatus
from app.models.user import User
from app.services.player_space import now_utc, refresh_goals


def _candidates(db: Session, player: Player) -> list[dict]:
    moment = now_utc()
    today = date.today()
    items = []
    if player.team_id:
        for match in db.scalars(select(Match).where(
            Match.team_id == player.team_id, Match.status == MatchStatus.SCHEDULED, Match.archived_at.is_(None),
            Match.kickoff_at >= moment, Match.kickoff_at <= moment + timedelta(days=7),
        )):
            items.append({"kind": "match", "dedup_key": f"match:{match.id}",
                          "title": f"Prochain match : {match.opponent}",
                          "body": f"{'Domicile' if match.is_home else 'Extérieur'} · {match.kickoff_at:%d/%m/%Y à %H:%M}"
                                  f"{' · ' + match.venue if match.venue else ''}",
                          "link": f"/player/matchs/{match.id}"})
        for session in db.scalars(select(TrainingSession).where(
            TrainingSession.team_id == player.team_id, TrainingSession.status == TrainingStatus.PLANNED,
            TrainingSession.archived_at.is_(None),
            TrainingSession.starts_at >= moment, TrainingSession.starts_at <= moment + timedelta(hours=48),
        )):
            items.append({"kind": "training", "dedup_key": f"training:{session.id}",
                          "title": "Entraînement à venir",
                          "body": f"{session.starts_at:%d/%m à %H:%M} · {session.duration_min} min"
                                  f"{' · ' + session.objective if session.objective else ''}",
                          "link": "/player/entrainements"})
    answered = db.scalar(select(WellnessEntry.id).where(WellnessEntry.player_id == player.id, WellnessEntry.entry_date == today))
    if answered is None:
        items.append({"kind": "wellness", "dedup_key": f"wellness:{today.isoformat()}",
                      "title": "Questionnaire de bien-être à compléter",
                      "body": "Prenez une minute pour renseigner votre état du jour.", "link": "/player/bien-etre"})
    refresh_goals(db, player)
    for goal in db.scalars(select(PlayerGoal).where(PlayerGoal.player_id == player.id, PlayerGoal.status == GoalStatus.ACHIEVED)):
        items.append({"kind": "goal", "dedup_key": f"goal:{goal.id}", "title": "Objectif atteint",
                      "body": goal.title, "link": "/player/objectifs"})
    recent_stats = db.scalars(
        select(MatchPlayerStat).join(Match).where(
            MatchPlayerStat.player_id == player.id, Match.status == MatchStatus.PLAYED, Match.archived_at.is_(None),
            Match.kickoff_at >= moment - timedelta(days=21),
        )
    )
    for stat in recent_stats:
        match = stat.match
        items.append({"kind": "stats", "dedup_key": f"stats:{match.id}",
                      "title": "Nouvelles statistiques disponibles",
                      "body": f"Vos statistiques du match contre {match.opponent} ({match.kickoff_at:%d/%m}) ont été publiées.",
                      "link": f"/player/matchs/{match.id}"})
    return items


def sync(db: Session, user: User, player: Player) -> int:
    """Cree les notifications manquantes ; renvoie le nombre de nouvelles notifications."""
    candidates = _candidates(db, player)
    if not candidates:
        return 0
    existing = set(db.scalars(select(Notification.dedup_key).where(
        Notification.user_id == user.id, Notification.dedup_key.in_([c["dedup_key"] for c in candidates])
    )))
    created = 0
    for candidate in candidates:
        if candidate["dedup_key"] in existing:
            continue
        db.add(Notification(user_id=user.id, created_at=now_utc(), **candidate))
        existing.add(candidate["dedup_key"])
        created += 1
    if created:
        db.commit()
    return created


def read(notification: Notification) -> dict:
    return {
        "id": notification.id,
        "kind": notification.kind,
        "title": notification.title,
        "body": notification.body,
        "link": notification.link,
        "created_at": notification.created_at,
        "read_at": notification.read_at,
    }


def listing(db: Session, user: User, unread_only: bool = False, limit: int = 50) -> dict:
    statement = select(Notification).where(Notification.user_id == user.id)
    if unread_only:
        statement = statement.where(Notification.read_at.is_(None))
    items = db.scalars(statement.order_by(Notification.created_at.desc()).limit(limit))
    unread = db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user.id, Notification.read_at.is_(None)))
    total = db.scalar(select(func.count(Notification.id)).where(Notification.user_id == user.id))
    return {"items": [read(n) for n in items], "unread": unread or 0, "total": total or 0}


def mark_read(db: Session, user: User, notification_id: UUID) -> dict:
    notification = db.scalar(select(Notification).where(Notification.id == notification_id, Notification.user_id == user.id))
    if notification is None:
        raise AppError(404, "not_found", "Notification introuvable")
    if notification.read_at is None:
        notification.read_at = now_utc()
        db.commit()
    return read(notification)


def mark_all_read(db: Session, user: User) -> int:
    result = db.execute(
        update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None)).values(read_at=now_utc())
    )
    db.commit()
    return result.rowcount or 0
