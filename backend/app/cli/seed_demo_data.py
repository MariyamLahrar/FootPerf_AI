"""Donnees sportives de demonstration (synthetiques, marquees ``is_demo``).

Usage (depuis backend/) :
    ..\\.venv\\Scripts\\python.exe -m app.cli.seed_demo_data          # cree si absent (idempotent)
    ..\\.venv\\Scripts\\python.exe -m app.cli.seed_demo_data --reset  # remplace uniquement les donnees demo

Contenu : 2 equipes, 25 joueurs, 4 membres du staff, 10 matchs, 20 entrainements, statistiques
individuelles, donnees physiques et indisponibilites. Le generateur est deterministe (graine fixe) ;
les dates sont calculees par rapport au jour d'execution pour toujours offrir des evenements
passes et a venir. Aucun compte existant n'est supprime : staff@ / player@ sont associes a un profil.

Espace PLAYER (complete a chaque execution, sans doublon) : un second compte joueur
``player2@`` (mot de passe aleatoire ajoute a backend/.env.demo), questionnaires de bien-etre
sur 30 jours pour les joueurs de demonstration, frequence cardiaque et programmes de seance,
RPE declares, objectifs personnels et notifications des deux comptes joueurs.
"""
import argparse
import random
from datetime import UTC, date, datetime, time, timedelta

from sqlalchemy import delete, select, text

from app.auth.security import generate_temporary_password, hash_password
from app.core.config import BACKEND_DIR, get_settings
from app.core.db_safety import GUARD_SETTING, GUARD_VALUE, UnsafeDatabaseError, require_destructive_authorization
from app.core.database import SessionLocal
from app.models.player_space import GoalCategory, GoalMetric, Notification, PlayerGoal, PlayerRpeReport, WellnessEntry
from app.models.sport import (
    AbsenceType,
    AttendanceStatus,
    Intensity,
    Match,
    MatchPlayerStat,
    MatchStatus,
    Player,
    PlayerAbsence,
    Position,
    SportStatus,
    StaffMember,
    StaffProfile,
    StrongFoot,
    Team,
    TrainingAttendance,
    TrainingSession,
    TrainingStatus,
    TrainingType,
)
from app.models.user import User, UserRole
from app.cli.seed_staff_space import seed_staff_space
from app.services.activity import record_activity

SEED = 2026
SEASON = "2026-2027"
DEMO_TAG = "[Démo]"

TEAMS = [
    {"name": "FootPerf Démo Seniors", "category": "Senior", "competition": "Championnat régional (fictif)",
     "description": f"{DEMO_TAG} Équipe fictive générée pour la démonstration de la plateforme."},
    {"name": "FootPerf Démo U19", "category": "U19", "competition": "Championnat U19 (fictif)",
     "description": f"{DEMO_TAG} Équipe de jeunes fictive générée pour la démonstration."},
]

# (prenom, nom, poste principal, poste secondaire, numero) - noms entierement fictifs
SENIORS = [
    ("Anas", "Belkadi", "GK", None, 1), ("Hamza", "Tazi", "GK", None, 16), ("Reda", "Ouazzani", "CB", None, 4),
    ("Ilyas", "Chraibi", "CB", "DM", 5), ("Soufiane", "Lamrani", "CB", None, 15), ("Karim", "Fassi", "LB", "LW", 3),
    ("Mehdi", "Sbai", "RB", None, 2), ("Othmane", "Bennis", "DM", "CM", 6), ("Yassir", "Kettani", "CM", "AM", 8),
    ("Nabil", "Amrani", "AM", "CM", 10), ("Zakaria", "Idrissi", "LW", "ST", 11), ("Adam", "Berrada", "RW", None, 7),
    ("Ayoub", "Naciri", "ST", None, 9),
]
U19 = [
    ("Imran", "Alaoui", "GK", None, 1), ("Saad", "Bouzid", "CB", None, 4), ("Ismail", "Rami", "CB", None, 5),
    ("Taha", "Sqalli", "LB", None, 3), ("Wassim", "Hajji", "RB", None, 2), ("Younes", "Ziani", "DM", None, 6),
    ("Bilal", "Mansouri", "CM", None, 8), ("Ali", "Cherkaoui", "AM", "RW", 10), ("Amine", "Lahlou", "LW", None, 11),
    ("Rayan", "Benjelloun", "RW", "LW", 7), ("Marwane", "Filali", "ST", None, 9), ("Sami", "Kabbaj", "ST", "AM", 19),
]
NATIONALITIES = ["Maroc"] * 8 + ["Sénégal", "France", "Algérie", "Tunisie"]

STAFF = [
    ("Walid", "Regragui-Démo", StaffProfile.COACH, "Entraîneur principal : composition, tactique, planification des séances.", (0, 1)),
    ("Karim", "Haddad-Démo", StaffProfile.PHYSICAL_TRAINER, "Préparation athlétique, suivi des charges GPS et prévention.", (0,)),
    ("Leila", "Berrada-Démo", StaffProfile.PERFORMANCE_ANALYST, "Analyse vidéo, saisie et contrôle des statistiques de match.", (0, 1)),
    ("Salma", "Idrissi-Démo", StaffProfile.MEDICAL, "Suivi médical et validation du retour à la compétition.", (0, 1)),
]

OPPONENTS = ["AS Atlas (fictif)", "Olympique Rif (fictif)", "US Océan (fictif)", "Stade Sahara (fictif)",
             "CA Médina (fictif)", "Racing Oasis (fictif)", "FC Kasbah (fictif)"]
ATTACKING = {"ST": 5, "LW": 3, "RW": 3, "AM": 3, "CM": 1.5, "DM": 0.6, "LB": 0.5, "RB": 0.5, "CB": 0.5, "GK": 0.02}


PLAYER_ACCOUNTS = {
    "player@footperf.example.com": ("Nabil", "Amrani"),
    "player2@footperf.example.com": ("Rayan", "Benjelloun"),
}
# backend/.env.demo (base principale) ou backend/.env.test.demo (base de test), ignores par Git.
CREDENTIALS_FILE = BACKEND_DIR / get_settings().demo_credentials_file
PROGRAMS = {
    TrainingType.TACTICAL: "Échauffement dynamique (15 min)\nJeu de position 8 c. 8 + 3 (20 min)\nTransitions défense-attaque sur demi-terrain (25 min)\nRetour au calme et étirements (10 min)",
    TrainingType.PHYSICAL: "Activation et gammes athlétiques (15 min)\nRépétitions de sprints 6 × 30 m (15 min)\nCircuit puissance-pliométrie (20 min)\nJeu réduit à haute intensité 4 c. 4 (15 min)",
    TrainingType.TECHNICAL: "Rondos 5 c. 2 (15 min)\nCircuits de passes et contrôles orientés (20 min)\nFinition après combinaison (20 min)\nJeu libre à deux touches (15 min)",
    TrainingType.MATCH_PREP: "Activation (10 min)\nCoups de pied arrêtés offensifs et défensifs (20 min)\nMise en place tactique 11 c. 11 (25 min)\nVitesse de réaction (10 min)",
    TrainingType.RECOVERY: "Footing léger (15 min)\nMobilité et gainage (15 min)\nÉtirements guidés (15 min)",
}


def _ensure_player2_account(db) -> str | None:
    """Cree le second compte joueur de demonstration s'il n'existe pas (mot de passe dans .env.demo)."""
    email = "player2@footperf.example.com"
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        return None
    password = generate_temporary_password() + "Fp7"
    db.add(User(email=email, hashed_password=hash_password(password), role=UserRole.PLAYER,
                first_name="Rayan", last_name="Benjelloun"))
    db.flush()
    lines = CREDENTIALS_FILE.read_text(encoding="utf-8").splitlines() if CREDENTIALS_FILE.exists() else [
        "# Identifiants locaux de demonstration — ne pas versionner ni partager."
    ]
    lines = [line for line in lines if not line.startswith(("PLAYER2_EMAIL=", "PLAYER2_PASSWORD="))]
    lines += [f"PLAYER2_EMAIL={email}", f"PLAYER2_PASSWORD={password}"]
    CREDENTIALS_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return email


def _wellness_values(rng: random.Random, fatigue_bias: float) -> dict:
    fatigue = max(1, min(5, round(rng.gauss(2.4 + fatigue_bias, 0.8))))
    soreness = max(1, min(5, round(rng.gauss(2.0 + fatigue_bias * 0.8, 0.8))))
    sleep_hours = round(max(5.0, min(10.0, rng.gauss(7.6 - fatigue_bias * 0.6, 0.7))) * 4) / 4
    return {
        "sleep_hours": sleep_hours,
        "sleep_quality": max(1, min(5, round(rng.gauss(3.8 - fatigue_bias * 0.5, 0.7)))),
        "fatigue": fatigue,
        "stress": max(1, min(5, round(rng.gauss(2.2, 0.8)))),
        "mood": max(1, min(5, round(rng.gauss(3.9 - fatigue_bias * 0.3, 0.7)))),
        "soreness": soreness,
        "motivation": max(1, min(5, round(rng.gauss(4.0, 0.7)))),
    }


def _seed_player_space(db, today: date) -> dict:
    """Complements de l'espace PLAYER, idempotents (n'ajoute que ce qui manque)."""
    counts = {"accounts": 0, "wellness": 0, "heart_rate": 0, "programs": 0, "rpe": 0, "goals": 0, "notifications": 0}
    if _ensure_player2_account(db):
        counts["accounts"] = 1
    linked_ids = set(db.scalars(select(Player.user_id).where(Player.user_id.is_not(None)))) | set(
        db.scalars(select(StaffMember.user_id).where(StaffMember.user_id.is_not(None)))
    )
    linked: list[tuple[User, Player]] = []
    for email, (first, last) in PLAYER_ACCOUNTS.items():
        user = db.scalar(select(User).where(User.email == email))
        player = db.scalar(select(Player).where(Player.is_demo.is_(True), Player.first_name == first, Player.last_name == last))
        if user is None or player is None:
            continue
        if player.user_id is None and user.id not in linked_ids:
            player.user_id = user.id
            linked_ids.add(user.id)
        if player.user_id == user.id:
            linked.append((user, player))
            # Nom affiche dans l'en-tete : uniquement s'il n'a jamais ete renseigne.
            if not user.first_name and not user.last_name:
                user.first_name, user.last_name = player.first_name, player.last_name
    db.flush()

    sessions = list(db.scalars(select(TrainingSession).where(TrainingSession.is_demo.is_(True))))
    for session in sessions:
        if session.description == f"{DEMO_TAG} Séance générée automatiquement.":
            session.description = f"{DEMO_TAG} Programme fictif :\n{PROGRAMS[session.type]}"
            counts["programs"] += 1
        for row in session.attendance:
            if row.status in (AttendanceStatus.PRESENT, AttendanceStatus.LATE) and row.avg_heart_rate is None:
                rng = random.Random(f"hr-{session.starts_at.date()}-{row.player_id}")
                intensity = {Intensity.LOW: 0, Intensity.MEDIUM: 12, Intensity.HIGH: 24}[session.intensity]
                row.avg_heart_rate = rng.randint(128, 140) + intensity
                row.max_heart_rate = min(205, row.avg_heart_rate + rng.randint(25, 40))
                counts["heart_rate"] += 1

    # Bien-etre : 30 derniers jours (hors aujourd'hui, laisse au joueur), une fatigue plus elevee
    # le lendemain des seances intenses pour des courbes coherentes.
    intense_days = {s.starts_at.date() + timedelta(days=1) for s in sessions if s.intensity == Intensity.HIGH}
    players = list(db.scalars(select(Player).where(Player.is_demo.is_(True), Player.status == "active")))
    existing = set(db.execute(select(WellnessEntry.player_id, WellnessEntry.entry_date).where(
        WellnessEntry.entry_date >= today - timedelta(days=30))).all())
    for player in players:
        for offset in range(30, 0, -1):
            day = today - timedelta(days=offset)
            if (player.id, day) in existing:
                continue
            rng = random.Random(f"wellness-{player.first_name}-{player.last_name}-{day.isoformat()}")
            if rng.random() < 0.08:  # quelques jours sans reponse, comme en situation reelle
                continue
            bias = 1.1 if day in intense_days else 0.0
            values = _wellness_values(rng, bias)
            comment = rng.choice([None] * 8 + ["Bonne nuit, bien récupéré.", "Jambes lourdes après la séance.", "Un peu stressé par les examens."])
            db.add(WellnessEntry(player_id=player.id, entry_date=day, comment=comment, is_demo=True, **values))
            counts["wellness"] += 1

    for user, player in linked:
        reports = set(db.scalars(select(PlayerRpeReport.session_id).where(PlayerRpeReport.player_id == player.id)))
        for session in sessions:
            if session.team_id != player.team_id or session.id in reports or session.status != TrainingStatus.COMPLETED:
                continue
            if not today - timedelta(days=21) <= session.starts_at.date() < today - timedelta(days=1):
                continue
            row = next((a for a in session.attendance if a.player_id == player.id), None)
            if row is None or row.status not in (AttendanceStatus.PRESENT, AttendanceStatus.LATE):
                continue
            rng = random.Random(f"rpe-{session.starts_at.date()}-{player.last_name}")
            db.add(PlayerRpeReport(session_id=session.id, player_id=player.id, is_demo=True,
                                   rpe=max(1, min(10, (row.rpe or 5) + rng.choice([-1, 0, 0, 1])))))
            counts["rpe"] += 1
        if db.scalar(select(PlayerGoal.id).where(PlayerGoal.player_id == player.id)) is None:
            goals = [
                ("Atteindre 85 % de passes réussies", GoalCategory.TECHNICAL, GoalMetric.PASS_ACCURACY, 85, 45, 45),
                ("Participer à 90 % des entraînements", GoalCategory.ATTENDANCE, GoalMetric.TRAINING_ATTENDANCE, 90, 30, 30),
                ("Dormir 8 h en moyenne", GoalCategory.WELLNESS, GoalMetric.SLEEP_HOURS, 8, 14, 16),
                ("Compléter 15 questionnaires de bien-être", GoalCategory.WELLNESS, GoalMetric.WELLNESS_STREAK, 15, 29, 10),
            ]
            for title, category, metric, target, started, remaining in goals:
                db.add(PlayerGoal(player_id=player.id, title=title, category=category, metric=metric, target_value=target,
                                  start_date=today - timedelta(days=started), deadline=today + timedelta(days=remaining), is_demo=True))
                counts["goals"] += 1
    db.flush()

    from app.services import notifications  # import local : evite un cycle au chargement

    for user, player in linked:
        counts["notifications"] += notifications.sync(db, user, player)
    return counts


def _demo_exists(db) -> bool:
    return db.scalar(select(Team.id).where(Team.is_demo.is_(True)).limit(1)) is not None


def _reset(db) -> None:
    demo_users = select(User.id).where(User.email.in_(list(PLAYER_ACCOUNTS)))
    db.execute(delete(Notification).where(Notification.user_id.in_(demo_users)))
    db.execute(delete(PlayerAbsence).where(PlayerAbsence.is_demo.is_(True)))
    db.execute(delete(Match).where(Match.is_demo.is_(True)))
    db.execute(delete(TrainingSession).where(TrainingSession.is_demo.is_(True)))
    db.execute(delete(Player).where(Player.is_demo.is_(True)))
    for member in db.scalars(select(StaffMember).where(StaffMember.is_demo.is_(True))):
        db.delete(member)
    db.execute(delete(Team).where(Team.is_demo.is_(True)))
    db.flush()


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime.combine(day, time(hour, minute), UTC)


def _match_stats(rng: random.Random, match: Match, roster: list[Player], unavailable: set) -> None:
    pool = [p for p in roster if p.id not in unavailable]
    keepers = [p for p in pool if p.primary_position == Position.GK]
    outfield = [p for p in pool if p.primary_position != Position.GK]
    starters = keepers[:1] + rng.sample(outfield, 10)
    bench = [p for p in outfield if p not in starters]
    subs = rng.sample(bench, min(3, len(bench)))
    sub_minutes = [rng.randint(15, 35) for _ in subs]

    rows: dict = {}
    for player in starters:
        rows[player.id] = {"player": player, "is_starter": True, "minutes": 90}
    for index, player in enumerate(subs):
        replaced = rng.choice([p for p in starters[1:] if rows[p.id]["minutes"] == 90])
        rows[replaced.id]["minutes"] = 90 - sub_minutes[index]
        rows[player.id] = {"player": player, "is_starter": False, "minutes": sub_minutes[index]}

    scorers = [p for p in starters + subs if p.primary_position != Position.GK]
    weights = [ATTACKING[p.primary_position.value] * rows[p.id]["minutes"] / 90 for p in scorers]
    goals = {pid: 0 for pid in rows}
    assists = {pid: 0 for pid in rows}
    for _ in range(match.goals_for or 0):
        scorer = rng.choices(scorers, weights)[0]
        goals[scorer.id] += 1
        if rng.random() < 0.75:
            helpers = [p for p in scorers if p.id != scorer.id]
            assists[rng.choice(helpers).id] += 1

    for pid, row in rows.items():
        player, minutes = row["player"], row["minutes"]
        factor = minutes / 90
        position = player.primary_position.value
        attack = ATTACKING[position]
        shots = max(goals[pid], round(rng.uniform(0, 1.2) * attack * factor))
        on_target = min(shots, goals[pid] + rng.randint(0, max(0, shots - goals[pid])))
        passes = round(rng.uniform(25, 60) * factor) if position != "GK" else round(rng.uniform(20, 35))
        accuracy = rng.uniform(0.68, 0.9)
        dribbles = round(rng.uniform(0, 1.5) * attack * factor) if position != "GK" else 0
        duels = round(rng.uniform(4, 14) * factor) if position != "GK" else rng.randint(0, 2)
        defensive = 2.5 if position in ("CB", "DM", "LB", "RB") else 1 if position != "GK" else 0
        xg = round(shots * rng.uniform(0.06, 0.18) + goals[pid] * 0.15, 2) if shots else 0.0
        match.stats.append(
            MatchPlayerStat(
                player_id=pid,
                is_starter=row["is_starter"],
                position=player.primary_position,
                minutes=minutes,
                goals=goals[pid],
                assists=assists[pid],
                shots=shots,
                shots_on_target=on_target,
                passes_attempted=passes,
                passes_completed=round(passes * accuracy),
                dribbles_attempted=dribbles,
                dribbles_completed=round(dribbles * rng.uniform(0.35, 0.7)),
                duels=duels,
                duels_won=round(duels * rng.uniform(0.35, 0.65)),
                tackles=round(rng.uniform(0, 3) * defensive * factor),
                interceptions=round(rng.uniform(0, 2.5) * defensive * factor),
                fouls=rng.choices([0, 1, 2, 3], [45, 35, 15, 5])[0],
                yellow_cards=1 if rng.random() < 0.12 else 0,
                red_cards=0,
                xg=xg,
                xa=round(assists[pid] * rng.uniform(0.2, 0.5) + rng.uniform(0, 0.15) * attack * factor, 2),
            )
        )


def _attendance(rng: random.Random, session: TrainingSession, roster: list[Player], unavailable: set) -> None:
    base_rpe = {Intensity.LOW: 3, Intensity.MEDIUM: 5, Intensity.HIGH: 7}[session.intensity]
    distance_factor = {TrainingType.RECOVERY: 0.45, TrainingType.TACTICAL: 0.8, TrainingType.TECHNICAL: 0.85,
                       TrainingType.MATCH_PREP: 0.9, TrainingType.PHYSICAL: 1.15}[session.type]
    for player in roster:
        if player.id in unavailable:
            session.attendance.append(TrainingAttendance(player_id=player.id, status=AttendanceStatus.EXCUSED))
            continue
        roll = rng.random()
        if roll < 0.05:
            session.attendance.append(TrainingAttendance(player_id=player.id, status=AttendanceStatus.ABSENT))
            continue
        status = AttendanceStatus.LATE if roll < 0.1 else AttendanceStatus.PRESENT
        minutes = session.duration_min - (rng.randint(5, 15) if status == AttendanceStatus.LATE else 0)
        keeper = player.primary_position == Position.GK
        distance = minutes / 90 * rng.uniform(4.5, 7.0) * distance_factor * (0.55 if keeper else 1)
        session.attendance.append(
            TrainingAttendance(
                player_id=player.id,
                status=status,
                minutes=minutes,
                distance_km=round(distance, 2),
                max_speed_kmh=round(rng.uniform(22, 27) if keeper else rng.uniform(26, 33.5), 1),
                sprints=0 if keeper else round(rng.uniform(4, 18) * distance_factor),
                accelerations=round(rng.uniform(10, 45) * distance_factor * (0.5 if keeper else 1)),
                rpe=max(1, min(10, base_rpe + rng.choice([-1, 0, 0, 1]))),
            )
        )


def seed(reset: bool = False) -> str:
    rng = random.Random(SEED)
    today = date.today()
    # --reset supprime des donnees : interdit sur la base principale sans autorisation explicite.
    bypass_guard = require_destructive_authorization(get_settings().database_url, "seed_demo_data --reset") if reset else False
    with SessionLocal() as db:
        if bypass_guard:
            db.execute(text("SELECT set_config(:key, :value, true)"), {"key": GUARD_SETTING, "value": GUARD_VALUE})
        if _demo_exists(db):
            if not reset:
                counts = _seed_player_space(db, today)
                staff_counts = seed_staff_space(db, today, CREDENTIALS_FILE)
                db.commit()
                return (
                    "Les donnees sportives de demonstration existent deja (non modifiees). "
                    f"Complements espace joueur ajoutes : {counts}. Complements espace staff : {staff_counts}"
                )
            _reset(db)

        teams = [Team(season=SEASON, is_demo=True, **data) for data in TEAMS]
        db.add_all(teams)
        db.flush()

        player_account = db.scalar(select(User).where(User.email == "player@footperf.example.com"))
        staff_account = db.scalar(select(User).where(User.email == "staff@footperf.example.com"))
        linked_ids = set(db.scalars(select(Player.user_id).where(Player.user_id.is_not(None)))) | set(
            db.scalars(select(StaffMember.user_id).where(StaffMember.user_id.is_not(None)))
        )

        rosters: list[list[Player]] = []
        for team, definitions, (min_age, max_age) in ((teams[0], SENIORS, (20, 33)), (teams[1], U19, (17, 18))):
            roster = []
            for first, last, primary, secondary, number in definitions:
                age_days = rng.randint(min_age * 365, max_age * 365 + 300)
                keeper = primary == "GK"
                roster.append(
                    Player(
                        team_id=team.id,
                        first_name=first,
                        last_name=last,
                        birth_date=today - timedelta(days=age_days),
                        nationality=rng.choice(NATIONALITIES),
                        jersey_number=number,
                        primary_position=Position(primary),
                        secondary_position=Position(secondary) if secondary else None,
                        strong_foot=rng.choices([StrongFoot.RIGHT, StrongFoot.LEFT, StrongFoot.BOTH], [70, 25, 5])[0],
                        height_cm=rng.randint(185, 194) if keeper else rng.randint(168, 189),
                        weight_kg=round(rng.uniform(78, 88) if keeper else rng.uniform(63, 82), 1),
                        joined_at=today - timedelta(days=rng.randint(60, 1400)),
                        sport_status=SportStatus.ACADEMY if team is teams[1] else SportStatus.PROFESSIONAL,
                        is_demo=True,
                    )
                )
            db.add_all(roster)
            rosters.append(roster)
        db.flush()
        if player_account and player_account.id not in linked_ids:
            rosters[0][9].user_id = player_account.id  # Nabil Amrani (n°10) <-> player@

        for index, (first, last, profile, duties, team_indexes) in enumerate(STAFF):
            member = StaffMember(
                first_name=first,
                last_name=last,
                email=f"{first.lower()}.{last.split('-')[0].lower()}@demo.footperf.example.com",
                phone=f"+212 600 00{index} 00{index}",
                profile=profile,
                responsibilities=duties,
                is_demo=True,
                user_id=staff_account.id if profile == StaffProfile.COACH and staff_account and staff_account.id not in linked_ids else None,
            )
            member.teams = [teams[i] for i in team_indexes]
            db.add(member)

        # Indisponibilites (aucun detail medical stocke)
        absences = [
            PlayerAbsence(player_id=rosters[0][4].id, type=AbsenceType.MEDICAL, start_date=today - timedelta(days=6),
                          end_date=today + timedelta(days=12), is_demo=True),
            PlayerAbsence(player_id=rosters[0][11].id, type=AbsenceType.SUSPENSION, start_date=today - timedelta(days=2),
                          end_date=today + timedelta(days=5), note="Suspension après exclusion (fictif)", is_demo=True),
            PlayerAbsence(player_id=rosters[1][7].id, type=AbsenceType.INTERNATIONAL, start_date=today - timedelta(days=1),
                          end_date=today + timedelta(days=8), note="Stage sélection jeunes (fictif)", is_demo=True),
            PlayerAbsence(player_id=rosters[0][6].id, type=AbsenceType.AUTHORIZED, start_date=today - timedelta(days=30),
                          end_date=today - timedelta(days=27), note="Raison familiale (fictif)", is_demo=True),
            PlayerAbsence(player_id=rosters[1][3].id, type=AbsenceType.MEDICAL, start_date=today - timedelta(days=40),
                          end_date=today - timedelta(days=20), is_demo=True),
        ]
        db.add_all(absences)
        db.flush()

        def out_on(day: date) -> set:
            """Joueurs indisponibles a une date donnee (selon les absences ci-dessus)."""
            return {
                absence.player_id for absence in absences
                if absence.start_date <= day and (absence.end_date is None or absence.end_date >= day)
            }

        # Matchs : 6 seniors (4 joues), 4 U19 (3 joues)
        plan = [(0, -45), (0, -31), (0, -17), (0, -4), (0, 6), (0, 20), (1, -38), (1, -24), (1, -10), (1, 9)]
        scores = [(2, 1), (1, 1), (0, 2), (3, 1), None, None, (2, 0), (1, 3), (2, 2), None]
        for index, ((team_index, offset), score) in enumerate(zip(plan, scores, strict=True)):
            day = today + timedelta(days=offset)
            match = Match(
                team_id=teams[team_index].id,
                opponent=OPPONENTS[index % len(OPPONENTS)],
                kickoff_at=_at(day, 15 if team_index else 18),
                venue="Stade municipal (fictif)" if index % 2 == 0 else "Complexe sportif adverse (fictif)",
                competition=teams[team_index].competition,
                season=SEASON,
                is_home=index % 2 == 0,
                status=MatchStatus.PLAYED if score else MatchStatus.SCHEDULED,
                goals_for=score[0] if score else None,
                goals_against=score[1] if score else None,
                is_demo=True,
            )
            db.add(match)
            if score:
                _match_stats(rng, match, rosters[team_index], out_on(day))

        # Entrainements : 12 seniors, 8 U19 ; passes = realises avec donnees physiques
        types = [TrainingType.TACTICAL, TrainingType.PHYSICAL, TrainingType.TECHNICAL, TrainingType.MATCH_PREP, TrainingType.RECOVERY]
        intensities = {TrainingType.TACTICAL: Intensity.MEDIUM, TrainingType.PHYSICAL: Intensity.HIGH,
                       TrainingType.TECHNICAL: Intensity.MEDIUM, TrainingType.MATCH_PREP: Intensity.MEDIUM,
                       TrainingType.RECOVERY: Intensity.LOW}
        objectives = {TrainingType.TACTICAL: "Bloc médian et transitions", TrainingType.PHYSICAL: "Puissance et répétition de sprints",
                      TrainingType.TECHNICAL: "Conservation et jeu court", TrainingType.MATCH_PREP: "Mise en place avant match",
                      TrainingType.RECOVERY: "Récupération active"}
        sessions_plan = [(0, offset) for offset in (-40, -33, -26, -20, -13, -9, -6, -3, 2, 4, 8, 11)] + [
            (1, offset) for offset in (-35, -28, -21, -14, -7, -2, 3, 7)
        ]
        for index, (team_index, offset) in enumerate(sessions_plan):
            day = today + timedelta(days=offset)
            training_type = types[index % len(types)]
            session = TrainingSession(
                team_id=teams[team_index].id,
                starts_at=_at(day, 10 if team_index == 0 else 17, 30 if index % 2 else 0),
                duration_min=rng.choice([60, 75, 90]) if training_type != TrainingType.RECOVERY else 45,
                type=training_type,
                intensity=intensities[training_type],
                objective=objectives[training_type],
                description=f"{DEMO_TAG} Séance générée automatiquement.",
                location="Centre d'entraînement (fictif)",
                status=TrainingStatus.COMPLETED if offset < 0 else TrainingStatus.PLANNED,
                is_demo=True,
            )
            db.add(session)
            if offset < 0:
                _attendance(rng, session, rosters[team_index], out_on(day))

        db.flush()
        counts = _seed_player_space(db, today)
        staff_counts = seed_staff_space(db, today, CREDENTIALS_FILE)
        record_activity(db, None, "seeded", "demo", None, "Données de démonstration générées (2 équipes, 25 joueurs)")
        db.commit()
    return f"Donnees de demonstration creees : 2 equipes, 25 joueurs, 4 staff, 10 matchs, 20 entrainements. Espace joueur : {counts}. Espace staff : {staff_counts}"


def main() -> int:
    parser = argparse.ArgumentParser(description="Donnees sportives de demonstration FootPerf AI")
    parser.add_argument("--reset", action="store_true", help="Remplace les donnees de demonstration existantes")
    args = parser.parse_args()
    try:
        print(seed(reset=args.reset))
    except UnsafeDatabaseError as exc:
        raise SystemExit(str(exc)) from None
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
