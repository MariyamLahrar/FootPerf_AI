"""Espace PLAYER : questionnaires de bien-etre, RPE declares, objectifs personnels,
notifications, frequence cardiaque des seances.

Revision ID: 0003_player_space
Revises: 0002_admin_domain
Create Date: 2026-12-11
"""
from alembic import op
import sqlalchemy as sa

revision = "0003_player_space"
down_revision = "0002_admin_domain"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('notifications',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('user_id', sa.Uuid(), nullable=False),
    sa.Column('kind', sa.String(length=30), nullable=False),
    sa.Column('title', sa.String(length=140), nullable=False),
    sa.Column('body', sa.String(length=300), nullable=True),
    sa.Column('link', sa.String(length=200), nullable=True),
    sa.Column('dedup_key', sa.String(length=120), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('read_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('user_id', 'dedup_key', name='uq_notification_user_key')
    )
    op.create_index(op.f('ix_notifications_user_id'), 'notifications', ['user_id'], unique=False)
    op.create_table('player_goals',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('player_id', sa.Uuid(), nullable=False),
    sa.Column('title', sa.String(length=120), nullable=False),
    sa.Column('category', sa.Enum('technical', 'physical', 'attendance', 'wellness', 'other', name='goal_category', native_enum=False, create_constraint=True, length=30), nullable=False),
    sa.Column('metric', sa.Enum('pass_accuracy', 'goals', 'assists', 'minutes', 'training_attendance', 'sleep_hours', 'wellness_score', 'wellness_streak', 'manual', name='goal_metric', native_enum=False, create_constraint=True, length=30), nullable=False),
    sa.Column('target_value', sa.Float(), nullable=False),
    sa.Column('manual_value', sa.Float(), nullable=True),
    sa.Column('start_date', sa.Date(), nullable=False),
    sa.Column('deadline', sa.Date(), nullable=False),
    sa.Column('status', sa.Enum('active', 'achieved', 'archived', name='goal_status', native_enum=False, create_constraint=True, length=30), nullable=False),
    sa.Column('achieved_at', sa.DateTime(timezone=True), nullable=True),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.ForeignKeyConstraint(['player_id'], ['players.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_player_goals_player_id'), 'player_goals', ['player_id'], unique=False)
    op.create_table('player_rpe_reports',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('session_id', sa.Uuid(), nullable=False),
    sa.Column('player_id', sa.Uuid(), nullable=False),
    sa.Column('rpe', sa.Integer(), nullable=False),
    sa.Column('comment', sa.String(length=300), nullable=True),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('rpe BETWEEN 1 AND 10', name='ck_rpe_report_range'),
    sa.ForeignKeyConstraint(['player_id'], ['players.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['session_id'], ['training_sessions.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('session_id', 'player_id', name='uq_rpe_report_session_player')
    )
    op.create_index(op.f('ix_player_rpe_reports_player_id'), 'player_rpe_reports', ['player_id'], unique=False)
    op.create_index(op.f('ix_player_rpe_reports_session_id'), 'player_rpe_reports', ['session_id'], unique=False)
    op.create_table('wellness_entries',
    sa.Column('id', sa.Uuid(), nullable=False),
    sa.Column('player_id', sa.Uuid(), nullable=False),
    sa.Column('entry_date', sa.Date(), nullable=False),
    sa.Column('sleep_hours', sa.Float(), nullable=False),
    sa.Column('sleep_quality', sa.Integer(), nullable=False),
    sa.Column('fatigue', sa.Integer(), nullable=False),
    sa.Column('stress', sa.Integer(), nullable=False),
    sa.Column('mood', sa.Integer(), nullable=False),
    sa.Column('soreness', sa.Integer(), nullable=False),
    sa.Column('motivation', sa.Integer(), nullable=False),
    sa.Column('comment', sa.String(length=500), nullable=True),
    sa.Column('is_demo', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
    sa.CheckConstraint('sleep_hours >= 0 AND sleep_hours <= 14', name='ck_wellness_sleep_hours'),
    sa.CheckConstraint('sleep_quality BETWEEN 1 AND 5 AND fatigue BETWEEN 1 AND 5 AND stress BETWEEN 1 AND 5 AND mood BETWEEN 1 AND 5 AND soreness BETWEEN 1 AND 5 AND motivation BETWEEN 1 AND 5', name='ck_wellness_scales'),
    sa.ForeignKeyConstraint(['player_id'], ['players.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('player_id', 'entry_date', name='uq_wellness_player_day')
    )
    op.create_index(op.f('ix_wellness_entries_entry_date'), 'wellness_entries', ['entry_date'], unique=False)
    op.create_index(op.f('ix_wellness_entries_player_id'), 'wellness_entries', ['player_id'], unique=False)
    op.add_column('training_attendance', sa.Column('avg_heart_rate', sa.Integer(), nullable=True))
    op.add_column('training_attendance', sa.Column('max_heart_rate', sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column('training_attendance', 'max_heart_rate')
    op.drop_column('training_attendance', 'avg_heart_rate')
    op.drop_index(op.f('ix_wellness_entries_player_id'), table_name='wellness_entries')
    op.drop_index(op.f('ix_wellness_entries_entry_date'), table_name='wellness_entries')
    op.drop_table('wellness_entries')
    op.drop_index(op.f('ix_player_rpe_reports_session_id'), table_name='player_rpe_reports')
    op.drop_index(op.f('ix_player_rpe_reports_player_id'), table_name='player_rpe_reports')
    op.drop_table('player_rpe_reports')
    op.drop_index(op.f('ix_player_goals_player_id'), table_name='player_goals')
    op.drop_table('player_goals')
    op.drop_index(op.f('ix_notifications_user_id'), table_name='notifications')
    op.drop_table('notifications')
