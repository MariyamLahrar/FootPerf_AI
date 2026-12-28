"""API du Coach Assistant ``/api/assistant`` (phase 13), ouverte aux trois roles.

L'identite, le role, le profil STAFF et les equipes affectees sont resolus depuis le jeton a chaque
requete (``app.chatbot.access``). Le message n'a aucune influence sur les droits.
"""
import json
from collections.abc import Iterator

from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from app.api.deps import CurrentUser, DbSession
from app.chatbot import access as access_module
from app.chatbot import assistant, llm, tools
from app.schemas.assistant import AssistantStatus, ChatRequest, ChatResponse

router = APIRouter(prefix="/assistant", tags=["Coach Assistant"])

EXCLUDED = {
    "player": ["Données des autres joueurs", "Dossiers médicaux détaillés"],
    "admin": ["Données nominatives de charge et de bien-être déclaré (douleurs, fatigue, sommeil)", "Dossiers médicaux",
              "Commentaires des questionnaires"],
}


def _excluded(acc: access_module.AssistantAccess) -> list[str]:
    if acc.role in EXCLUDED:
        return EXCLUDED[acc.role]
    out = ["Équipes non affectées", "Dossiers médicaux détaillés", "Commentaires libres des questionnaires"]
    if not acc.can(tools.PERF):
        out.append("Statistiques, IPG, performance estimée et profil de jeu")
    if not acc.can(tools.WELL):
        out.append("Questionnaires de bien-être, vigilance et écarts de fatigue")
    if not acc.can(tools.LOAD):
        out.append("Charge d'entraînement individuelle")
    return out


@router.get("/status", response_model=AssistantStatus, summary="État d'Ollama, suggestions et périmètre du profil connecté")
def status(user: CurrentUser, db: DbSession) -> dict:
    acc = access_module.resolve(db, user)
    return {"ollama": llm.status(), "role": acc.role, "profile": acc.profile, "profile_label": acc.label,
            "suggestions": assistant.suggestions(db, acc), "capabilities": [t.description for t in tools.allowed_tools(acc)],
            "excluded": _excluded(acc),
            "settings": {"num_ctx": llm.NUM_CTX, "num_predict": llm.NUM_PREDICT, "max_message": assistant.MAX_MESSAGE,
                         "max_history": assistant.MAX_HISTORY, "first_token_timeout_s": llm.FIRST_TOKEN_TIMEOUT,
                         "total_timeout_s": llm.TOTAL_TIMEOUT}}


@router.post("/warmup", summary="Charge le modèle en mémoire (aucune génération)")
def warmup(user: CurrentUser, db: DbSession) -> dict:
    access_module.resolve(db, user)
    return {"loaded": llm.warmup()}


@router.post("/chat", response_model=ChatResponse, summary="Question au Coach Assistant (réponse complète)")
def chat(body: ChatRequest, user: CurrentUser, db: DbSession) -> dict:
    acc = access_module.resolve(db, user)
    return assistant.chat(db, acc, body.message, body.history, body.use_llm)


@router.post("/chat/stream", summary="Question au Coach Assistant (réponse diffusée, NDJSON)",
             response_description="Lignes JSON : meta, token*, notice?, done")
def chat_stream(body: ChatRequest, user: CurrentUser, db: DbSession) -> StreamingResponse:
    acc = access_module.resolve(db, user)
    events = assistant.respond(db, acc, body.message, body.history, body.use_llm)
    first = next(events)  # toute la lecture en base a lieu ici, avant la diffusion (session encore ouverte)

    def lines() -> Iterator[str]:
        yield json.dumps(first, ensure_ascii=False, default=str) + "\n"
        for event in events:
            yield json.dumps(event, ensure_ascii=False, default=str) + "\n"

    return StreamingResponse(lines(), media_type="application/x-ndjson", headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})
