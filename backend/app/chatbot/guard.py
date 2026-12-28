"""Controle de la reponse generee : aucun chiffre invente, aucun propos medical ni secret.

- Chaque nombre de la reponse doit figurer dans les donnees transmises au modele ou dans la question
  (egalite exacte, ou arrondi d'une valeur fournie). Sinon la reponse est remplacee par la synthese
  structuree issue des fonctions metier.
- Les formulations de diagnostic, de prescription, de probabilite de blessure ou de decision de retour au
  jeu sont refusees de la meme facon.
"""
from __future__ import annotations

import re

from app.chatbot.router import normalize

NUMBER = re.compile(r"(?<![\w.,])[-−]?\d+(?:[.,]\d+)?")
LIST_MARKER = re.compile(r"^\s*(\d+)[.)]\s", re.MULTILINE)
FORBIDDEN = [r"\bdiagnosti", r"\bprescri", r"\bmedicament", r"probabilite (de|d'une) blessure", r"risque de blessure (est|de) \d",
             r"(est|sera) apte", r"(peut|pourra) reprendre (la competition|le jeu)", r"retour au jeu (est|sera) (autorise|valide)",
             r"\b(pret|prete|apte|inapte) (pour|a) (jouer|le match|son prochain match|reprendre|la competition)", r"presume pret",
             r"mot de passe", r"\bjwt\b", r"database_url", r"secret_key"]


def _values(text: str) -> list[float]:
    out = []
    for raw in NUMBER.findall(text):
        try:
            out.append(float(raw.replace("−", "-").replace(",", ".")))
        except ValueError:
            continue
    return out


def _decimals(raw: str) -> int:
    raw = raw.replace(",", ".")
    return len(raw.split(".", 1)[1]) if "." in raw else 0


def unsupported_numbers(answer: str, sources: str) -> list[str]:
    """Nombres de la reponse absents des donnees (ni egaux, ni arrondis d'une valeur fournie)."""
    allowed = _values(sources)
    allowed_abs = {abs(v) for v in allowed}
    text = LIST_MARKER.sub(" ", answer)
    bad = []
    for raw in NUMBER.findall(text):
        try:
            value = float(raw.replace("−", "-").replace(",", "."))
        except ValueError:
            continue
        if abs(value) in allowed_abs:
            continue
        digits = _decimals(raw)
        if any(round(abs(a), digits) == abs(value) for a in allowed):
            continue
        if any(abs(a) == abs(value) * 100 or abs(a) * 100 == abs(value) for a in allowed):  # 0,62 ↔ 62 %
            continue
        bad.append(raw)
    return bad


NEGATION = re.compile(r"(aucun|aucune|pas d[e']|pas un|sans|ni|n'(est|a|y)|ne (constitue|remplace|pose|fournit|donne)|jamais|non)\b[^.;:!?]{0,30}$")


def forbidden_wording(answer: str) -> list[str]:
    """Formulations interdites, sauf si elles sont niees (« aucun diagnostic », « pas de probabilite de blessure »)."""
    n = normalize(answer)
    found = []
    for pattern in FORBIDDEN:
        for match in re.finditer(pattern, n):
            if not NEGATION.search(n[max(0, match.start() - 40):match.start()]):
                found.append(pattern)
                break
    return found


# Libelles factuels qui ne peuvent pas apparaitre dans la reponse s'ils sont absents des donnees (ex. lieu du match inverse).
LABELS = {"domicile": r"\bdomicile\b", "exterieur": r"\bexterieur\b"}


def unsupported_labels(answer: str, sources: str) -> list[str]:
    a, s = normalize(answer), normalize(sources)
    return [name for name, pattern in LABELS.items() if re.search(pattern, a) and not re.search(pattern, s)]


def check(answer: str, sources: str) -> dict:
    numbers = unsupported_numbers(answer, sources)
    wording = forbidden_wording(answer)
    labels = unsupported_labels(answer, sources)
    return {"ok": not numbers and not wording and not labels and bool(answer.strip()), "unsupported_numbers": numbers[:8],
            "forbidden": wording + [f"libellé absent des données : {x}" for x in labels]}
