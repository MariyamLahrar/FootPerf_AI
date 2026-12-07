"""Creation interactive d'un compte, sans exposer de route d'inscription publique."""
import argparse
from getpass import getpass

from pydantic import ValidationError
from sqlalchemy import select

from app.auth.security import hash_password
from app.core.database import SessionLocal
from app.models.user import User, UserRole
from app.schemas.auth import LoginRequest


def main() -> int:
    parser = argparse.ArgumentParser(description="Creer un compte FootPerf AI")
    parser.add_argument("--role", choices=[role.value for role in UserRole], required=True)
    args = parser.parse_args()

    email = input("Adresse e-mail : ")
    password = getpass("Mot de passe (8 caracteres minimum) : ")
    confirmation = getpass("Confirmer le mot de passe : ")
    if password != confirmation:
        parser.error("Les mots de passe ne correspondent pas")
    try:
        credentials = LoginRequest(email=email, password=password)
    except ValidationError as exc:
        parser.error(str(exc))

    with SessionLocal() as db:
        existing_user = db.scalar(
            select(User.id).where(User.email == str(credentials.email))
        )
        if existing_user is not None:
            parser.error("Un compte existe deja pour cette adresse e-mail")
        db.add(
            User(
                email=str(credentials.email),
                hashed_password=hash_password(credentials.password),
                role=UserRole(args.role),
            )
        )
        db.commit()

    print(f"Compte {credentials.email} cree avec le role {args.role}.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
