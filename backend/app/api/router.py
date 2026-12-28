"""Routeur principal : chaque module ajoute son routeur ici."""
from fastapi import APIRouter

from app.api.routes import (
    ai,
    analytics,
    assistant,
    auth,
    dashboard,
    health,
    matches,
    player,
    players,
    reports,
    staff,
    staff_space,
    teams,
    trainings,
    users,
)

api_router = APIRouter()
for module in (health, auth, dashboard, users, teams, staff, players, matches, trainings, analytics, reports, player, staff_space, ai, assistant):
    api_router.include_router(module.router)
