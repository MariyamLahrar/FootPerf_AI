"""Espace STAFF : suivi medical confidentiel, tracabilite des acces, compositions et
exercices de seance.

Migration ascendante et non destructive : creation de 3 tables et ajout de 3 colonnes
facultatives (aucune suppression, aucune modification de donnees existantes).

Revision ID: 0004_staff_space
Revises: 0003_player_space
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa

revision = "0004_staff_space"
down_revision = "0003_player_space"
branch_labels = None
depends_on = None

STATUS = ("injured", "rehab", "return_to_training", "fit")


def _enum(name: str, *values: str) -> sa.Enum:
    return sa.Enum(*values, name=name, native_enum=False, create_constraint=True, length=30)


def upgrade() -> None:
    op.add_column("matches", sa.Column("formation", sa.String(length=10), nullable=True))
    op.add_column("match_player_stats", sa.Column("lineup_slot", sa.Integer(), nullable=True))
    op.add_column("training_sessions", sa.Column("exercises", sa.JSON(), nullable=True))

    op.create_table(
        "injuries",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("player_id", sa.Uuid(), nullable=False),
        sa.Column("absence_id", sa.Uuid(), nullable=True),
        sa.Column("recorded_by", sa.Uuid(), nullable=True),
        sa.Column("injury_date", sa.Date(), nullable=False),
        sa.Column("injury_type", sa.String(length=80), nullable=False),
        sa.Column("body_area", sa.String(length=80), nullable=False),
        sa.Column("side", sa.String(length=10), nullable=True),
        sa.Column("mechanism", sa.String(length=160), nullable=True),
        sa.Column("context", _enum("injury_context", "training", "match", "other"), nullable=False),
        sa.Column("severity", _enum("injury_severity", "minor", "moderate", "severe"), nullable=False),
        sa.Column("status", _enum("injury_status", *STATUS), nullable=False),
        sa.Column("expected_return_date", sa.Date(), nullable=True),
        sa.Column("actual_return_date", sa.Date(), nullable=True),
        sa.Column("confidential_notes", sa.Text(), nullable=True),
        sa.Column("is_demo", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["absence_id"], ["player_absences.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["recorded_by"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_injuries_player_id"), "injuries", ["player_id"], unique=False)

    op.create_table(
        "injury_updates",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("injury_id", sa.Uuid(), nullable=False),
        sa.Column("author_id", sa.Uuid(), nullable=True),
        sa.Column("update_date", sa.Date(), nullable=False),
        sa.Column("stage", _enum("injury_update_stage", *STATUS), nullable=False),
        sa.Column("note", sa.Text(), nullable=True),
        sa.Column("return_decision", _enum("return_decision", "not_cleared", "cleared_training", "cleared_match"), nullable=True),
        sa.Column("decided_by", sa.String(length=120), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["injury_id"], ["injuries.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["author_id"], ["users.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_injury_updates_injury_id"), "injury_updates", ["injury_id"], unique=False)

    op.create_table(
        "medical_access_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("user_id", sa.Uuid(), nullable=True),
        sa.Column("action", sa.String(length=20), nullable=False),
        sa.Column("player_id", sa.Uuid(), nullable=True),
        sa.Column("injury_id", sa.Uuid(), nullable=True),
        sa.Column("detail", sa.String(length=200), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["player_id"], ["players.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["injury_id"], ["injuries.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_medical_access_logs_user_id"), "medical_access_logs", ["user_id"], unique=False)
    op.create_index(op.f("ix_medical_access_logs_created_at"), "medical_access_logs", ["created_at"], unique=False)


def downgrade() -> None:
    # Rétrogradation volontairement non fournie : elle supprimerait des données médicales.
    # Les downgrades sont de toute façon refusés sur la base principale (voir CLAUDE.md).
    raise NotImplementedError("Migration descendante non prise en charge (suppression de données).")
