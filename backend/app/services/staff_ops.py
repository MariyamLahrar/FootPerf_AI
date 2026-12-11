"""Operations STAFF sur les matchs et les seances (memes tables que l'ADMIN et le PLAYER).

Une composition, une statistique, une seance ou une presence enregistree ici est
immediatement visible dans les espaces ADMIN et PLAYER : aucune copie de donnees.
"""
import csv
import io
import unicodedata
from datetime import UTC, datetime
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import select

from app.core.errors import AppError
from app.models.player_space import PlayerRpeReport
from app.models.sport import (
    AttendanceStatus,
    Match,
    MatchPlayerStat,
    MatchStatus,
    Player,
    TeamStatus,
    TrainingAttendance,
    TrainingSession,
    TrainingStatus,
)
from app.permissions.scopes import Capability
from app.permissions.staff_context import StaffContext
from app.schemas.sport import AttendanceInput, MatchCreate, TrainingCreate
from app.services.activity import record_activity
from app.services.sport import STAT_FIELDS, derived_indicators, ensure_team, match_read, ratio, stat_read, training_read
from app.services.staff_space import availability_map, player_item, team_players

PHYSICAL_FIELDS = ("distance_km", "max_speed_kmh", "sprints", "accelerations", "rpe", "avg_heart_rate", "max_heart_rate")
PRESENT = (AttendanceStatus.PRESENT, AttendanceStatus.LATE)


def _label(match: Match) -> str:
    return f"{match.team.name} {'vs' if match.is_home else '@'} {match.opponent} ({match.kickoff_at:%d/%m/%Y})"


def _session_label(session: TrainingSession) -> str:
    return f"{session.team.name} - séance du {session.starts_at:%d/%m/%Y}"


# ======================================================================= matchs
def match_detail(db, ctx: StaffContext, match: Match) -> dict:
    rows = sorted(match.stats, key=lambda r: (not r.is_starter, r.lineup_slot if r.lineup_slot is not None else 99,
                                              r.player.jersey_number or 99))
    stats = []
    for row in rows:
        read = stat_read(row).model_dump()
        read["lineup_slot"] = row.lineup_slot
        stats.append(read)
    totals: dict = {field: sum(getattr(r, field) for r in rows) for field in STAT_FIELDS if field != "minutes"}
    for field in ("xg", "xa"):
        values = [getattr(r, field) for r in rows if getattr(r, field) is not None]
        totals[field] = round(sum(values), 2) if values else None
    totals.update({k: v for k, v in derived_indicators(totals).items() if not k.endswith("per90")})
    roster = team_players(db, [match.team_id])
    avail = availability_map(db, [p.id for p in roster], match.kickoff_at.date())
    return {
        **match_read(match, len(rows)).model_dump(),
        "stats": stats if ctx.can(Capability.VIEW_PERFORMANCE) or ctx.can(Capability.EDIT_MATCH_STATS) else [
            {k: s[k] for k in ("player_id", "player_name", "jersey_number", "primary_position", "is_starter", "position", "lineup_slot", "minutes")}
            for s in stats
        ],
        "totals": totals if ctx.can(Capability.VIEW_PERFORMANCE) else None,
        "roster": [player_item(p, avail[p.id], ctx) for p in roster],
        "permissions": {
            "edit_match": ctx.can(Capability.MANAGE_MATCHES),
            "edit_lineup": ctx.can(Capability.MANAGE_LINEUP),
            "edit_stats": ctx.can(Capability.EDIT_MATCH_STATS),
        },
    }


def create_match(db, ctx: StaffContext, payload: MatchCreate) -> dict:
    ctx.require_team(payload.team_id, Capability.MANAGE_MATCHES)
    team = ensure_team(db, payload.team_id)
    if team.status == TeamStatus.ARCHIVED:
        raise AppError(422, "validation_error", "Impossible de programmer un match pour une equipe archivee")
    match = Match(**payload.model_dump())
    db.add(match)
    db.flush()
    db.refresh(match)
    record_activity(db, ctx.user, "created", "match", match.id, f"Match créé (staff) : {_label(match)}")
    db.commit()
    return match_read(match).model_dump()


def update_match(db, ctx: StaffContext, match: Match, data: dict) -> dict:
    ctx.require_team(match.team_id, Capability.MANAGE_MATCHES)
    if "team_id" in data and data["team_id"] != match.team_id:
        raise AppError(422, "validation_error", "L'equipe d'un match ne peut pas etre changee depuis l'espace staff")
    merged = {field: getattr(match, field) for field in MatchCreate.model_fields} | data
    if merged.get("status") != MatchStatus.PLAYED:
        merged["goals_for"] = merged["goals_against"] = data["goals_for"] = data["goals_against"] = None
    try:
        MatchCreate.model_validate(merged)
    except ValidationError as exc:
        raise AppError(422, "validation_error", exc.errors()[0]["msg"].removeprefix("Value error, ")) from exc
    has_stats = any(r.minutes or r.goals or r.assists or r.shots for r in match.stats)
    if merged["status"] != MatchStatus.PLAYED and has_stats:
        raise AppError(409, "conflict", "Ce match a des statistiques : il doit rester au statut « joué »")
    for field, value in data.items():
        setattr(match, field, value)
    db.flush()
    record_activity(db, ctx.user, "updated", "match", match.id, f"Match modifié (staff) : {_label(match)}")
    db.commit()
    db.refresh(match)
    return match_read(match, len(match.stats)).model_dump()


def _team_roster(db, match_or_session_team: UUID, ids: list[UUID]) -> dict[UUID, Player]:
    players = {p.id: p for p in db.scalars(select(Player).where(Player.id.in_(ids)))} if ids else {}
    for player_id in ids:
        player = players.get(player_id)
        if player is None or player.team_id != match_or_session_team:
            raise AppError(422, "validation_error", "Chaque joueur doit appartenir a l'equipe concernee")
    return players


def save_lineup(db, ctx: StaffContext, match: Match, formation: str, rows: list) -> dict:
    """Composition : titulaires (emplacement sur le terrain) et remplacants.

    Les statistiques deja saisies des joueurs conserves sont preservees ; un joueur retire de
    la composition perd sa ligne de statistiques (decision explicite de l'entraineur).
    """
    ctx.require_team(match.team_id, Capability.MANAGE_LINEUP)
    if match.status in (MatchStatus.CANCELLED, MatchStatus.POSTPONED):
        raise AppError(422, "validation_error", "Composition impossible pour un match annule ou reporte")
    _team_roster(db, match.team_id, [r.player_id for r in rows])
    existing = {row.player_id: row for row in match.stats}
    wanted = {r.player_id for r in rows}
    removed = [row for pid, row in existing.items() if pid not in wanted]
    if any(row.minutes or row.goals or row.assists for row in removed) and match.status == MatchStatus.PLAYED:
        names = ", ".join(f"{row.player.first_name} {row.player.last_name}" for row in removed if row.minutes)
        raise AppError(409, "conflict", f"Joueurs avec temps de jeu enregistre, a conserver : {names}")
    for row in removed:
        match.stats.remove(row)
    for r in rows:
        row = existing.get(r.player_id)
        if row is None:
            row = MatchPlayerStat(player_id=r.player_id)
            match.stats.append(row)
        row.is_starter, row.position, row.lineup_slot = r.is_starter, r.position, r.lineup_slot
    match.formation = formation
    db.flush()
    record_activity(db, ctx.user, "updated", "match", match.id, f"Composition enregistrée : {_label(match)}")
    db.commit()
    db.refresh(match)
    return match_detail(db, ctx, match)


def save_stats(db, ctx: StaffContext, match: Match, rows: list) -> dict:
    ctx.require_team(match.team_id, Capability.EDIT_MATCH_STATS)
    if match.status != MatchStatus.PLAYED:
        raise AppError(422, "validation_error", "Les statistiques ne peuvent etre saisies que pour un match joue")
    existing = {row.player_id: row for row in match.stats}
    ids = [r.player_id for r in rows]
    if len(ids) != len(set(ids)):
        raise AppError(422, "validation_error", "Un joueur apparait plusieurs fois")
    missing = [pid for pid in ids if pid not in existing]
    if missing:
        raise AppError(422, "validation_error", "Les statistiques ne concernent que les joueurs de la composition")
    if match.goals_for is not None:
        scored = sum(r.goals for r in rows) + sum(row.goals for pid, row in existing.items() if pid not in ids)
        if scored > match.goals_for:
            raise AppError(422, "validation_error", f"Total des buts saisis ({scored}) superieur au score de l'equipe ({match.goals_for})")
    for r in rows:
        row = existing[r.player_id]
        for field in (*STAT_FIELDS, "xg", "xa"):
            setattr(row, field, getattr(r, field))
    db.flush()
    record_activity(db, ctx.user, "updated", "match", match.id, f"Statistiques enregistrées : {_label(match)}")
    db.commit()
    db.refresh(match)
    return match_detail(db, ctx, match)


# ======================================================================= seances
def training_detail(db, ctx: StaffContext, session: TrainingSession) -> dict:
    roster = team_players(db, [session.team_id])
    avail = availability_map(db, [p.id for p in roster], session.starts_at.date())
    rows = {row.player_id: row for row in session.attendance}
    reports = {r.player_id: r for r in db.scalars(select(PlayerRpeReport).where(PlayerRpeReport.session_id == session.id))}
    see_load = ctx.can(Capability.VIEW_LOAD) or ctx.can(Capability.EDIT_PHYSICAL_DATA)
    see_comments = ctx.can(Capability.VIEW_WELLNESS_COMMENTS)
    players = []
    for player in roster:
        row = rows.get(player.id)
        report = reports.get(player.id)
        entry = {**player_item(player, avail[player.id], ctx), "attendance": None, "self_rpe": None}
        if row is not None:
            entry["attendance"] = {"status": row.status, "minutes": row.minutes}
            if see_load:
                entry["attendance"].update({f: getattr(row, f) for f in PHYSICAL_FIELDS} | {"srpe": row.srpe})
        if report is not None and see_load:
            entry["self_rpe"] = {"rpe": report.rpe, "comment": report.comment if see_comments else None}
        players.append(entry)
    present = [r for r in session.attendance if r.status in PRESENT]

    def average(field):
        values = [getattr(r, field) for r in present if getattr(r, field) is not None]
        return round(sum(values) / len(values), 1) if values else None

    loads = [r.srpe for r in present if r.srpe is not None]
    summary = {"attendance_rate": ratio(len(present), len(session.attendance)), "present": len(present),
               "absent": len(session.attendance) - len(present), "recorded": len(session.attendance)}
    if see_load:
        summary.update({
            "avg_rpe": average("rpe"), "avg_distance_km": average("distance_km"),
            "max_speed_kmh": max((r.max_speed_kmh for r in present if r.max_speed_kmh is not None), default=None),
            "total_sprints": sum(r.sprints or 0 for r in present) if present else None,
            "avg_heart_rate": average("avg_heart_rate"),
            "total_load": sum(loads) if loads else None, "avg_load": round(sum(loads) / len(loads)) if loads else None,
            "self_reports": len(reports),
        })
    return {
        **training_read(session).model_dump(),
        "players": players,
        "summary": summary,
        "permissions": {
            "edit_session": ctx.can(Capability.MANAGE_TRAINING),
            "record_attendance": ctx.can(Capability.RECORD_ATTENDANCE),
            "edit_physical": ctx.can(Capability.EDIT_PHYSICAL_DATA),
        },
    }


def create_training(db, ctx: StaffContext, payload: TrainingCreate) -> dict:
    ctx.require_team(payload.team_id, Capability.MANAGE_TRAINING)
    team = ensure_team(db, payload.team_id)
    if team.status == TeamStatus.ARCHIVED:
        raise AppError(422, "validation_error", "Impossible de planifier une seance pour une equipe archivee")
    if payload.status != TrainingStatus.PLANNED:
        raise AppError(422, "validation_error", "Une nouvelle seance est creee au statut « planifiee »")
    session = TrainingSession(**payload.model_dump())
    db.add(session)
    db.flush()
    db.refresh(session)
    record_activity(db, ctx.user, "created", "training", session.id, f"Séance planifiée (staff) : {_session_label(session)}")
    db.commit()
    return training_read(session).model_dump()


def update_training(db, ctx: StaffContext, session: TrainingSession, data: dict) -> dict:
    ctx.require_team(session.team_id, Capability.MANAGE_TRAINING)
    for required in ("starts_at", "duration_min", "type", "intensity", "status"):
        if required in data and data[required] is None:
            raise AppError(422, "validation_error", f"Le champ {required} est obligatoire")
    if "team_id" in data and data["team_id"] != session.team_id:
        raise AppError(422, "validation_error", "L'equipe d'une seance ne peut pas etre changee depuis l'espace staff")
    if data.get("status") == TrainingStatus.CANCELLED and any(r.status in PRESENT for r in session.attendance):
        raise AppError(409, "conflict", "Une seance avec des presences enregistrees ne peut pas etre annulee")
    previous = session.status
    for field, value in data.items():
        setattr(session, field, value)
    db.flush()
    cancelled = session.status == TrainingStatus.CANCELLED and previous != session.status
    record_activity(db, ctx.user, "cancelled" if cancelled else "updated", "training", session.id,
                    f"Séance {'annulée' if cancelled else 'modifiée'} (staff) : {_session_label(session)}")
    db.commit()
    db.refresh(session)
    return training_read(session).model_dump()


def save_attendance(db, ctx: StaffContext, session: TrainingSession, rows: list[AttendanceInput]) -> dict:
    """Presences ; les donnees physiques ne sont modifiees qu'avec ``edit_physical_data``
    (sinon les valeurs existantes sont conservees)."""
    ctx.require_team(session.team_id, Capability.RECORD_ATTENDANCE)
    if session.status == TrainingStatus.CANCELLED:
        raise AppError(422, "validation_error", "Impossible de saisir les presences d'une seance annulee")
    ids = [r.player_id for r in rows]
    if len(ids) != len(set(ids)):
        raise AppError(422, "validation_error", "Un joueur apparait plusieurs fois")
    players = _team_roster(db, session.team_id, ids)
    can_physical = ctx.can(Capability.EDIT_PHYSICAL_DATA)
    existing = {row.player_id: row for row in session.attendance}
    for r in rows:
        if r.minutes is not None and r.minutes > session.duration_min:
            p = players[r.player_id]
            raise AppError(422, "validation_error", f"{p.first_name} {p.last_name} : minutes superieures a la duree de la seance")
    for row in [row for pid, row in existing.items() if pid not in set(ids)]:
        session.attendance.remove(row)
    for r in rows:
        row = existing.get(r.player_id)
        if row is None:
            row = TrainingAttendance(player_id=r.player_id, status=r.status)
            session.attendance.append(row)
        row.status, row.minutes = r.status, r.minutes
        if r.status not in PRESENT:
            for field in PHYSICAL_FIELDS:
                setattr(row, field, None)
            row.minutes = None
        elif can_physical:
            for field in PHYSICAL_FIELDS:
                setattr(row, field, getattr(r, field))
    if session.status == TrainingStatus.PLANNED and session.starts_at <= datetime.now(UTC) and any(r.status in PRESENT for r in rows):
        session.status = TrainingStatus.COMPLETED
    db.flush()
    record_activity(db, ctx.user, "updated", "training", session.id, f"Présences enregistrées (staff) : {_session_label(session)}")
    db.commit()
    db.refresh(session)
    return training_detail(db, ctx, session)


# ======================================================================= import GPS (CSV)
TEMPLATE_HEADER = ["numero", "joueur", "statut", "minutes", "distance_km", "vitesse_max_kmh", "sprints",
                   "accelerations", "rpe", "fc_moyenne", "fc_max"]
COLUMN_ALIASES = {
    "numero": "jersey_number", "number": "jersey_number", "jersey_number": "jersey_number", "n": "jersey_number",
    "joueur": "player", "player": "player", "nom": "player",
    "statut": "status", "status": "status",
    "minutes": "minutes", "duree_min": "minutes",
    "distance_km": "distance_km", "distance": "distance_km",
    "vitesse_max_kmh": "max_speed_kmh", "max_speed_kmh": "max_speed_kmh", "vmax": "max_speed_kmh",
    "sprints": "sprints", "accelerations": "accelerations",
    "rpe": "rpe",
    "fc_moyenne": "avg_heart_rate", "avg_heart_rate": "avg_heart_rate",
    "fc_max": "max_heart_rate", "max_heart_rate": "max_heart_rate",
}
STATUS_ALIASES = {"present": "present", "présent": "present", "retard": "late", "late": "late", "absent": "absent",
                  "excuse": "excused", "excusé": "excused", "excused": "excused"}
UNIT_LIMITS = {
    "distance_km": (0, 20, "km (0 à 20) — une valeur en mètres doit être convertie"),
    "max_speed_kmh": (0, 40, "km/h (0 à 40)"),
    "avg_heart_rate": (40, 220, "bpm (40 à 220)"),
    "max_heart_rate": (60, 230, "bpm (60 à 230)"),
    "rpe": (1, 10, "échelle 1 à 10"),
    "sprints": (0, 150, "nombre (0 à 150)"),
    "accelerations": (0, 300, "nombre (0 à 300)"),
}


def _norm(value: str) -> str:
    value = unicodedata.normalize("NFKD", value.strip().lower())
    return "".join(c for c in value if not unicodedata.combining(c)).replace(" ", "_").replace("°", "")


def gps_template(session: TrainingSession | None = None, roster: list[Player] | None = None) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, delimiter=";")
    writer.writerow(TEMPLATE_HEADER)
    examples = roster[:3] if roster else []
    if not examples:
        writer.writerow([10, "Prénom Nom", "present", 75, 6.4, 31.2, 14, 22, 7, 152, 188])
    for p in examples:
        writer.writerow([p.jersey_number or "", f"{p.first_name} {p.last_name}", "present", "", "", "", "", "", "", "", ""])
    return buffer.getvalue()


def _number(raw: str, field: str) -> tuple[float | None, str | None]:
    raw = raw.strip().replace(",", ".")
    if raw == "":
        return None, None
    try:
        value = float(raw)
    except ValueError:
        return None, f"{field} : valeur non numérique « {raw} »"
    low, high, unit = UNIT_LIMITS.get(field, (0, 240, "minutes (0 à 240)"))
    if not low <= value <= high:
        return None, f"{field} : {raw} hors limites, unité attendue {unit}"
    return value, None


def gps_import(db, ctx: StaffContext, session: TrainingSession, text: str, confirm: bool) -> dict:
    ctx.require_team(session.team_id, Capability.EDIT_PHYSICAL_DATA)
    if session.status == TrainingStatus.CANCELLED:
        raise AppError(422, "validation_error", "Import impossible pour une seance annulee")
    if session.starts_at > datetime.now(UTC):
        raise AppError(422, "validation_error", "Les donnees GPS s'importent apres le debut de la seance")
    sample = text[:2000]
    delimiter = ";" if sample.count(";") >= sample.count(",") else ","
    reader = csv.reader(io.StringIO(text.lstrip("﻿")), delimiter=delimiter)
    try:
        header = next(reader)
    except StopIteration as exc:
        raise AppError(422, "validation_error", "Fichier vide") from exc
    columns = [COLUMN_ALIASES.get(_norm(h)) for h in header]
    unknown = [h for h, c in zip(header, columns, strict=True) if c is None and h.strip()]
    if "jersey_number" not in columns and "player" not in columns:
        raise AppError(422, "validation_error", "Colonne « numero » ou « joueur » obligatoire (voir le modele)")
    roster = team_players(db, [session.team_id])
    by_number = {p.jersey_number: p for p in roster if p.jersey_number is not None}
    by_name = {_norm(f"{p.first_name} {p.last_name}"): p for p in roster}
    existing = {row.player_id: row for row in session.attendance}
    seen: set[UUID] = set()
    preview = []
    for line_no, raw in enumerate(reader, start=2):
        if not any(cell.strip() for cell in raw):
            continue
        cells = dict(zip(columns, raw + [""] * (len(columns) - len(raw)), strict=False))
        errors: list[str] = []
        player = None
        number = (cells.get("jersey_number") or "").strip()
        if number:
            player = by_number.get(int(number)) if number.isdigit() else None
            if player is None:
                errors.append(f"numéro {number} inconnu dans l'effectif")
        elif cells.get("player"):
            player = by_name.get(_norm(cells["player"]))
            if player is None:
                errors.append(f"joueur « {cells['player'].strip()} » introuvable dans l'effectif")
        else:
            errors.append("numéro ou nom du joueur manquant")
        status = STATUS_ALIASES.get(_norm(cells.get("status") or "present"))
        if status is None:
            errors.append(f"statut « {cells.get('status')} » inconnu (present, retard, absent, excuse)")
        values: dict = {}
        for field in ("minutes", *PHYSICAL_FIELDS):
            if cells.get(field) is None:
                continue
            value, error = _number(cells[field], field)
            if error:
                errors.append(error)
            elif value is not None:
                values[field] = value if field in ("distance_km", "max_speed_kmh") else int(value)
        if values.get("minutes") and values["minutes"] > session.duration_min:
            errors.append(f"minutes : {values['minutes']} > durée de la séance ({session.duration_min} min)")
        if values.get("avg_heart_rate") and values.get("max_heart_rate") and values["avg_heart_rate"] > values["max_heart_rate"]:
            errors.append("fc_moyenne supérieure à fc_max")
        state = "ok"
        if not errors and player is not None:
            try:
                AttendanceInput(player_id=player.id, status=status, **values)
            except ValidationError as exc:
                errors.append(exc.errors()[0]["msg"].removeprefix("Value error, "))
        if errors:
            state = "invalid"
        elif player.id in seen:
            state, errors = "duplicate", ["joueur déjà présent plus haut dans le fichier (ligne ignorée)"]
        elif player.id in existing and any(getattr(existing[player.id], f) is not None for f in PHYSICAL_FIELDS):
            state = "update"
        if player is not None and state in ("ok", "update"):
            seen.add(player.id)
        preview.append({"line": line_no, "player_id": player.id if player else None,
                        "player_name": f"{player.first_name} {player.last_name}" if player else None,
                        "jersey_number": player.jersey_number if player else None,
                        "status": status, "values": values, "state": state, "errors": errors})
    valid = [row for row in preview if row["state"] in ("ok", "update")]
    summary = {"rows": len(preview), "valid": len(valid), "updates": sum(1 for r in valid if r["state"] == "update"),
               "invalid": sum(1 for r in preview if r["state"] == "invalid"),
               "duplicates": sum(1 for r in preview if r["state"] == "duplicate"), "unknown_columns": unknown}
    if not confirm:
        return {"applied": False, "rows": preview, "summary": summary}
    if not valid:
        raise AppError(422, "validation_error", "Aucune ligne valide a importer")
    for row in valid:
        attendance = existing.get(row["player_id"])
        if attendance is None:
            attendance = TrainingAttendance(player_id=row["player_id"], status=row["status"])
            session.attendance.append(attendance)
        attendance.status = row["status"]
        absent = row["status"] not in PRESENT
        attendance.minutes = None if absent else row["values"].get("minutes", attendance.minutes)
        for field in PHYSICAL_FIELDS:
            attendance_value = None if absent else row["values"].get(field)
            setattr(attendance, field, attendance_value)
    if session.status == TrainingStatus.PLANNED:
        session.status = TrainingStatus.COMPLETED
    db.flush()
    record_activity(db, ctx.user, "imported", "training", session.id,
                    f"Import GPS ({len(valid)} joueurs) : {_session_label(session)}")
    db.commit()
    db.refresh(session)
    return {"applied": True, "rows": preview, "summary": summary, "session": training_detail(db, ctx, session)}
