"""Client Ollama local (qwen2.5:3b) dimensionne pour un portable sans GPU (i5-8350U, 16 Go).

- une seule generation a la fois (verrou global, attente bornee) ;
- contexte de 2048 tokens, reponse limitee (``num_predict``), temperature basse ;
- delais maitrises : connexion 3 s, premier token 90 s (chargement a froid), generation totale 150 s ;
- modele garde en memoire 15 min apres usage (``keep_alive``) pour eviter de le recharger a chaque question.
Aucun autre modele n'est utilise ni telecharge.
"""
from __future__ import annotations

import json
import threading
import time
from collections.abc import Iterator

import httpx

from app.core.config import get_settings

NUM_CTX = 2048
NUM_PREDICT = 260
TEMPERATURE = 0.1
KEEP_ALIVE = "15m"
CONNECT_TIMEOUT = 3.0
FIRST_TOKEN_TIMEOUT = 90.0
TOTAL_TIMEOUT = 150.0
QUEUE_TIMEOUT = 60.0

_generation = threading.BoundedSemaphore(1)


class LLMUnavailable(Exception):
    """Ollama arrete, modele absent, delai depasse ou assistant occupe."""


def _base() -> str:
    return get_settings().ollama_base_url.rstrip("/")


def model_name() -> str:
    return get_settings().ollama_model


def _options(num_predict: int = NUM_PREDICT) -> dict:
    return {"num_ctx": NUM_CTX, "num_predict": num_predict, "temperature": TEMPERATURE, "top_p": 0.9}


def status() -> dict:
    """Etat d'Ollama sans generer : service joignable, modele installe, modele charge en memoire."""
    out = {"model": model_name(), "reachable": False, "installed": False, "loaded": False, "version": None, "busy": False}
    try:
        with httpx.Client(timeout=httpx.Timeout(3.0, connect=CONNECT_TIMEOUT)) as client:
            out["version"] = client.get(f"{_base()}/api/version").json().get("version")
            out["reachable"] = True
            tags = client.get(f"{_base()}/api/tags").json().get("models", [])
            out["installed"] = any(m.get("name") == model_name() for m in tags)
            loaded = client.get(f"{_base()}/api/ps").json().get("models", [])
            out["loaded"] = any(m.get("name") == model_name() for m in loaded)
    except (httpx.HTTPError, ValueError):
        pass
    if _generation.acquire(blocking=False):
        _generation.release()
    else:
        out["busy"] = True
    return out


def warmup() -> bool:
    """Charge le modele en memoire (sans generation) ; ignore si une generation est en cours."""
    if not _generation.acquire(timeout=1):
        return False
    try:
        with httpx.Client(timeout=httpx.Timeout(FIRST_TOKEN_TIMEOUT, connect=CONNECT_TIMEOUT)) as client:
            client.post(f"{_base()}/api/generate", json={"model": model_name(), "keep_alive": KEEP_ALIVE, "options": {"num_ctx": NUM_CTX}})
        return True
    except httpx.HTTPError:
        return False
    finally:
        _generation.release()


class _Slot:
    """Acquisition du creneau unique de generation (attente bornee)."""

    def __enter__(self):
        if not _generation.acquire(timeout=QUEUE_TIMEOUT):
            raise LLMUnavailable("L'assistant traite déjà une autre question : réessayez dans un instant.")
        return self

    def __exit__(self, *exc):
        _generation.release()
        return False


def stream_chat(messages: list[dict], num_predict: int = NUM_PREDICT) -> Iterator[str]:
    """Genere la reponse token par token. Leve ``LLMUnavailable`` (avant le premier token) si Ollama ne repond pas."""
    payload = {"model": model_name(), "messages": messages, "stream": True, "keep_alive": KEEP_ALIVE, "options": _options(num_predict)}
    with _Slot():
        started = time.monotonic()
        try:
            with httpx.Client(timeout=httpx.Timeout(FIRST_TOKEN_TIMEOUT, connect=CONNECT_TIMEOUT)) as client:
                with client.stream("POST", f"{_base()}/api/chat", json=payload) as response:
                    if response.status_code != 200:
                        response.read()
                        raise LLMUnavailable(f"Ollama a répondu {response.status_code} : modèle {model_name()} indisponible.")
                    for line in response.iter_lines():
                        if not line:
                            continue
                        chunk = json.loads(line)
                        if chunk.get("error"):
                            raise LLMUnavailable(f"Erreur Ollama : {chunk['error']}")
                        text = (chunk.get("message") or {}).get("content") or ""
                        if text:
                            yield text
                        if chunk.get("done"):
                            return
                        if time.monotonic() - started > TOTAL_TIMEOUT:
                            yield "\n\n[Réponse interrompue : délai de génération dépassé.]"
                            return
        except httpx.ConnectError as error:
            raise LLMUnavailable("Ollama n'est pas démarré ou n'est pas joignable sur ce poste.") from error
        except httpx.TimeoutException as error:
            raise LLMUnavailable("Ollama n'a pas répondu dans le délai prévu.") from error
        except httpx.HTTPError as error:
            raise LLMUnavailable(f"Ollama indisponible ({type(error).__name__}).") from error


def choose_tool(question: str, tools: list[dict], system: str) -> tuple[str | None, dict]:
    """Tool calling natif (secours du routeur) : renvoie (nom d'outil, arguments) sans rien executer."""
    payload = {"model": model_name(), "stream": False, "keep_alive": KEEP_ALIVE, "tools": tools,
               "options": {**_options(96), "temperature": 0}, "messages": [{"role": "system", "content": system},
                                                                         {"role": "user", "content": question}]}
    with _Slot():
        try:
            with httpx.Client(timeout=httpx.Timeout(FIRST_TOKEN_TIMEOUT, connect=CONNECT_TIMEOUT)) as client:
                response = client.post(f"{_base()}/api/chat", json=payload)
            if response.status_code != 200:
                raise LLMUnavailable(f"Ollama a répondu {response.status_code}.")
            message = response.json().get("message") or {}
        except httpx.ConnectError as error:
            raise LLMUnavailable("Ollama n'est pas démarré ou n'est pas joignable sur ce poste.") from error
        except httpx.HTTPError as error:
            raise LLMUnavailable("Ollama n'a pas répondu dans le délai prévu.") from error
    calls = message.get("tool_calls") or []
    if not calls:
        return None, {}
    fn = calls[0].get("function") or {}
    args = fn.get("arguments") if isinstance(fn.get("arguments"), dict) else {}
    return fn.get("name"), args
