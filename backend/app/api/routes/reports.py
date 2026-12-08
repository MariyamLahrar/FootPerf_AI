"""Exports CSV et rapport PDF d'equipe (ADMIN)."""
import csv
import io
import unicodedata
from datetime import UTC, datetime
from uuid import UUID

from fastapi import APIRouter
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.api.deps import AdminUser, DbSession, get_or_404
from app.models.sport import Match, MatchPlayerStat, Player, Team
from app.services.activity import record_activity
from app.services.pdf import PdfDocument
from app.services.sport import (
    age_on,
    aggregate_player_stats,
    derived_indicators,
    match_result,
    player_reads,
    team_reads,
)

router = APIRouter(prefix="/reports", tags=["Rapports"])

POSITIONS = {
    "GK": "Gardien", "CB": "Defenseur central", "LB": "Lateral gauche", "RB": "Lateral droit",
    "DM": "Milieu defensif", "CM": "Milieu central", "AM": "Milieu offensif", "LW": "Ailier gauche",
    "RW": "Ailier droit", "ST": "Attaquant",
}
REASONS = {
    "medical": "Medical (confidentiel)", "suspension": "Suspension", "authorized": "Absence autorisee",
    "international": "Selection", "personal": "Personnel",
}
RESULTS = {"W": "Victoire", "D": "Nul", "L": "Defaite"}


def _csv_response(filename: str, headers: list[str], rows: list[list[object]]) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if value is None else value for value in row])
    stamp = datetime.now(UTC).strftime("%Y%m%d")
    return Response(
        content="﻿" + buffer.getvalue(),  # BOM : ouverture correcte dans Excel
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}-{stamp}.csv"'},
    )


@router.get("/players.csv", summary="Export CSV des joueurs")
def export_players(admin: AdminUser, db: DbSession, team_id: UUID | None = None) -> Response:
    statement = select(Player).options(selectinload(Player.team)).where(Player.status == "active")
    if team_id:
        statement = statement.where(Player.team_id == team_id)
    players = player_reads(db, list(db.scalars(statement.order_by(Player.last_name))))
    rows = [
        [
            p.last_name, p.first_name, p.birth_date, p.age, p.nationality, p.jersey_number,
            p.primary_position, p.secondary_position, p.strong_foot, p.height_cm, p.weight_kg,
            p.team_name, p.joined_at, p.sport_status,
            "Disponible" if p.availability.status == "available" else f"Indisponible - {REASONS[p.availability.reason]}",
            "oui" if p.is_demo else "non",
        ]
        for p in players
    ]
    record_activity(db, admin, "exported", "report", None, f"Export CSV joueurs ({len(rows)} lignes)")
    db.commit()
    return _csv_response(
        "footperf-joueurs",
        ["nom", "prenom", "date_naissance", "age", "nationalite", "numero", "poste", "poste_secondaire",
         "pied_fort", "taille_cm", "poids_kg", "equipe", "date_integration", "statut_sportif",
         "disponibilite", "donnee_demo"],
        rows,
    )


@router.get("/teams.csv", summary="Export CSV des equipes")
def export_teams(admin: AdminUser, db: DbSession) -> Response:
    teams = team_reads(db, list(db.scalars(select(Team).options(selectinload(Team.staff)).order_by(Team.name))))
    rows = [
        [t.name, t.category, t.season, t.competition, t.status, t.players_count, t.staff_count, "oui" if t.is_demo else "non"]
        for t in teams
    ]
    record_activity(db, admin, "exported", "report", None, f"Export CSV equipes ({len(rows)} lignes)")
    db.commit()
    return _csv_response(
        "footperf-equipes",
        ["equipe", "categorie", "saison", "competition", "statut", "effectif", "staff", "donnee_demo"],
        rows,
    )


@router.get("/match-stats.csv", summary="Export CSV des statistiques de matchs")
def export_match_stats(admin: AdminUser, db: DbSession, team_id: UUID | None = None, season: str | None = None) -> Response:
    statement = (
        select(MatchPlayerStat)
        .join(Match)
        .options(selectinload(MatchPlayerStat.match).selectinload(Match.team), selectinload(MatchPlayerStat.player))
        .where(Match.archived_at.is_(None))
    )
    if team_id:
        statement = statement.where(Match.team_id == team_id)
    if season:
        statement = statement.where(Match.season == season)
    stats = sorted(db.scalars(statement), key=lambda s: (s.match.kickoff_at, s.player.last_name))
    rows = []
    for s in stats:
        derived = derived_indicators({field: getattr(s, field) for field in (
            "minutes", "goals", "assists", "shots", "shots_on_target", "passes_attempted", "passes_completed",
            "dribbles_attempted", "dribbles_completed", "duels", "duels_won", "tackles", "interceptions", "xg", "xa")})
        rows.append([
            s.match.kickoff_at.date(), s.match.team.name, s.match.opponent, "domicile" if s.match.is_home else "exterieur",
            s.match.season, f"{s.match.goals_for}-{s.match.goals_against}" if s.match.goals_for is not None else "",
            f"{s.player.first_name} {s.player.last_name}", "oui" if s.is_starter else "non", s.minutes, s.goals,
            s.assists, s.shots, s.shots_on_target, s.passes_attempted, s.passes_completed, derived["pass_accuracy"],
            s.dribbles_attempted, s.dribbles_completed, s.duels, s.duels_won, s.tackles, s.interceptions, s.fouls,
            s.yellow_cards, s.red_cards, s.xg, s.xa,
        ])
    record_activity(db, admin, "exported", "report", None, f"Export CSV statistiques de matchs ({len(rows)} lignes)")
    db.commit()
    return _csv_response(
        "footperf-stats-matchs",
        ["date", "equipe", "adversaire", "lieu", "saison", "score", "joueur", "titulaire", "minutes", "buts",
         "passes_decisives", "tirs", "tirs_cadres", "passes_tentees", "passes_reussies", "precision_passes_pct",
         "dribbles_tentes", "dribbles_reussis", "duels", "duels_gagnes", "tacles", "interceptions", "fautes",
         "cartons_jaunes", "cartons_rouges", "xg", "xa"],
        rows,
    )


@router.get("/teams/{team_id}.pdf", summary="Rapport PDF d'une equipe")
def team_report(team_id: UUID, admin: AdminUser, db: DbSession) -> Response:
    team = get_or_404(db, Team, team_id, "Equipe")
    players = player_reads(
        db,
        list(db.scalars(
            select(Player).where(Player.team_id == team.id, Player.status == "active")
            .order_by(Player.jersey_number.nulls_last(), Player.last_name)
        )),
    )
    matches = list(db.scalars(
        select(Match).where(Match.team_id == team.id, Match.archived_at.is_(None)).order_by(Match.kickoff_at)
    ))
    played = [m for m in matches if match_result(m)]
    results = [match_result(m) for m in played]
    totals = aggregate_player_stats(
        db.scalars(select(MatchPlayerStat).join(Match).where(Match.team_id == team.id, Match.archived_at.is_(None)))
    )
    available = sum(1 for p in players if p.availability.status == "available")

    pdf = PdfDocument(title=f"Rapport - {team.name}")
    pdf.header(f"Rapport d'equipe - {team.name}", f"{team.category} - saison {team.season} - {team.competition or 'competition non renseignee'}")
    if team.is_demo:
        pdf.paragraph("Donnees synthetiques de demonstration : ce rapport ne decrit pas une equipe reelle.", 8.5)
    pdf.heading("Synthese")
    pdf.key_values([
        ("Effectif", str(len(players))),
        ("Disponibles", f"{available}/{len(players)}"),
        ("Staff affecte", str(len([s for s in team.staff if s.status != 'archived']))),
        ("Matchs joues", str(len(played))),
        ("Bilan V-N-D", f"{results.count('W')}-{results.count('D')}-{results.count('L')}"),
        ("Buts pour / contre", f"{sum(m.goals_for or 0 for m in played)} / {sum(m.goals_against or 0 for m in played)}"),
    ])
    if team.description:
        pdf.paragraph(team.description)

    pdf.heading("Effectif")
    pdf.table(
        ["N°", "Joueur", "Poste", "Age", "MJ", "Min", "Buts", "PD", "Disponibilite"],
        [
            [
                str(p.jersey_number or "-"), f"{p.first_name} {p.last_name}", POSITIONS[p.primary_position],
                str(age_on(p.birth_date) or "-"), str((totals.get(p.id) or {}).get("matches", 0)),
                str((totals.get(p.id) or {}).get("minutes", 0)), str((totals.get(p.id) or {}).get("goals", 0)),
                str((totals.get(p.id) or {}).get("assists", 0)),
                "Disponible" if p.availability.status == "available" else REASONS[p.availability.reason],
            ]
            for p in players
        ],
        [22, 120, 90, 30, 28, 36, 32, 28, 110],
    )

    pdf.heading("Staff")
    profiles = {"coach": "Entraineur", "physical_trainer": "Preparateur physique",
                "performance_analyst": "Analyste de performance", "medical": "Staff medical"}
    pdf.table(
        ["Nom", "Profil", "Contact"],
        [[f"{s.first_name} {s.last_name}", profiles[s.profile.value], s.email or "-"] for s in team.staff if s.status != "archived"],
        [160, 140, 180],
    )

    pdf.heading("Matchs")
    pdf.table(
        ["Date", "Adversaire", "Lieu", "Competition", "Score", "Resultat"],
        [
            [
                m.kickoff_at.strftime("%d/%m/%Y"), m.opponent, "Domicile" if m.is_home else "Exterieur",
                m.competition or "-", f"{m.goals_for}-{m.goals_against}" if m.goals_for is not None else "-",
                RESULTS.get(match_result(m) or "", m.status.value.capitalize() if m.status.value != "scheduled" else "A venir"),
            ]
            for m in matches
        ],
        [60, 130, 60, 110, 45, 70],
    )
    pdf.paragraph(
        "Indicateurs calcules a partir des donnees enregistrees dans FootPerf AI. Les informations medicales "
        "detaillees ne figurent pas dans ce rapport (confidentialite)."
        , 8)
    record_activity(db, admin, "exported", "report", team.id, f"Rapport PDF : {team.name}")
    db.commit()
    content = pdf.render(f"FootPerf AI - genere le {datetime.now(UTC):%d/%m/%Y %H:%M} UTC")
    ascii_name = unicodedata.normalize("NFKD", team.name).encode("ascii", "ignore").decode("ascii")
    safe_name = "".join(char if char.isalnum() else "-" for char in ascii_name.lower()).strip("-") or "equipe"
    return Response(
        content=content,
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="rapport-{safe_name}.pdf"'},
    )
