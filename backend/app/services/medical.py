"""Suivi medical (profil medical) et disponibilite partageable.

- Le dossier detaille (blessure, observations, etapes, decisions) n'est lu et ecrit qu'avec
  les capacites ``view_medical`` / ``edit_medical``.
- Chaque blessure est reliee a une absence ``medical`` synchronisee : c'est la seule
  information diffusee aux autres profils, a l'ADMIN et au joueur (indisponible + dates).
- Chaque consultation ou modification est tracee dans ``medical_access_logs``.
- Aucune valeur n'est deduite automatiquement : statut, dates et decisions sont saisis par
  le personnel habilite.
"""
from datetime import date, timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.errors import AppError
from app.models.medical import Injury, InjuryStatus, InjuryUpdate, MedicalAccessLog, ReturnDecision
from app.models.sport import AbsenceType, Player, PlayerAbsence
from app.models.user import User
from app.permissions.scopes import Capability
from app.permissions.staff_context import StaffContext
from app.services.activity import record_activity

STATUS_LABELS = {
    InjuryStatus.INJURED: "Blessé",
    InjuryStatus.REHAB: "En réathlétisation",
    InjuryStatus.RETURN_TO_TRAINING: "Reprise de l'entraînement",
    InjuryStatus.FIT: "Apte",
}
DECISION_LABELS = {
    ReturnDecision.NOT_CLEARED: "Retour non autorisé",
    ReturnDecision.CLEARED_TRAINING: "Retour à l'entraînement autorisé",
    ReturnDecision.CLEARED_MATCH: "Retour à la compétition autorisé",
}
SEVERITY_RULE = "Gravité indicative selon la durée d'absence estimée : légère 1-7 j, modérée 8-28 j, sévère > 28 j."


def log_access(db: Session, user: User, action: str, detail: str, player_id: UUID | None = None,
               injury_id: UUID | None = None) -> None:
    db.add(MedicalAccessLog(user_id=user.id, action=action, player_id=player_id, injury_id=injury_id, detail=detail[:200]))


def _absence_end(status: InjuryStatus, expected: date | None, actual: date | None, start: date) -> date | None:
    """Dernier jour d'indisponibilite partageable."""
    if status == InjuryStatus.FIT:
        end = (actual or date.today()) - timedelta(days=1)
        return max(start, end)
    if expected and expected > date.today():
        return max(start, expected - timedelta(days=1))
    return None  # retour non date ou depasse : indisponible jusqu'a la decision du staff medical


def _sync_absence(db: Session, injury: Injury) -> None:
    end = _absence_end(injury.status, injury.expected_return_date, injury.actual_return_date, injury.injury_date)
    absence = injury.absence
    if absence is None:
        absence = PlayerAbsence(player_id=injury.player_id, type=AbsenceType.MEDICAL, start_date=injury.injury_date,
                                end_date=end, is_demo=injury.is_demo)
        db.add(absence)
        db.flush()
        injury.absence_id = absence.id
        injury.absence = absence
    else:
        absence.start_date, absence.end_date = injury.injury_date, end


def injury_read(injury: Injury, with_updates: bool = False) -> dict:
    data = {
        "id": injury.id,
        "player_id": injury.player_id,
        "player_name": f"{injury.player.first_name} {injury.player.last_name}",
        "team_name": injury.player.team.name if injury.player.team else None,
        "injury_date": injury.injury_date,
        "injury_type": injury.injury_type,
        "body_area": injury.body_area,
        "side": injury.side,
        "mechanism": injury.mechanism,
        "context": injury.context,
        "severity": injury.severity,
        "status": injury.status,
        "status_label": STATUS_LABELS[injury.status],
        "expected_return_date": injury.expected_return_date,
        "actual_return_date": injury.actual_return_date,
        "confidential_notes": injury.confidential_notes,
        "days_out": ((injury.actual_return_date or date.today()) - injury.injury_date).days,
        "overdue": injury.status != InjuryStatus.FIT and injury.expected_return_date is not None
        and injury.expected_return_date < date.today(),
        # jours de retard (echeance depassee, dossier ouvert) ou restants (echeance future), recalcules a chaque lecture
        "overdue_days": (date.today() - injury.expected_return_date).days
        if injury.status != InjuryStatus.FIT and injury.expected_return_date and injury.expected_return_date < date.today() else 0,
        "days_until_return": (injury.expected_return_date - date.today()).days
        if injury.status != InjuryStatus.FIT and injury.expected_return_date and injury.expected_return_date >= date.today() else None,
        "updated_at": injury.updated_at,
    }
    if with_updates:
        data["updates"] = [
            {"id": u.id, "update_date": u.update_date, "stage": u.stage, "stage_label": STATUS_LABELS[u.stage], "note": u.note,
             "return_decision": u.return_decision,
             "return_decision_label": DECISION_LABELS[u.return_decision] if u.return_decision else None,
             "decided_by": u.decided_by, "created_at": u.created_at}
            for u in sorted(injury.updates, key=lambda u: (u.update_date, u.created_at), reverse=True)
        ]
    return data


def _injuries_query():
    return select(Injury).options(selectinload(Injury.player).selectinload(Player.team), selectinload(Injury.updates))


def list_injuries(db: Session, ctx: StaffContext, team_id: UUID | None = None, status: str | None = None,
                  player_id: UUID | None = None) -> dict:
    ctx.require(Capability.VIEW_MEDICAL)
    team_ids = ctx.teams_filter(team_id)
    statement = _injuries_query().join(Player, Player.id == Injury.player_id).where(Player.team_id.in_(team_ids))
    if status == "active":
        statement = statement.where(Injury.status != InjuryStatus.FIT)
    elif status:
        statement = statement.where(Injury.status == status)
    if player_id:
        statement = statement.where(Injury.player_id == player_id)
    injuries = list(db.scalars(statement.order_by(Injury.injury_date.desc()))) if team_ids else []
    log_access(db, ctx.user, "list", f"Consultation de la liste des blessures ({len(injuries)})")
    db.commit()
    items = [injury_read(i) for i in injuries]
    active = [i for i in items if i["status"] != InjuryStatus.FIT]
    return {
        "items": items,
        "summary": {
            "active": len(active),
            "injured": sum(1 for i in active if i["status"] == InjuryStatus.INJURED),
            "rehab": sum(1 for i in active if i["status"] == InjuryStatus.REHAB),
            "returning": sum(1 for i in active if i["status"] == InjuryStatus.RETURN_TO_TRAINING),
            "overdue": sum(1 for i in active if i["overdue"]),
            "days_out_total": sum(i["days_out"] for i in active),
        },
        "rules": [SEVERITY_RULE, "Retour prévisionnel dépassé : rappel de suivi (aucune décision automatique)."],
    }


def _injury(db: Session, ctx: StaffContext, injury_id: UUID, capability: Capability) -> Injury:
    ctx.require(capability)
    injury = db.scalar(_injuries_query().where(Injury.id == injury_id))
    if injury is None:
        raise AppError(404, "not_found", "Dossier introuvable")
    ctx.require_team(injury.player.team_id, capability)
    return injury


def get_injury(db: Session, ctx: StaffContext, injury_id: UUID) -> dict:
    injury = _injury(db, ctx, injury_id, Capability.VIEW_MEDICAL)
    log_access(db, ctx.user, "view", f"Consultation du dossier de {injury.player.first_name} {injury.player.last_name}",
               injury.player_id, injury.id)
    db.commit()
    return injury_read(injury, with_updates=True)


def player_injuries(db: Session, ctx: StaffContext, player: Player) -> list[dict]:
    ctx.require(Capability.VIEW_MEDICAL)
    injuries = list(db.scalars(_injuries_query().where(Injury.player_id == player.id).order_by(Injury.injury_date.desc())))
    log_access(db, ctx.user, "view", f"Historique médical de {player.first_name} {player.last_name}", player.id)
    db.commit()
    return [injury_read(i, with_updates=True) for i in injuries]


def create_injury(db: Session, ctx: StaffContext, data: dict) -> dict:
    player = ctx.player(db, data["player_id"], Capability.EDIT_MEDICAL)
    data = dict(data)
    status = data.pop("status", None) or InjuryStatus.INJURED
    injury = Injury(**data, recorded_by=ctx.user.id, status=status)
    _check_dates(injury)
    injury.player = player
    db.add(injury)
    db.flush()
    _sync_absence(db, injury)
    db.add(InjuryUpdate(injury_id=injury.id, author_id=ctx.user.id, update_date=injury.injury_date, stage=injury.status,
                        note="Ouverture du dossier."))
    log_access(db, ctx.user, "create", f"Blessure enregistrée pour {player.first_name} {player.last_name}", player.id, injury.id)
    record_activity(db, ctx.user, "updated", "availability", player.id,
                    f"Disponibilité mise à jour : {player.first_name} {player.last_name} (raison médicale)")
    db.commit()
    return get_injury(db, ctx, injury.id)


def update_injury(db: Session, ctx: StaffContext, injury_id: UUID, data: dict) -> dict:
    injury = _injury(db, ctx, injury_id, Capability.EDIT_MEDICAL)
    for field, value in data.items():
        setattr(injury, field, value)
    if injury.status == InjuryStatus.FIT and injury.actual_return_date is None:
        injury.actual_return_date = date.today()
    _check_dates(injury)
    _sync_absence(db, injury)
    log_access(db, ctx.user, "update", f"Dossier modifié : {', '.join(sorted(data)) or 'aucun champ'}", injury.player_id, injury.id)
    db.commit()
    return get_injury(db, ctx, injury.id)


def add_update(db: Session, ctx: StaffContext, injury_id: UUID, data: dict) -> dict:
    """Etape de suivi saisie par le staff medical ; fait evoluer le statut et la disponibilite."""
    injury = _injury(db, ctx, injury_id, Capability.EDIT_MEDICAL)
    if data["update_date"] < injury.injury_date:
        raise AppError(422, "validation_error", "La date de suivi precede la date de la blessure")
    decision = data.get("return_decision")
    if decision and not data.get("decided_by"):
        raise AppError(422, "validation_error", "Indiquez la personne habilitee qui a pris la decision de retour")
    db.add(InjuryUpdate(injury_id=injury.id, author_id=ctx.user.id, **data))
    injury.status = data["stage"]
    if decision == ReturnDecision.CLEARED_MATCH:
        injury.status = InjuryStatus.FIT
    elif decision == ReturnDecision.CLEARED_TRAINING and injury.status in (InjuryStatus.INJURED, InjuryStatus.REHAB):
        injury.status = InjuryStatus.RETURN_TO_TRAINING
    if injury.status == InjuryStatus.FIT:
        injury.actual_return_date = injury.actual_return_date or data["update_date"]
    _sync_absence(db, injury)
    log_access(db, ctx.user, "update", f"Suivi ajouté : {STATUS_LABELS[injury.status]}", injury.player_id, injury.id)
    record_activity(db, ctx.user, "updated", "availability", injury.player_id,
                    f"Disponibilité mise à jour : {injury.player.first_name} {injury.player.last_name}")
    db.commit()
    db.expire(injury)
    return get_injury(db, ctx, injury.id)


def _check_dates(injury: Injury) -> None:
    if injury.expected_return_date and injury.expected_return_date < injury.injury_date:
        raise AppError(422, "validation_error", "Le retour previsionnel precede la date de la blessure")
    if injury.actual_return_date and injury.actual_return_date < injury.injury_date:
        raise AppError(422, "validation_error", "La date de retour precede la date de la blessure")


def audit(db: Session, ctx: StaffContext, limit: int = 100) -> list[dict]:
    ctx.require(Capability.VIEW_MEDICAL)
    players = select(Player.id).where(Player.team_id.in_(ctx.team_ids))
    rows = db.execute(
        select(MedicalAccessLog, User.email, Player.first_name, Player.last_name)
        .join(User, User.id == MedicalAccessLog.user_id, isouter=True)
        .join(Player, Player.id == MedicalAccessLog.player_id, isouter=True)
        .where((MedicalAccessLog.player_id.in_(players)) | (MedicalAccessLog.player_id.is_(None)))
        .order_by(MedicalAccessLog.created_at.desc()).limit(limit)
    ).all()
    return [{"id": log.id, "action": log.action, "detail": log.detail, "created_at": log.created_at, "user_email": email,
             "player_name": f"{first} {last}" if first else None} for log, email, first, last in rows]


# ======================================================================= absences non medicales
def save_absence(db: Session, ctx: StaffContext, data: dict, absence_id: UUID | None = None) -> dict:
    """Absences partageables (suspension, autorisee, selection, personnelle).

    Le motif medical passe exclusivement par un dossier de blessure (profil medical).
    """
    ctx.require(Capability.MANAGE_AVAILABILITY)
    if absence_id:
        absence = db.get(PlayerAbsence, absence_id)
        if absence is None:
            raise AppError(404, "not_found", "Absence introuvable")
        ctx.player(db, absence.player_id, Capability.MANAGE_AVAILABILITY)
        if absence.type == AbsenceType.MEDICAL:
            raise AppError(403, "forbidden", "Une indisponibilite medicale se modifie depuis le dossier medical")
    else:
        ctx.player(db, data["player_id"], Capability.MANAGE_AVAILABILITY)
        absence = PlayerAbsence(player_id=data["player_id"], type=data["type"], start_date=data["start_date"])
        db.add(absence)
    if data.get("type") == AbsenceType.MEDICAL:
        raise AppError(422, "validation_error", "Le motif medical s'enregistre via le suivi medical (profil medical)")
    for field in ("type", "start_date", "end_date", "note"):
        if field in data:
            setattr(absence, field, data[field])
    if absence.end_date and absence.end_date < absence.start_date:
        raise AppError(422, "validation_error", "La date de fin precede la date de debut")
    db.flush()
    player = db.get(Player, absence.player_id)
    record_activity(db, ctx.user, "updated", "availability", player.id,
                    f"Disponibilité mise à jour : {player.first_name} {player.last_name}")
    db.commit()
    return {"id": absence.id, "player_id": absence.player_id, "type": absence.type, "start_date": absence.start_date,
            "end_date": absence.end_date, "note": absence.note}
