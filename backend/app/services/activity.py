"""Journalisation des operations d'administration."""
from sqlalchemy.orm import Session

from app.models.sport import ActivityLog
from app.models.user import User


def record_activity(
    db: Session,
    actor: User | None,
    action: str,
    entity_type: str,
    entity_id: object | None,
    summary: str,
) -> None:
    """Ajoute une entree au journal ; elle est validee avec la transaction courante."""
    db.add(
        ActivityLog(
            actor_id=actor.id if actor else None,
            action=action,
            entity_type=entity_type,
            entity_id=str(entity_id) if entity_id is not None else None,
            summary=summary[:255],
        )
    )
