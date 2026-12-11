"""Cree les comptes de demonstration et conserve leurs mots de passe localement."""
import secrets
from pathlib import Path

from sqlalchemy import select

from app.auth.security import hash_password
from app.core.config import BACKEND_DIR, get_settings
from app.core.database import SessionLocal
from app.models.user import User, UserRole

DEMO_ACCOUNTS = {
    UserRole.ADMIN: "admin@footperf.example.com",
    UserRole.STAFF: "staff@footperf.example.com",
    UserRole.PLAYER: "player@footperf.example.com",
}
# backend/.env.demo (base principale) ou backend/.env.test.demo (base de test), ignores par Git.
CREDENTIALS_FILE = BACKEND_DIR / get_settings().demo_credentials_file


def main() -> int:
    if CREDENTIALS_FILE.exists():
        raise SystemExit(
            f"backend/{CREDENTIALS_FILE.name} existe deja; les identifiants precedents sont preserves."
        )

    with SessionLocal() as db:
        existing_emails = set(
            db.scalars(
                select(User.email).where(User.email.in_(DEMO_ACCOUNTS.values()))
            ).all()
        )
        new_accounts = {
            role: email for role, email in DEMO_ACCOUNTS.items() if email not in existing_emails
        }
        if not new_accounts:
            print("Les trois comptes de demonstration existent deja; aucun mot de passe n'a change.")
            return 0

        passwords = {role: secrets.token_urlsafe(24) for role in new_accounts}
        db.add_all(
            [
                User(email=email, hashed_password=hash_password(passwords[role]), role=role)
                for role, email in new_accounts.items()
            ]
        )
        db.commit()

    credential_lines = [
        "# Identifiants locaux de demonstration — ne pas versionner ni partager.",
        "# Supprimer ce fichier apres avoir copie les acces dans un gestionnaire securise.",
    ]
    for role, email in new_accounts.items():
        prefix = role.value.upper()
        credential_lines.extend(
            [f"{prefix}_EMAIL={email}", f"{prefix}_PASSWORD={passwords[role]}"]
        )
    CREDENTIALS_FILE.write_text("\n".join(credential_lines) + "\n", encoding="utf-8")
    print(f"{len(new_accounts)} compte(s) cree(s).")
    print(f"Les mots de passe aleatoires sont enregistres dans backend/{CREDENTIALS_FILE.name}, ignore par Git.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
