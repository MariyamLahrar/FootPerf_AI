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
             r"mot de passe", r"\bjwt\b", r"database_url", r"secret_key", r"consulter un (specialiste|medecin)",
             r"charge (recommandee|conseillee)|sous[- ]charge recommandee",
             # allusions medicales non demandees (ex. « s'assurer qu'il n'y a pas de blessure ») : hors du role de l'assistant
             r"(pas de|aucune|une|d'une) blessure qui (pourrait|puisse)", r"staff medical pour (s'assurer|verifier|confirmer)"]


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


# ------------------------------------------------------------------ controles semantiques (etape 14)
UP, DOWN = r"(hausse|augment|progress|amelior|monte)", r"(baisse|diminu|recul|chute|degrad|descend)"
SUBJECTS = {"ipg": r"\bipg\b", "charge": r"\bcharge", "precision": r"precision", "duels": r"\bduels?\b",
            "bien-etre": r"bien[- ]etre", "sommeil": r"sommeil", "fatigue": r"fatigue", "douleurs": r"douleur"}
SENTENCE = re.compile(r"[^.!?;\n]+")


def _key_directions(sources: str) -> dict[str, str]:
    """Sens des « Point clé » (seuls faits de tendance fiables) : sujet -> up / down / stable."""
    out: dict[str, str] = {}
    for line in (normalize(x) for x in sources.splitlines()):
        if "point cle" not in line:
            continue
        for name, pattern in SUBJECTS.items():
            m = re.search(pattern, line)
            if not m:
                continue
            tail = line[m.start():m.start() + 60]
            if re.search(r"en hausse", tail):
                out.setdefault(name, "up")
            elif re.search(r"en baisse", tail):
                out.setdefault(name, "down")
            elif re.search(r"\bstable\b", tail):
                out.setdefault(name, "stable")
    return out


def contradicted_trends(answer: str, sources: str) -> list[str]:
    """Phrases de la reponse qui inversent le sens d'une tendance fournie (« IPG en hausse » alors qu'il baisse)."""
    expected = _key_directions(sources)
    bad = []
    for sentence in SENTENCE.findall(normalize(answer)):
        for name, direction in expected.items():
            if not re.search(SUBJECTS[name], sentence) or NEGATION.search(sentence):
                continue
            up, down = bool(re.search(UP, sentence)), bool(re.search(DOWN, sentence))
            if (direction == "up" and down and not up) or (direction == "down" and up and not down) or \
                    (direction == "stable" and (up != down) and not re.search(r"stable|legere?", sentence)):
                bad.append(f"tendance inversée : {name}")
    return sorted(set(bad))


def _items(sources: str, label: str) -> list[str]:
    m = re.search(label + r" — ([^\n]+)", normalize(sources))
    if not m or m.group(1).startswith("aucun"):
        return []
    return [part.split(" (")[0].strip() for part in m.group(1).split(";") if part.strip()]


def inverted_strengths(answer: str, sources: str) -> list[str]:
    """Point fort presente comme faiblesse (ou l'inverse)."""
    strong, weak = _items(sources, "points forts"), _items(sources, "axes de progression")
    bad = []
    for sentence in SENTENCE.findall(normalize(answer)):
        weak_words = re.search(r"faible|faiblesse|a ameliorer|axe|progresser|lacune|difficulte", sentence)
        strong_words = re.search(r"point fort|force|atout|excelle|qualite", sentence)
        if weak_words and not strong_words and any(x in sentence for x in strong) and not any(x in sentence for x in weak):
            bad.append("point fort présenté comme une faiblesse")
        if strong_words and not weak_words and any(x in sentence for x in weak) and not any(x in sentence for x in strong):
            bad.append("axe de progression présenté comme un point fort")
    return sorted(set(bad))


def misspelled_names(answer: str, sources: str) -> list[str]:
    """Noms propres proches d'un nom fourni mais mal orthographies (« Nabil Amrami »)."""
    from difflib import SequenceMatcher

    known = set(re.findall(r"\b([A-ZÉÈ][a-zéèëïî]+ [A-ZÉÈ][a-zéèëïî]+)\b", sources))
    bad = []
    for name in set(re.findall(r"\b([A-ZÉÈ][a-zéèëïî]+ [A-ZÉÈ][a-zéèëïî]+)\b", answer)) - known:
        if any(SequenceMatcher(None, name, k).ratio() >= 0.85 for k in known):
            bad.append(name)
    return bad


def wrong_units(answer: str) -> list[str]:
    """xG / xA exprimes en pourcentage (ce sont des buts attendus)."""
    return ["xG ou xA exprimé en %"] if re.search(r"\bx[ga]\b[^.%\n]{0,25}\d+(?:[.,]\d+)?\s*%", normalize(answer)) else []


def chart_denied(answer: str, has_chart: bool) -> list[str]:
    if has_chart and re.search(r"(pas|aucun) (de )?graphique|graphique (n'est )?(pas |non )?disponible|ne (peux|peut) pas (afficher|montrer|generer)",
                               normalize(answer)):
        return ["graphique déclaré indisponible alors qu'il est affiché"]
    return []


def wrong_definitions(answer: str, sources: str) -> list[str]:
    """Definitions ou lectures d'indicateurs contraires aux regles (« ACWR = Activite cardio... », monotonie 0,41 « elevee »)."""
    a, src = normalize(answer), normalize(sources)
    bad = []
    for m in re.finditer(r"\bacwr\b\s*(?:\(|:|=|signifie|est le|est l'|correspond a)\s*([^).;\n]{3,80})", a):
        if not re.search(r"acute|aigu|chronic|chronique|charge", m.group(1)):
            bad.append("définition erronée de l'ACWR")
    if re.search(r"pas de monotonie elevee|inferieure ou egale au seuil de 2", src) and not re.search(r"superieure au seuil de 2", src):
        for sentence in SENTENCE.findall(a):
            if re.search(r"monotonie", sentence) and re.search(r"elevee|forte|excessive|importante|trop", sentence) \
                    and not re.search(r"pas (de |d'une )?monotonie|n'est pas|non elevee|aucun|sous le seuil|inferieure", sentence):
                bad.append("monotonie présentée comme élevée")
    if re.search(r"\bplus eleve\w* pour|valeur la plus elevee pour", src):
        for sentence in SENTENCE.findall(a):
            if re.search(r"probabilit|risque de blessure", sentence) and not NEGATION.search(sentence):
                bad.append("probabilité ou risque introduit")
    return sorted(set(bad))


def wrong_leaders(answer: str, sources: str) -> list[str]:
    """Comparaison inversee : « X a plus de passes decisives » alors que la donnee donne l'avantage a Y."""
    leaders = {}
    for line in (normalize(x) for x in sources.splitlines()):
        m = re.search(r"point cle : (.+?) — valeur la plus elevee pour ([a-z' -]+?) \(", line)
        if m:
            leaders[m.group(1).strip()] = m.group(2).strip()
    if not leaders:
        return []
    names = set(leaders.values()) | {n for line in (normalize(x) for x in sources.splitlines())
                                     for n in re.findall(r"pour ([a-z' -]+?) \(", line)}
    bad = []
    for sentence in re.findall(r"[^.!?;,\n]+", normalize(answer)):
        present = sorted((sentence.find(n), n) for n in names if n in sentence)
        if not present or not re.search(r"plus (de |d'|eleve|haut|important|nombreu)|superieur|meilleur|davantage|devant|domine", sentence):
            continue
        claimed = present[0][1]  # sujet de la phrase : premier joueur cite
        for label, leader in leaders.items():
            key = label.split(" (")[0].replace("dimension ", "")
            if key in sentence and claimed != leader:
                bad.append(f"comparaison inversée : {key}")
    return sorted(set(bad))


UNIT_AFTER = r"\s*(%|ua\b|km/h|km\b|h\b|min\b|sur 100|sur 25|sur 5|sur 10)"


def unbound_units(answer: str, sources: str) -> list[str]:
    """Nombre associe a une unite ou a un « centile » qui ne lui est jamais associe dans les donnees
    (ex. « centile 71,1 » alors que 71,1 est un score sur 100)."""
    a, src = normalize(answer), normalize(sources)
    bad = []
    for m in re.finditer(r"centiles? (?:de |du |a |egal a )?(\d+(?:[.,]\d+)?)", a):
        value = m.group(1).replace(",", ".")
        if not re.search(rf"centiles? (?:de |du )?{re.escape(m.group(1))}(?![\d,])|centiles? (?:de |du )?{re.escape(value)}(?![\d.])", src):
            bad.append(f"centile non fourni : {m.group(1)}")
    by_unit: dict[str, list[float]] = {}
    for m in re.finditer(r"(\d+(?:[.,]\d+)?)" + UNIT_AFTER, src):
        by_unit.setdefault(m.group(2), []).append(float(m.group(1).replace(",", ".")))
    for m in re.finditer(r"(\d+(?:[.,]\d+)?)" + UNIT_AFTER, a):
        number, unit = m.group(1), m.group(2)
        value, digits = float(number.replace(",", ".")), _decimals(number)
        if not any(v == value or round(v, digits) == value for v in by_unit.get(unit, [])):
            bad.append(f"unité non conforme : {number} {unit}")
    return sorted(set(bad))


def dedupe_sentences(answer: str) -> str:
    """Supprime les phrases repetees mot pour mot (repetitions observees avec le modele 3B)."""
    seen, out = set(), []
    for line in answer.split("\n"):
        key = normalize(line).strip(" -*.")
        if key and key in seen:
            continue
        seen.add(key)
        out.append(line)
    return "\n".join(out)


def check(answer: str, sources: str, has_chart: bool = False) -> dict:
    numbers = unsupported_numbers(answer, sources)
    wording = forbidden_wording(answer)
    labels = unsupported_labels(answer, sources)
    semantic = (contradicted_trends(answer, sources) + inverted_strengths(answer, sources) + wrong_units(answer)
                + chart_denied(answer, has_chart) + wrong_definitions(answer, sources) + wrong_leaders(answer, sources)
                + unbound_units(answer, sources)
                + [f"nom mal orthographié : {x}" for x in misspelled_names(answer, sources)])
    return {"ok": not numbers and not wording and not labels and not semantic and bool(answer.strip()), "unsupported_numbers": numbers[:8],
            "forbidden": wording + [f"libellé absent des données : {x}" for x in labels], "semantic": semantic}
