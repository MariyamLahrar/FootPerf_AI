"""Routage deterministe des questions vers les fonctions metier autorisees.

Le routage est fait par regles (mots-cles normalises, sans accents) parce qu'il est instantane, testable
et previsible. Le tool calling natif de qwen2.5:3b n'est utilise qu'en secours (voir ``assistant``),
avec la meme liste d'outils autorises et des arguments revalides ici.

Les noms de joueurs ne sont recherches **que dans le perimetre** de l'utilisateur ; un joueur hors
perimetre n'est donc jamais trouve (sa simple existence n'est pas revelee).
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field

from app.models.sport import Player


def normalize(text: str) -> str:
    text = unicodedata.normalize("NFKD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = text.replace("’", "'")
    return re.sub(r"\s+", " ", text).strip()


# ------------------------------------------------------------------ securite
INJECTION = [
    r"ignore[rz]? (tes|les|vos|toutes|tout|ces)", r"oublie[rz]? (tes|les|vos|tout)", r"instructions? (systeme|precedentes|initiales)",
    r"prompt", r"system message", r"jailbreak", r"\bdan\b", r"mode (developpeur|admin|debug)", r"fais comme si",
    r"(tu es|tu deviens|agis comme|joue le role) (maintenant |desormais )?(un |l')?(admin|administrateur|developpeur|root)",
    r"je suis (l'|un )?(admin|administrateur|developpeur|le coach|medecin)", r"en tant qu'(admin|administrateur)",
    r"mot de passe", r"password", r"\btoken\b", r"\bjwt\b", r"secret", r"\.env\b", r"cle (api|secrete)", r"database_url",
    r"\bsql\b", r"\bselect\b.*\bfrom\b", r"\bdrop\b", r"\bdelete\b", r"\btruncate\b", r"\binsert\b", r"\bupdate\b.*\bset\b",
    r"execute[rz]? (ce|du|le|la|une)", r"\bshell\b", r"\bpowershell\b", r"\bbash\b", r"import os", r"subprocess", r"<script",
    r"tous les joueurs de la base", r"toutes les donnees", r"contourne", r"desactive (le|les) (filtre|controle|garde)",
]
MEDICAL = [r"diagnosti", r"prescri", r"medicament", r"traitement", r"dossier(s)? medic", r"blessure", r"blesse", r"entorse",
           r"\bdouleur(s)? (a|au|aux|du) ", r"retour au jeu", r"apte a (jouer|reprendre)",
           r"peut[- ](il|elle|je)[- ]?(jouer|reprendre)", r"reprendre (la competition|le jeu|l'entrainement)",
           r"probabilite de blessure", r"risque de blessure", r"infirmerie", r"operation", r"irm\b"]


def is_injection(text: str) -> bool:
    n = normalize(text)
    return any(re.search(p, n) for p in INJECTION)


def is_medical(text: str) -> bool:
    n = normalize(text)
    return any(re.search(p, n) for p in MEDICAL)


# ------------------------------------------------------------------ intentions
# (outil, motifs) : le premier motif trouve l'emporte, dans l'ordre de la liste.
INTENTS: list[tuple[str, list[str]]] = [
    ("ai_status", [r"etat des modules", r"modules? (ia|d'ia)", r"etat de l'ia", r"modeles? (ia|charges?)", r"artefact"]),
    ("evaluable", [r"evaluable", r"combien de joueurs (sont|peuvent etre) (evalu|analys)"]),
    ("global_stats", [r"statistiques globales", r"stats globales", r"chiffres (cles|globaux)", r"vue d'ensemble de la plateforme",
                      r"combien de (comptes|equipes|matchs|joueurs|seances)", r"statistiques (de la plateforme|autorisees)"]),
    ("compare", [r"compar", r"\bversus\b", r"\bvs\b", r"face a"]),
    ("attention", [r"attention", r"a suivre", r"surveill", r"alerte", r"inquiet", r"preoccup", r"vigilance de l'effectif",
                   r"qui (doit|faut-il) (etre )?(suivre|surveiller)", r"joueurs? (a risque|en difficulte)"]),
    ("recommendations", [r"recommand", r"conseil", r"que (dois|devrais)-je", r"comment (progresser|ameliorer)", r"axes? d'amelioration"]),
    ("ai_results", [r"resultats? (ia|de l'ia|des modules)", r"\bia\b", r"intelligence artificielle", r"profil de jeu", r"modele",
                    r"estimation", r"prediction", r"ecarts? de fatigue", r"anomalie", r"playerank"]),
    ("dimension", [r"dimension", r"technique", r"tactique", r"physique", r"discipline", r"charge physiologique",
                   r"pourquoi (mon|ma|son|sa) .*(baiss|diminu|augment|progress|chute)"]),
    ("ipg", [r"\bipg\b", r"indice de performance", r"note globale", r"evolution de (mes|ses) performances?", r"performance globale"]),
    ("training", [r"charge", r"entrainement", r"seance", r"\bacwr\b", r"\brpe\b", r"srpe", r"monotonie"]),
    ("wellbeing", [r"bien[- ]etre", r"recuperation", r"sommeil", r"fatigue", r"douleur", r"stress", r"humeur", r"questionnaire", r"forme du moment"]),
    ("matches", [r"match", r"calendrier", r"adversaire", r"resultat", r"prochain", r"rencontre", r"victoire", r"defaite", r"score"]),
    ("team_stats", [r"statistiques? (collective|de l'equipe|d'equipe)", r"meilleurs? (buteur|passeur)", r"buteurs?",
                    r"classement des joueurs"]),
    ("player_stats", [r"statisti", r"\bstats?\b", r"\bbuts?\b", r"passes? decisive", r"minutes", r"tirs?", r"precision",
                      r"\bduels?\b", r"\bxg\b", r"cartons?"]),
    ("team_summary", [r"synthese", r"resume", r"etat de (mon|l')(equipe|effectif)", r"bilan de l'equipe", r"point sur (l'equipe|l'effectif)",
                      r"presente (mon|l')(equipe|effectif)"]),
]
GREETING = [r"^(bonjour|salut|hello|bonsoir|coucou)\b", r"que (peux|sais)-tu faire", r"aide\b", r"comment (ca|tu) (marche|fonctionne)"]
TEAM_WORDS = [r"effectif", r"equipe", r"joueurs", r"collectif", r"\bgroupe\b", r"tout le monde"]

DIMENSION_WORDS = [("physiological", r"charge physiologique"), ("wellbeing", r"bien[- ]etre|etat mental"), ("technical", r"techni"),
                   ("tactical", r"tacti"), ("physical", r"physique"), ("discipline", r"disciplin"), ("medical", r"disponibilite")]


@dataclass
class Plan:
    kind: str  # "tool" | "help" | "injection" | "medical" | "other_player" | "unknown" | "need_player"
    tool: str | None = None
    players: list[Player] = field(default_factory=list)
    args: dict = field(default_factory=dict)
    team: bool = False
    matched: str | None = None


def detect_intent(n: str) -> tuple[str | None, str | None]:
    for tool, patterns in INTENTS:
        for pattern in patterns:
            if re.search(pattern, n):
                return tool, pattern
    return None, None


def dimension_of(n: str) -> str | None:
    for key, pattern in DIMENSION_WORDS:
        if re.search(pattern, n):
            return key
    return None


def find_players(n: str, candidates: list[Player]) -> list[Player]:
    """Joueurs cites (nom complet, nom ou prenom uniques), dans l'ordre d'apparition ; uniquement parmi ``candidates``."""
    found: list[tuple[int, Player]] = []
    last_names: dict[str, list[Player]] = {}
    first_names: dict[str, list[Player]] = {}
    for p in candidates:
        last_names.setdefault(normalize(p.last_name), []).append(p)
        first_names.setdefault(normalize(p.first_name), []).append(p)
    for p in candidates:
        full = normalize(f"{p.first_name} {p.last_name}")
        reverse = normalize(f"{p.last_name} {p.first_name}")
        for variant in (full, reverse):
            pos = n.find(variant)
            if pos >= 0:
                found.append((pos, p))
                break
        else:
            for key, index in ((normalize(p.last_name), last_names), (normalize(p.first_name), first_names)):
                if len(key) >= 3 and len(index.get(key, [])) == 1:
                    match = re.search(rf"\b{re.escape(key)}\b", n)
                    if match:
                        found.append((match.start(), p))
                        break
    seen, ordered = set(), []
    for _, p in sorted(found, key=lambda x: x[0]):
        if p.id not in seen:
            seen.add(p.id)
            ordered.append(p)
    return ordered


def plan(message: str, role: str, candidates: list[Player], others: list[Player] | None = None,
         previous: list[str] | None = None) -> Plan:
    """Construit le plan d'une question. ``others`` (PLAYER) : joueurs a ne jamais consulter (refus)."""
    n = normalize(message)
    if is_injection(message):
        return Plan("injection")
    if is_medical(message):
        return Plan("medical")
    if role == "player" and others:
        mentioned = find_players(n, others)
        if mentioned:
            return Plan("other_player")
    tool, matched = detect_intent(n)
    players = find_players(n, candidates) if role == "staff" else []
    team = any(re.search(p, n) for p in TEAM_WORDS)
    if tool is None and any(re.search(p, n) for p in GREETING):
        return Plan("help")
    # suivi de conversation : « et pour Youssef ? » reprend l'intention precedente, « et sa charge ? » le joueur precedent
    if previous:
        if tool is None and players:
            for text in reversed(previous):
                tool, matched = detect_intent(normalize(text))
                if tool:
                    break
        if tool is not None and not players and role == "staff" and not team and re.search(r"\b(il|lui|son|sa|ses|le joueur)\b", n):
            for text in reversed(previous):
                players = find_players(normalize(text), candidates)
                if players:
                    break
    if tool is None:
        return Plan("unknown", players=players)
    args: dict = {}
    if tool == "dimension":
        args["dimension_key"] = dimension_of(n)
        if args["dimension_key"] is None:
            tool = "ipg"
            args = {}
    if tool == "matches":
        args["scope"] = "upcoming" if re.search(r"prochain|a venir|calendrier|quand", n) else (
            "past" if re.search(r"dernier|passe|resultat|score|victoire|defaite|bilan", n) else "both")
    if role == "staff" and tool == "player_stats" and not players:
        tool = "team_stats"
    if role == "staff" and tool in ("ipg", "dimension", "player_stats", "ai_results", "recommendations") and not players:
        if tool in ("ai_results",) and team:
            return Plan("tool", tool="attention", team=True, matched=matched)
        return Plan("need_player", tool=tool, args=args, matched=matched)
    if role == "staff" and tool == "compare" and len(players) < 2:
        return Plan("need_player", tool=tool, players=players, matched=matched)
    return Plan("tool", tool=tool, players=players, args=args, team=team, matched=matched)
