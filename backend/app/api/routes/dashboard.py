"""Tableaux de bord a acces restreint."""
from collections import Counter, defaultdict
from datetime import UTC, date, datetime, time, timedelta
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from app.api.deps import AdminUser, DbSession
from app.core.config import get_settings
from app.models.sport import (
    POSITION_GROUPS,
    ActivityLog,
    AttendanceStatus,
    Match,
    MatchStatus,
    Player,
    StaffMember,
    StaffProfile,
    Team,
    TrainingSession,
    TrainingStatus,
    staff_team_assignments,
)
from app.models.user import User, UserRole
from app.permissions.dependencies import require_roles
from app.permissions.scopes import PROFILE_LABELS
from app.schemas.dashboard import DashboardSummary
from app.services.sport import active_absences, match_read, match_result, ratio, training_read

router = APIRouter(prefix="/dashboard", tags=["Tableaux de bord"])

REASON_LABELS = {
    "medical": "Médical (confidentiel)",
    "suspension": "Suspension",
    "authorized": "Absence autorisée",
    "international": "Sélection",
    "personal": "Personnel",
}


@router.get("/admin", summary="Tableau de bord ADMIN (donnees PostgreSQL)")
def admin_dashboard(
    _: AdminUser,
    db: DbSession,
    team_id: UUID | None = None,
    season: str | None = None,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    now = datetime.now(UTC)
    start = datetime.combine(date_from, time.min, UTC) if date_from else None
    end = datetime.combine(date_to, time.max, UTC) if date_to else None

    # ------------------------------------------------------------ perimetre
    teams_statement = select(Team).where(Team.status == "active")
    if team_id:
        teams_statement = teams_statement.where(Team.id == team_id)
    if season:
        teams_statement = teams_statement.where(Team.season == season)
    teams = list(db.scalars(teams_statement.order_by(Team.name)))
    team_ids = [team.id for team in teams]
    team_names = {team.id: team.name for team in teams}

    players = list(
        db.scalars(
            select(Player).where(Player.status == "active", Player.team_id.in_(team_ids))
        )
    ) if team_ids else []
    if not team_id and not season:
        # Sans filtre d'equipe, les joueurs non affectes sont aussi comptes.
        players = list(db.scalars(select(Player).where(Player.status == "active")))

    staff_statement = select(func.count(func.distinct(StaffMember.id))).where(StaffMember.status == "active")
    if team_id or season:
        staff_statement = staff_statement.join(
            staff_team_assignments, staff_team_assignments.c.staff_id == StaffMember.id
        ).where(staff_team_assignments.c.team_id.in_(team_ids))
    staff_count = db.scalar(staff_statement) or 0

    matches_statement = select(Match).options(selectinload(Match.team)).where(Match.archived_at.is_(None))
    trainings_statement = (
        select(TrainingSession)
        .options(selectinload(TrainingSession.team), selectinload(TrainingSession.attendance))
        .where(TrainingSession.archived_at.is_(None))
    )
    if team_id or season:
        matches_statement = matches_statement.where(Match.team_id.in_(team_ids))
        trainings_statement = trainings_statement.where(TrainingSession.team_id.in_(team_ids))
    if season:
        matches_statement = matches_statement.where(Match.season == season)
    if start:
        matches_statement = matches_statement.where(Match.kickoff_at >= start)
        trainings_statement = trainings_statement.where(TrainingSession.starts_at >= start)
    if end:
        matches_statement = matches_statement.where(Match.kickoff_at <= end)
        trainings_statement = trainings_statement.where(TrainingSession.starts_at <= end)
    matches = list(db.scalars(matches_statement.order_by(Match.kickoff_at)))
    trainings = list(db.scalars(trainings_statement.order_by(TrainingSession.starts_at)))

    absences = active_absences(db, [player.id for player in players])
    available = len(players) - len(absences)
    active_accounts = db.scalar(select(func.count(User.id)).where(User.is_active.is_(True))) or 0

    # ------------------------------------------------------------ graphiques
    positions = Counter(POSITION_GROUPS[player.primary_position] for player in players)
    by_team = Counter(team_names.get(player.team_id, "Sans équipe") for player in players)
    reasons = Counter(absence.type.value for absence in absences.values())

    played = [match for match in matches if match.status == MatchStatus.PLAYED and match_result(match)]
    results_series = [
        {
            "date": match.kickoff_at.date().isoformat(),
            "opponent": match.opponent,
            "team": match.team.name,
            "goals_for": match.goals_for,
            "goals_against": match.goals_against,
            "result": match_result(match),
        }
        for match in played
    ]

    weekly: dict[date, dict] = defaultdict(lambda: {"load": 0, "sessions": 0})
    completed = [session for session in trainings if session.status == TrainingStatus.COMPLETED]
    for session in completed:
        week = session.starts_at.date() - timedelta(days=session.starts_at.weekday())
        loads = [row.srpe for row in session.attendance if row.srpe is not None]
        present = [row for row in session.attendance if row.status in (AttendanceStatus.PRESENT, AttendanceStatus.LATE)]
        weekly[week]["sessions"] += 1
        weekly[week]["load"] += round(sum(loads) / len(present)) if loads and present else 0
    load_series = [
        {"week": week.isoformat(), "avg_player_load": values["load"], "sessions": values["sessions"]}
        for week, values in sorted(weekly.items())
    ]

    # ------------------------------------------------------------ listes
    upcoming_matches = [m for m in matches if m.status == MatchStatus.SCHEDULED and m.kickoff_at >= now][:5]
    upcoming_trainings = [
        s for s in trainings if s.status == TrainingStatus.PLANNED and s.starts_at >= now
    ][:5]
    activity = db.execute(
        select(ActivityLog, User.email, User.first_name, User.last_name)
        .outerjoin(User, User.id == ActivityLog.actor_id)
        .order_by(ActivityLog.created_at.desc())
        .limit(8)
    ).all()

    # ------------------------------------------------------------ pilotage (lecture seule)
    accounts = Counter(
        role.value if hasattr(role, "value") else str(role)
        for role in db.scalars(select(User.role).where(User.is_active.is_(True)))
    )
    monthly: dict[str, dict] = defaultdict(lambda: {"matches": 0, "trainings": 0})
    for match in matches:
        monthly[match.kickoff_at.strftime("%Y-%m")]["matches"] += 1
    for session in trainings:
        monthly[session.starts_at.strftime("%Y-%m")]["trainings"] += 1
    logins = db.scalars(
        select(User).where(User.last_login_at.is_not(None)).order_by(User.last_login_at.desc()).limit(6)
    ).all()
    staff_labels = {m.user_id: PROFILE_LABELS[StaffProfile(m.profile)] for m in db.scalars(
        select(StaffMember).where(StaffMember.user_id.in_([u.id for u in logins])))} if logins else {}
    # Points d'attention calcules sur les donnees reelles (aucune donnee medicale).
    active_teams = list(db.scalars(select(Team).options(selectinload(Team.staff)).where(Team.status == "active")))
    attention = []
    unassigned = sum(1 for player in db.scalars(select(Player).where(Player.status == "active", Player.team_id.is_(None))))
    if unassigned:
        attention.append({"level": "attention", "title": f"{unassigned} joueur(s) sans équipe", "link": "/admin/joueurs"})
    teams_without_staff = [team.name for team in active_teams if not [m for m in team.staff if m.status == "active"]]
    if teams_without_staff:
        attention.append({"level": "attention", "title": f"{len(teams_without_staff)} équipe(s) sans staff affecté", "detail": ", ".join(teams_without_staff[:3]), "link": "/admin/equipes"})
    staff_without_account = db.scalar(
        select(func.count(StaffMember.id)).where(StaffMember.status == "active", StaffMember.user_id.is_(None))
    ) or 0
    if staff_without_account:
        attention.append({"level": "info", "title": f"{staff_without_account} membre(s) du staff sans compte", "link": "/admin/staff"})
    inactive_accounts = db.scalar(select(func.count(User.id)).where(User.is_active.is_(False))) or 0
    if inactive_accounts:
        attention.append({"level": "info", "title": f"{inactive_accounts} compte(s) désactivé(s)", "link": "/admin/utilisateurs"})
    soon = [m for m in upcoming_matches if m.kickoff_at <= now + timedelta(days=7)]
    if soon:
        attention.append({"level": "info", "title": f"{len(soon)} match(s) dans les 7 prochains jours", "link": "/admin/matchs"})
    if absences:
        attention.append({"level": "attention", "title": f"{len(absences)} joueur(s) indisponible(s) aujourd'hui", "detail": "Motifs médicaux non détaillés", "link": "/admin/disponibilite"})

    seasons = sorted(
        set(db.scalars(select(Team.season).distinct())) | set(db.scalars(select(Match.season).distinct())),
        reverse=True,
    )
    return {
        "kpis": {
            "players": len(players),
            "teams": len(teams),
            "staff": staff_count,
            "matches": len(matches),
            "matches_played": len(played),
            "trainings": len(trainings),
            "trainings_completed": len(completed),
            "trainings_planned": sum(1 for s in trainings if s.status == TrainingStatus.PLANNED),
            "trainings_cancelled": sum(1 for s in trainings if s.status == TrainingStatus.CANCELLED),
            "active_accounts": active_accounts,
            "availability_rate": ratio(available, len(players)),
            "unavailable_players": len(absences),
        },
        # Portee des indicateurs : les comptes et l'activite recente sont toujours globaux (plateforme) ;
        # le staff compte les membres affectes aux equipes filtrees ; la disponibilite est celle du jour.
        "scope": {
            "filtered": bool(team_id or season or date_from or date_to),
            "global_kpis": ["active_accounts", "activity"],
            "availability": "today",
            "data_label": "Données de démonstration (fictives)" if get_settings().environment in ("test", "demo") else "Données de la plateforme",
        },
        "charts": {
            "positions": [
                {"label": label, "value": positions.get(label, 0)}
                for label in ("Gardiens", "Défenseurs", "Milieux", "Attaquants")
            ],
            "teams": [{"label": label, "value": value} for label, value in by_team.most_common()],
            "results": results_series,
            "availability": [{"label": "Disponibles", "value": available}]
            + [{"label": REASON_LABELS[reason], "value": count} for reason, count in reasons.most_common()],
            "training_load": load_series,
            "accounts": [
                {"role": role, "value": accounts.get(role, 0)} for role in ("admin", "staff", "player")
            ],
            "monthly": [
                {"month": month, **values} for month, values in sorted(monthly.items())
            ],
        },
        "recent_logins": [
            {
                "id": account.id,
                "name": " ".join(part for part in (account.first_name, account.last_name) if part) or account.email,
                "email": account.email,
                "role": account.role.value if hasattr(account.role, "value") else str(account.role),
                "staff_profile_label": staff_labels.get(account.id),
                "last_login_at": account.last_login_at,
            }
            for account in logins
        ],
        "attention": attention,
        "upcoming_matches": [match_read(match) for match in upcoming_matches],
        "upcoming_trainings": [training_read(session) for session in upcoming_trainings],
        "recent_activity": [
            {
                "id": log.id,
                "action": log.action,
                "entity_type": log.entity_type,
                "entity_id": log.entity_id,
                "summary": log.summary,
                "created_at": log.created_at,
                "actor": " ".join(part for part in (first, last) if part) or email,
            }
            for log, email, first, last in activity
        ],
        "filters": {
            "seasons": seasons,
            "teams": [
                {"id": team.id, "name": team.name, "season": team.season}
                for team in db.scalars(select(Team).where(Team.status == "active").order_by(Team.name))
            ],
        },
    }


@router.get("/staff", response_model=DashboardSummary, summary="Synthese STAFF")
def staff_dashboard(
    _: Annotated[User, Depends(require_roles(UserRole.STAFF))],
) -> DashboardSummary:
    return DashboardSummary(
        role=UserRole.STAFF,
        kpis={},
        empty_message="Les données des équipes et des joueurs apparaîtront ici une fois les modules alimentés.",
    )


@router.get("/player", response_model=DashboardSummary, summary="Synthese PLAYER")
def player_dashboard(
    _: Annotated[User, Depends(require_roles(UserRole.PLAYER))],
) -> DashboardSummary:
    return DashboardSummary(
        role=UserRole.PLAYER,
        kpis={},
        empty_message="Vos statistiques et recommandations apparaîtront ici une fois vos données disponibles.",
    )
