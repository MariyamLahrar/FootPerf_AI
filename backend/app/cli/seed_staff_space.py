"""Complements de demonstration de l'espace STAFF (appele par ``seed_demo_data``).

Idempotent et non destructif : n'ajoute que ce qui manque.
- 3 comptes STAFF supplementaires relies aux profils existants (preparateur, analyste,
  medical) ; le compte ``staff@`` reste l'entraineur. Mots de passe dans le fichier local
  d'identifiants (``.env.demo`` ou ``.env.test.demo``, ignores par Git).
- Dossiers medicaux fictifs pour les indisponibilites medicales de demonstration existantes.
- Schemas et emplacements de composition pour les matchs de demonstration joues.
- Exercices structures pour les seances de demonstration (deduits du programme existant).
"""
import re
from datetime import date, timedelta

from sqlalchemy import select

from app.auth.security import generate_temporary_password, hash_password
from app.models.medical import Injury, InjuryContext, InjurySeverity, InjuryStatus, InjuryUpdate, ReturnDecision
from app.models.sport import AbsenceType, Intensity, Match, MatchStatus, PlayerAbsence, StaffMember, StaffProfile, TrainingSession
from app.models.user import User, UserRole

STAFF_ACCOUNTS = {
    StaffProfile.PHYSICAL_TRAINER: ("prepa@footperf.example.com", "STAFF_PHYSICAL"),
    StaffProfile.PERFORMANCE_ANALYST: ("analyste@footperf.example.com", "STAFF_ANALYST"),
    StaffProfile.MEDICAL: ("medical@footperf.example.com", "STAFF_MEDICAL"),
}
SLOTS_433 = {"GK": [0], "LB": [1], "CB": [2, 3], "RB": [4], "DM": [5], "CM": [6, 5, 7], "AM": [7, 6], "LW": [8], "ST": [9], "RW": [10]}
PROGRAM_LINE = re.compile(r"^(?P<name>.+?)\s*\((?P<minutes>\d+) min\)$")


def _write_credentials(path, entries: dict[str, tuple[str, str]]) -> None:
    lines = path.read_text(encoding="utf-8").splitlines() if path.exists() else [
        "# Identifiants locaux de demonstration — ne pas versionner ni partager."
    ]
    prefixes = tuple(f"{key}_" for key in entries)
    lines = [line for line in lines if not line.startswith(prefixes)]
    for key, (email, password) in entries.items():
        lines += [f"{key}_EMAIL={email}", f"{key}_PASSWORD={password}"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def seed_staff_space(db, today: date, credentials_file) -> dict:
    counts = {"staff_accounts": 0, "injuries": 0, "lineups": 0, "exercises": 0}
    created: dict[str, tuple[str, str]] = {}
    for profile, (email, key) in STAFF_ACCOUNTS.items():
        member = db.scalar(select(StaffMember).where(StaffMember.is_demo.is_(True), StaffMember.profile == profile))
        if member is None or member.user_id is not None:
            continue
        user = db.scalar(select(User).where(User.email == email))
        if user is None:
            password = generate_temporary_password() + "Fp7"
            user = User(email=email, hashed_password=hash_password(password), role=UserRole.STAFF,
                        first_name=member.first_name, last_name=member.last_name)
            db.add(user)
            db.flush()
            created[key] = (email, password)
        if user.role == UserRole.STAFF and db.scalar(select(StaffMember.id).where(StaffMember.user_id == user.id)) is None:
            member.user_id = user.id
            counts["staff_accounts"] += 1
    coach = db.scalar(select(StaffMember).where(StaffMember.is_demo.is_(True), StaffMember.profile == StaffProfile.COACH))
    if coach and coach.user_id:
        account = db.get(User, coach.user_id)
        if account and not account.first_name and not account.last_name:
            account.first_name, account.last_name = coach.first_name, coach.last_name
    if created:
        _write_credentials(credentials_file, created)

    # Dossiers medicaux fictifs relies aux indisponibilites medicales de demonstration.
    linked = set(db.scalars(select(Injury.absence_id).where(Injury.absence_id.is_not(None))))
    medical_user = db.scalar(select(StaffMember.user_id).where(StaffMember.is_demo.is_(True), StaffMember.profile == StaffProfile.MEDICAL))
    absences = db.scalars(select(PlayerAbsence).where(PlayerAbsence.is_demo.is_(True), PlayerAbsence.type == AbsenceType.MEDICAL)
                          .order_by(PlayerAbsence.start_date))
    for index, absence in enumerate(absences):
        if absence.id in linked:
            continue
        ended = absence.end_date is not None and absence.end_date < today
        back = absence.end_date + timedelta(days=1) if absence.end_date else None
        injury = Injury(
            player_id=absence.player_id, absence_id=absence.id, recorded_by=medical_user, injury_date=absence.start_date,
            injury_type=["Lésion musculaire (fictif)", "Entorse (fictif)"][index % 2],
            body_area=["Ischio-jambiers", "Cheville"][index % 2], side=["left", "right"][index % 2],
            mechanism="[Démo] Sprint en fin de séance" if index % 2 == 0 else "[Démo] Appui instable lors d'un duel",
            context=InjuryContext.TRAINING if index % 2 == 0 else InjuryContext.MATCH,
            severity=InjurySeverity.MODERATE, status=InjuryStatus.FIT if ended else InjuryStatus.REHAB,
            expected_return_date=back, actual_return_date=back if ended else None,
            confidential_notes="[Démo] Observation fictive : protocole de soins et de réathlétisation en cours.", is_demo=True,
        )
        db.add(injury)
        db.flush()
        db.add(InjuryUpdate(injury_id=injury.id, author_id=medical_user, update_date=absence.start_date, stage=InjuryStatus.INJURED,
                            note="[Démo] Ouverture du dossier, examen clinique."))
        db.add(InjuryUpdate(injury_id=injury.id, author_id=medical_user, update_date=min(today, absence.start_date + timedelta(days=4)),
                            stage=InjuryStatus.REHAB, note="[Démo] Début de la réathlétisation."))
        if ended:
            db.add(InjuryUpdate(injury_id=injury.id, author_id=medical_user, update_date=back, stage=InjuryStatus.FIT,
                                return_decision=ReturnDecision.CLEARED_MATCH, decided_by="Salma Idrissi-Démo (staff médical)",
                                note="[Démo] Tests de reprise validés."))
        counts["injuries"] += 1

    # Compositions : schema 4-3-3 et emplacements des titulaires (uniquement si absents).
    for match in db.scalars(select(Match).where(Match.is_demo.is_(True), Match.status == MatchStatus.PLAYED, Match.formation.is_(None))):
        free = set(range(11))
        starters = sorted((row for row in match.stats if row.is_starter), key=lambda r: r.player.jersey_number or 99)
        pending = []
        for row in starters:
            position = (row.position or row.player.primary_position).value
            slot = next((s for s in SLOTS_433.get(position, []) if s in free), None)
            if slot is None:
                pending.append(row)
            else:
                row.lineup_slot = slot
                free.discard(slot)
        for row in pending:
            if free:
                row.lineup_slot = min(free)
                free.discard(row.lineup_slot)
        match.formation = "4-3-3"
        counts["lineups"] += 1

    # Exercices structures a partir du programme texte des seances de demonstration.
    for session in db.scalars(select(TrainingSession).where(TrainingSession.is_demo.is_(True), TrainingSession.exercises.is_(None))):
        exercises = []
        for line in (session.description or "").splitlines():
            found = PROGRAM_LINE.match(line.strip())
            if found:
                exercises.append({"name": found["name"], "duration_min": int(found["minutes"]),
                                  "intensity": session.intensity.value if session.intensity != Intensity.LOW else "low", "notes": None})
        if exercises:
            session.exercises = exercises
            counts["exercises"] += 1
    db.flush()
    return counts
