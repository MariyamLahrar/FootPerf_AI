"""Tableau de bord PLAYER : synthese des donnees personnelles (PostgreSQL uniquement)."""
from datetime import date, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models.player_space import PlayerGoal, PlayerRpeReport, WellnessEntry
from app.models.sport import Match, MatchStatus, Player
from app.models.user import User
from app.services import notifications, player_space, wellness
from app.services.player_space import day_start, now_utc
from app.services.sport import match_read


def _activities(db: Session, player: Player, lines: list[dict]) -> list[dict]:
    events = []
    for entry in db.scalars(select(WellnessEntry).where(WellnessEntry.player_id == player.id, WellnessEntry.entry_date <= date.today())
                              .order_by(WellnessEntry.entry_date.desc()).limit(4)):
        events.append({"kind": "wellness", "date": entry.updated_at,
                       "title": f"Questionnaire de bien-être · {wellness.wellness_score(entry)}/25",
                       "detail": f"Réponse du {entry.entry_date:%d/%m}", "link": "/player/bien-etre"})
    for report in db.scalars(
        select(PlayerRpeReport).options(selectinload(PlayerRpeReport.session))
        .where(PlayerRpeReport.player_id == player.id).order_by(PlayerRpeReport.updated_at.desc()).limit(3)
    ):
        events.append({"kind": "rpe", "date": report.updated_at, "title": f"RPE déclaré · {report.rpe}/10",
                       "detail": f"Séance du {report.session.starts_at:%d/%m}", "link": "/player/entrainements"})
    for line in lines[:3]:
        events.append({"kind": "match", "date": line["kickoff_at"], "title": f"Match contre {line['opponent']}",
                       "detail": f"{line['minutes']} min · {line['goals']} but(s) · {line['assists']} passe(s) déc.",
                       "link": f"/player/matchs/{line['match_id']}"})
    for goal in db.scalars(select(PlayerGoal).where(PlayerGoal.player_id == player.id).order_by(PlayerGoal.updated_at.desc()).limit(3)):
        achieved = goal.achieved_at is not None
        events.append({"kind": "goal", "date": goal.achieved_at or goal.created_at,
                       "title": "Objectif atteint" if achieved else "Objectif créé", "detail": goal.title, "link": "/player/objectifs"})
    return sorted(events, key=lambda e: e["date"], reverse=True)[:6]


def dashboard(db: Session, player: Player, user: User) -> dict:
    today = date.today()
    moment = now_utc()
    season = player.team.season if player.team else None
    stats = player_space.statistics(db, player, season=season)
    training = player_space.trainings(db, player, date_from=today - timedelta(days=120), date_to=today + timedelta(days=30))
    perf = player_space.performance(db, player)
    entries = list(db.scalars(
        select(WellnessEntry).where(WellnessEntry.player_id == player.id, WellnessEntry.entry_date > today - timedelta(days=30),
                                   WellnessEntry.entry_date <= today)
        .order_by(WellnessEntry.entry_date)
    ))
    latest = entries[-1] if entries else None
    totals = stats["totals"] or {}

    next_match = last_results = None
    if player.team_id:
        upcoming = db.scalar(
            select(Match).options(selectinload(Match.team)).where(
                Match.team_id == player.team_id, Match.status == MatchStatus.SCHEDULED, Match.archived_at.is_(None), Match.kickoff_at >= moment
            ).order_by(Match.kickoff_at).limit(1)
        )
        next_match = match_read(upcoming).model_dump(exclude={"notes"}) if upcoming else None
        last_results = [
            match_read(m).model_dump(exclude={"notes"}) for m in db.scalars(
                select(Match).options(selectinload(Match.team)).where(
                    Match.team_id == player.team_id, Match.status == MatchStatus.PLAYED, Match.archived_at.is_(None)
                ).order_by(Match.kickoff_at.desc()).limit(5)
            )
        ]
    next_training = next((i for i in training["items"] if i["starts_at"] > moment and i["status"] == "planned"), None)

    notifications.sync(db, user, player)
    lines = stats["matches"]
    return {
        "profile": player_space.profile(db, player, user),
        "season": season,
        "kpis": {
            "matches": totals.get("matches", 0),
            "starts": totals.get("starts", 0),
            "minutes": totals.get("minutes", 0),
            "goals": totals.get("goals", 0),
            "assists": totals.get("assists", 0),
            "xg": totals.get("xg"),
            "pass_accuracy": totals.get("pass_accuracy"),
            "duel_success": totals.get("duel_success"),
            "defensive_actions_per90": totals.get("defensive_actions_per90"),
            "shot_accuracy": totals.get("shot_accuracy"),
            "trainings_completed": training["summary"]["completed"],
            "training_attendance_rate": training["summary"]["attendance_rate"],
            "acute_load": training["summary"]["acute_load"],
            "acwr": training["summary"]["acwr"],
            "acwr_zone": training["summary"]["acwr_zone"],
            "fatigue": latest.fatigue if latest else None,
            "fatigue_date": latest.entry_date if latest else None,
            "wellness_score": wellness.wellness_score(latest) if latest else None,
            "ipg": perf["ipg"]["value"],
        },
        "position_group": stats["position_group"],
        "focus": stats["focus"],
        "charts": {
            "matches": list(reversed(lines)),
            "weekly_load": training["weekly_load"],
            "wellness": [
                {"date": e.entry_date, "fatigue": e.fatigue, "score": wellness.wellness_score(e), "sleep_hours": e.sleep_hours}
                for e in entries
            ],
            "dimensions": [
                {"key": d["key"], "label": d["label"], "score": d["score"], "previous_score": d["previous_score"], "status": d["status"]}
                for d in perf["dimensions"]
            ],
        },
        "next_match": next_match,
        "next_training": next_training,
        "last_results": last_results or [],
        "activities": _activities(db, player, lines),
        "wellness_today": any(e.entry_date == today for e in entries),
        "notifications": notifications.listing(db, user, limit=5),
        "recommendations": player_space.recommendations(db, player)[:3],
        "ipg": perf["ipg"],
        "generated_at": day_start(today),
    }
