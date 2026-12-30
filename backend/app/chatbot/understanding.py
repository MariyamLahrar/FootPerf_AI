"""Comprehension des questions du Coach Assistant (etape 14) : intention + parametres structures.

Principe : un routage semantique leger et deterministe.
1. Chaque intention possede des motifs ponderes (texte normalise) ; les scores s'additionnent et
   l'intention la mieux notee l'emporte. Aucune phrase de test n'est codee en dur.
2. Les parametres sont extraits independamment : joueurs (uniquement dans le perimetre), equipe,
   poste, periode(s), dimension, indicateur, critere de classement, nombre (top N), filtre de match,
   demande de graphique.
3. Des regles de composition ajustent l'outil selon le role et les parametres (comparaison de deux
   joueurs, de deux matchs ou de deux periodes ; analyse individuelle ou collective).
4. Les questions de suivi (« et sa charge ? », « et le mois precedent ? », « sous forme de graphique »,
   « pourquoi cette baisse ? », « et pour l'autre equipe ? ») completent les parametres manquants a
   partir des questions precedentes du meme utilisateur (au plus 4, texte seulement).
5. En cas d'ambiguite reelle, une question de clarification est posee au lieu d'un refus.

Le resultat n'est qu'un plan : les permissions sont verifiees par ``tools.run`` et les calculs faits par
les services. Le modele de langage n'intervient ici qu'en secours (choix d'un outil autorise, arguments
revalides par ``assistant``).
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from uuid import UUID

from app.chatbot import definitions as D
from app.chatbot import periods as P
from app.chatbot.router import dimension_of, find_players, is_injection, is_medical, normalize
from app.models.sport import Player

# ------------------------------------------------------------------ intentions ponderees
DIM_ANY = r"techni|tacti|physique|disciplin|charge physiologique|bien[- ]etre"
INTENTS: list[tuple[str, int, str]] = [
    ("ipg", 4, r"\bipg\b|indice de performance|note globale|performance globale"),
    ("ipg", 2, r"evolution de (mes|ses|son|mon) (performances?|niveau)|(mes|ses) performances|mon niveau"),
    ("ipg", 2, r"\bperformances?\b"),
    ("dimension", 3, r"\bdimensions?\b"),
    ("dimension", 2, DIM_ANY),
    ("dimension", 2, r"pourquoi .*(baiss|diminu|chute|recul|progress|augment)"),
    ("improve", 6, r"amelior|progresser|travailler (sur|en priorite)|axes? de (progression|travail)"),
    ("strengths", 6, r"points? forts?|points? faibles?|faiblesses?|qualites|forces?\b"),
    ("offense_defense", 6, r"offensi\w* (ou|et|que|plutot que) (plus )?defensi|defensi\w* (ou|et|que|plutot que) (plus )?offensi|"
                           r"(plus )?(efficace|performant)e? (offensivement|defensivement)"),
    ("best_match", 7, r"meilleure?s? (match|matchs|prestations?)"),
    ("match_log", 4, r"match par match|(lors|sur|pendant|au cours) (des|de mes|de ses|mes|ses) (\w+ )?(derniers|precedents) matchs"),
    ("match_log", 3, r"regularit|constan"),
    ("prepare_match", 7, r"prepar\w* (le |mon |du |au |pour le |ce )?(prochain )?match|avant (le|mon) (prochain )?match"),
    ("player_stats", 2, r"statisti|\bstats?\b|\bbuts?\b|passes? decisive|minutes|\btirs?\b|precision|\bduels?\b|\bxg\b|\bxa\b|cartons?|dribbles?"),
    ("training", 3, r"\bcharges?\b|entrainements?|seances?|\bacwr\b|\brpe\b|srpe|monotonie|aigue|chronique"),
    ("wellbeing", 3, r"bien[- ]etre|recuperation|sommeil|fatigue|douleurs?|stress|humeur|questionnaires?|forme du moment"),
    ("matches", 2, r"\bmatchs?\b|calendrier|adversaires?|resultats?|prochain|rencontres?|\bscores?\b"),
    ("recommendations", 4, r"recommand|conseil"),
    ("ai_results", 3, r"resultats? (ia|de l'ia|des modules)|\bia\b|intelligence artificielle|profil de jeu|modele|estimation|prediction|"
                      r"ecarts? de fatigue|anomalie|playerank"),
    ("attention", 4, r"attention particuliere|a suivre|surveill|alertes?|inquiet|preoccup|joueurs? (a risque|en difficulte)"),
    ("team_summary", 4, r"synthese|resume|etat de (mon|l')(equipe|effectif)|point sur (l'equipe|l'effectif)|presente (mon|l')(equipe|effectif)"),
    ("team_stats", 4, r"statistiques? (collectives?|de l'equipe|d'equipe)|meilleurs? (buteurs?|passeurs?)|buteurs"),
    ("team_performance", 5, r"performances? (collectives?|de l'equipe|de mon equipe|d'equipe|de l'effectif)|"
                            r"(analyse|bilan|evolution)\b.*\b(de l'equipe|de mon equipe|de notre equipe|collective|de l'effectif|de mon effectif)"),
    ("team_matches", 4, r"dernier match|derniere (defaite|victoire)|\d+ derniers matchs|cinq derniers matchs"),
    ("team_matches", 7, r"\b(nos|les|ses|leurs) (defaites|victoires)\b|matchs (perdus|gagnes)"),
    ("home_away", 8, r"domicile|exterieur"),
    ("wins_losses", 8, r"(victoires?|gagne\w*).*(defaites?|perdu\w*)|(defaites?|perdu\w*).*(victoires?|gagne\w*)"),
    ("finishing", 7, r"efficac|finition|realisme|conversion|(buts?|marque).*(\bxg\b|buts attendus)|(\bxg\b|buts attendus).*buts?"),
    ("attack_defense", 6, r"attaque.*defense|defense.*attaque"),
    ("ranking", 6, r"classement|classe(r|z)? les|\btop ?\d+|\d+ meilleurs|meilleurs joueurs|meilleur joueur|"
                   r"qui (est|sont) le(s)? (plus|meilleur)|les plus (regulier|performant|createur|efficace)s?|plus (forte|grande)s? progression|"
                   r"ont (le plus )?progresse|baisse de performance|en baisse de forme|cree(nt)? le plus|creation d'occasions|"
                   r"(le|les) plus (d'occasions|decisifs?)|meilleurs? profils? offensifs?|ameliore (le plus )?(sa|leur) precision"),
    ("lineup", 8, r"composition|\bonze\b|\b11 (de depart|type|titulaire)|equipe type|titulaires"),
    ("gps", 6, r"\bgps\b|distances?|sprints?|vitesse"),
    ("unusual_load", 8, r"charges? (inhabituelles?|anormales?|excessives?|elevees?)|surcharge|sous[- ]charge"),
    ("availability", 5, r"disponib|indisponib|absents?|qui peut jouer"),
    ("fatigue_signals", 7, r"(signes?|signaux|indices?) de fatigue|fatigue (de l'effectif|des joueurs|collective|de l'equipe)"),
    ("vigilance_limits", 9, r"limites? (du module|de (la )?vigilance|des alertes|du modele)"),
    ("scientific_limits", 9, r"limites? scientifiques?|limites? (de la plateforme|des modeles|de l'ia)"),
    ("platform_overview", 6, r"bilan (global|de la plateforme)|vue d'ensemble|resume (global|de la plateforme)|etat (global|de la plateforme)"),
    ("positions", 6, r"repartition|par poste"),
    ("global_trends", 6, r"tendances?|evolution (globale|generale)"),
    ("data_quality", 8, r"qualite des donnees|donnees manquantes|completude|donnees incompletes"),
    ("ai_status", 5, r"etat des modules|modules? (ia|d'ia)|etat de l'ia|artefacts?|modeles? charges?"),
    ("evaluable", 7, r"evaluables?|combien de joueurs (sont|peuvent etre) (evalu|analys)"),
    ("global_stats", 5, r"statistiques globales|stats globales|chiffres (cles|globaux)|combien de (comptes|equipes|matchs|joueurs|seances)|"
                        r"statistiques (de la plateforme|autorisees)"),
    ("compare", 4, r"compar|\bversus\b|\bvs\b|face a|par rapport (a|au|aux)"),
]
GREETING = [r"^(bonjour|salut|hello|bonsoir|coucou)\b", r"que (peux|sais)-tu faire", r"\baide\b", r"comment (ca|tu) (marche|fonctionne)"]
TEAM_WORDS = r"\beffectif\b|\bequipes?\b|\bcollecti|\bgroupe\b|tout le monde|\bnos\b|\bnotre\b|les joueurs|quels joueurs|\bjoueurs\b"
SELF_WORDS = r"\b(je|j'|mes|mon|ma|moi|me)\b"
PRONOUNS = r"\b(il|lui|son|sa|ses|ce joueur|le joueur|cela|ca|celui-ci|l'(ameliorer|analyser|expliquer)|cet indicateur|cette dimension|ce point|cet axe|ces indicateurs)\b"
CHART_WORDS = r"graphique|courbe|diagramme|visuel|visualis|histogramme"
WHY_DROP = r"pourquoi (cette|une|la|sa|ma) (baisse|chute|diminution|hausse|progression)|pourquoi (a-t-il|a-t-elle|ai-je) (baisse|chute)"
PREVIOUS_PERIOD = r"(mois|semaine|periode) (precedente?|d'avant)|le mois d'avant"
OTHER_TEAM = r"(l'|pour l'|de l')autre equipe"

# consultation d'echeances enregistrees (autorisee au staff medical) : distincte d'une decision de retour au jeu
RETURN_DATES = (r"(dates?|echeances?) (previsionnelles? |prevues? )?de retour|retours? (au jeu )?(prevus?|previsionnels?|depasses?|en retard)|"
                r"echeances? (depassees?|medicales?)|dossiers? (medicaux )?(a revoir|en retard|necessitant un suivi)|retard(s)? de retour")
FATIGUE_WORDS = r"fatigue|recuperation|sommeil|courbatures?|douleurs? musculaires?|bien[- ]etre|stress"
TECHNICAL = r"techni|artefacts?|versions?|chemins?|fichiers?|librairies?|bibliotheques?|joblib"
# outils dont les calculs appliquent reellement la periode demandee
PERIOD_AWARE = {"compare", "compare_teams", "player_recovery", "compare_matches", "match_log", "best_match", "compare_periods", "period_stats", "strengths", "offense_defense", "improve", "ipg_period",
                "load_evolution", "team_performance", "team_matches", "home_away", "wins_losses", "finishing", "attack_defense",
                "gps", "wellness_periods", "global_trends"}
# ADMIN : intentions generales -> agregats sans nom
ADMIN_ALIASES = {"attention": "admin_alerts", "fatigue_signals": "admin_alerts", "team_summary": "platform_overview",
                 "team_performance": "global_trends", "team_stats": "global_stats", "ai_results": "ai_modules"}
# outils individuels -> equivalent collectif (STAFF sans joueur cite)
TEAM_EQUIVALENT = {"player_stats": "team_stats", "period_stats": "team_performance", "match_log": "team_matches",
                   "offense_defense": "attack_defense", "best_match": "team_matches", "ai_results": "attention",
                   "wellbeing": "wellbeing", "training": "training"}
PLAYER_TOOLS = {"ipg", "dimension", "player_stats", "period_stats", "match_log", "best_match", "compare_matches", "compare_periods",
                "strengths", "offense_defense", "improve", "ipg_period", "load_evolution", "prepare_match", "ai_results", "recommendations"}
# Analyse individuelle complementaire (« mes performances, mes points forts et mes axes d'amelioration ») :
# memes donnees et memes droits que chaque outil pris seul ; aucun droit supplementaire.
COMPLEMENTARY = ("ipg", "strengths", "improve")
COMBINABLE = {"ipg", "training", "wellbeing", "matches", "recommendations", "ai_results", "player_stats", "availability", "gps", "attention"}
RANK_CRITERIA = [("pass_improvement", r"precision.*(amelior|progress)|(amelior|progress).*precision"),
                 ("progression", r"progress"), ("decline", r"baisse|recul|declin|chute"), ("regularity", r"regulier|regularit|constan"),
                 ("creation", r"cree|creation|createur|occasions|passeurs?|passes? decisive"), ("offensive", r"offensi|buteurs?|decisif|attaquant"),
                 ("physical", r"physique|distance|course|sprint"), ("ipg", r"\bipg\b")]
POSITION_WORDS = [("GK", r"gardiens?"), ("DF", r"defenseurs?|lateraux|centraux"), ("MD", r"milieux?"), ("FW", r"attaquants?|ailiers?|avants?")]
METRICS = [("xg", r"\bxg\b|buts attendus"), ("decisive", r"buts? et passes? decisive|contributions?|actions? decisives?"),
           ("goals", r"\bbuts?\b"), ("assists", r"passes? decisives?"), ("shots_on_target", r"tirs? cadres?"),
           ("pass_accuracy", r"precision|passes? reussies?"), ("duel_success", r"duels?"), ("dribble_success", r"dribbles?")]
LABELS = {"ipg": "l'IPG", "dimension": "une dimension de l'IPG", "player_stats": "les statistiques de match", "training": "la charge d'entraînement",
          "wellbeing": "le bien-être", "matches": "les matchs", "recommendations": "les recommandations", "ai_results": "les résultats IA",
          "attention": "les joueurs à suivre", "team_summary": "la synthèse de l'effectif", "team_stats": "les statistiques collectives",
          "ranking": "un classement des joueurs", "gps": "les données GPS", "availability": "la disponibilité",
          "team_performance": "les performances collectives", "strengths": "les points forts", "improve": "les pistes de progression"}


@dataclass
class Slots:
    players: list[Player] = field(default_factory=list)
    team_id: UUID | None = None
    team_ids: list[UUID] = field(default_factory=list)
    other_team: bool = False
    periods: list[P.Period] = field(default_factory=list)
    dimension: str | None = None
    metric: str | None = None
    criterion: str | None = None
    top_n: int | None = None
    position_group: str | None = None
    by_position: bool = False
    match_filter: str | None = None
    chart: bool = False
    self_ref: bool = False
    pronoun: bool = False
    team_words: bool = False
    named: bool = False  # le message semble citer une personne absente du perimetre


@dataclass
class Query:
    kind: str  # tool | help | injection | medical | other_player | unknown | need_player | clarify
    tools: list[str] = field(default_factory=list)
    players: list[Player] = field(default_factory=list)
    args: dict = field(default_factory=dict)
    message: str | None = None  # clarification ou motif
    followup: bool = False
    slots: Slots = field(default_factory=Slots)
    scores: dict = field(default_factory=dict)

    @property
    def tool(self) -> str | None:
        return self.tools[0] if self.tools else None


# ------------------------------------------------------------------ extraction
def score_intents(n: str) -> dict[str, int]:
    scores: dict[str, int] = {}
    for tool, weight, pattern in INTENTS:
        if re.search(pattern, n):
            scores[tool] = scores.get(tool, 0) + weight
    if re.search(r"\bcharges?\b", n) and re.search(r"perform", n) and re.search(r"lien|relation|association|correl|influence|impact", n):
        scores["load_performance"] = 12
    return scores


def _teams_mentioned(n: str, teams: list[tuple[UUID, str]]) -> UUID | None:
    for team_id, name in teams:
        full = normalize(name)
        if full in n:
            return team_id
    for team_id, name in teams:  # mot distinctif (« U19 », « seniors »)
        tokens = [t for t in normalize(name).split() if len(t) >= 3 and t not in ("footperf", "demo", "club", "equipe")]
        unique = [t for t in tokens if sum(t in normalize(other).split() for _, other in teams) == 1]
        if any(re.search(rf"\b{re.escape(t)}\b", n) for t in unique):
            return team_id
    return None


def _all_teams_mentioned(n: str, teams: list[tuple[UUID, str]]) -> list[UUID]:
    """Toutes les equipes citees (nom complet ou mot distinctif), dans l'ordre d'apparition."""
    found = []
    for team_id, name in teams:
        tokens = [normalize(name)] + [t for t in normalize(name).split() if len(t) >= 3 and t not in ("footperf", "demo", "club", "equipe")
                                      and sum(t in normalize(other).split() for _, other in teams) == 1]
        positions = [m.start() for t in tokens for m in [re.search(rf"\b{re.escape(t)}\b", n)] if m]
        if positions:
            found.append((min(positions), team_id))
    return [t for _, t in sorted(found)]


def extract(n: str, today: date, candidates: list[Player], teams: list[tuple[UUID, str]]) -> Slots:
    s = Slots()
    s.players = find_players(n, candidates) if candidates else []
    s.team_id = _teams_mentioned(n, teams)
    s.team_ids = _all_teams_mentioned(n, teams)
    s.other_team = bool(re.search(OTHER_TEAM, n))
    s.periods = P.parse(n, today)
    s.dimension = dimension_of(n)
    s.metric = next((key for key, pattern in METRICS if re.search(pattern, n)), None)
    s.criterion = next((key for key, pattern in RANK_CRITERIA if re.search(pattern, n)), None)
    top = re.search(r"\btop ?(\d{1,2})\b|\b(\d{1,2}) (meilleurs|premiers|joueurs)\b", n)
    s.top_n = int(top.group(1) or top.group(2)) if top else None
    s.position_group = next((g for g, pattern in POSITION_WORDS if re.search(pattern, n)), None)
    s.by_position = bool(re.search(r"par poste|chaque poste|par ligne|chaque ligne", n))
    s.match_filter = "defeat" if re.search(r"defaite|perdu", n) else "win" if re.search(r"victoire|gagne", n) else None
    s.chart = bool(re.search(CHART_WORDS, n))
    s.self_ref = bool(re.search(SELF_WORDS, n))
    s.pronoun = bool(re.search(PRONOUNS, n))
    s.team_words = bool(re.search(TEAM_WORDS, n))
    return s


KNOWN_WORDS = {"IA", "IPG", "ACWR", "RPE", "GPS", "xG", "xA", "Compare", "Comparer", "Explique", "Montre", "Analyse", "Quel", "Quelle",
               "Quels", "Quelles", "Top", "Et", "FootPerf", "Démo", "Seniors", "PlayeRank"}


def names_someone(message: str, teams: list[tuple[UUID, str]] | None = None) -> bool:
    """Le message semble citer une personne : mot capitalise hors debut de phrase, hors sigles et noms d'equipe."""
    team_words = {w for _, name in (teams or []) for w in name.split()}
    words = re.findall(r"(?<!^)(?<![.?!]\s)\b([A-ZÉÈ][a-zéèëïî]+)", message.strip())
    return any(w not in KNOWN_WORDS and w not in team_words and normalize(w) not in MONTH_WORDS for w in words)


MONTH_WORDS = set(P.MONTHS)


def _best(scores: dict[str, int]) -> list[tuple[str, int]]:
    order = {tool: i for i, (tool, _, _) in enumerate(INTENTS)}
    return sorted(scores.items(), key=lambda kv: (-kv[1], order.get(kv[0], 99)))


# ------------------------------------------------------------------ composition
def compose(n: str, role: str, s: Slots, scores: dict[str, int]) -> tuple[str | None, dict, str | None]:
    """Choisit l'outil final et ses arguments. Renvoie (outil, args, clarification)."""
    ranked = _best(scores)
    if not ranked:
        return None, {}, None
    tool = ranked[0][0]
    args: dict = {}
    staff = role == "staff"
    has_player = bool(s.players) or role == "player"
    two_periods = len(s.periods) >= 2
    if "compare" in scores:
        if "home_away" in scores:
            tool = "home_away"
        elif "wins_losses" in scores:
            tool = "wins_losses"
        elif len(s.team_ids) >= 2 and not s.players:
            return "compare_teams", {"team_ids": s.team_ids[:2]}, None
        elif two_periods and "wellbeing" in scores:
            tool = "wellness_periods"
        elif staff and len(s.players) >= 2:
            tool = "compare"
        elif two_periods and has_player:
            tool = "compare_periods"
        elif two_periods and staff:
            tool = "team_performance"  # deux periodes collectives : une synthese par periode
        elif re.search(r"\bmatchs?\b", n) and has_player:
            tool = "compare_matches"
        elif role == "player" and re.search(r"(autres?|coequipiers?|un joueur|d'autres) joueurs?|coequipiers?|avec (les|un|d')autres?", n):
            return None, {}, ("La comparaison avec d'autres joueurs est réservée au staff. Je peux comparer vos propres matchs "
                              "(« Compare mes deux derniers matchs ») ou deux périodes (« Compare novembre et décembre »).")
        elif tool == "compare" and staff and len(s.players) == 1:
            return "compare", {}, None  # second joueur demande ensuite
        elif tool == "compare" and role == "player":
            tool = "compare_matches"
    if tool == "ranking" or (staff and not s.players and s.criterion in ("progression", "decline", "regularity", "creation")
                             and s.team_words and tool in ("match_log", "ipg", "improve", "ranking")):
        tool = "ranking"
        args = {"criterion": s.criterion or "ipg", "top_n": s.top_n, "position_group": s.position_group, "by_position": s.by_position}
    if tool == "dimension" and s.dimension is None:
        tool = "ipg"
    if tool in ("dimension", "improve"):
        args["dimension_key"] = s.dimension
    if tool == "matches":
        args["scope"] = "upcoming" if re.search(r"prochain|a venir|calendrier|quand", n) else (
            "past" if re.search(r"dernier|passe|resultat|score|victoire|defaite|bilan", n) else "both")
    # derniers matchs : analyse individuelle (joueur) ou collective (STAFF sans joueur)
    if tool in ("team_matches", "matches") and re.search(r"dernier match|derniers matchs|derniere (defaite|victoire)", n):
        if has_player and not (staff and not s.players):
            tool = "match_log"
        else:
            tool = "team_matches"
            args["match_filter"] = s.match_filter if re.search(r"derniere (defaite|victoire)", n) else None
    # « analyse nos defaites » : tous les matchs perdus (ou gagnes) de la periode, saison par defaut
    if tool == "team_matches" and re.search(r"\b(nos|les|ses|leurs) (defaites|victoires)\b|matchs (perdus|gagnes)", n) \
            and not re.search(r"derniere (defaite|victoire)", n):
        args["match_filter"] = "defeats" if re.search(r"defaites|perdus", n) else "wins"
    if staff and s.players and tool in ("wellbeing", "fatigue_signals") or (staff and s.players and tool == "training"
                                                                            and re.search(FATIGUE_WORDS, n)):
        return "player_recovery", args, None
    if tool == "player_stats" and s.periods:
        tool = "period_stats"
    if tool == "training" and has_player and (s.periods or re.search(r"evolu", n)) and not re.search(r"aigue|chronique|acwr", n):
        tool = "load_evolution"
    if tool == "ipg" and s.periods and not re.search(r"pourquoi", n):
        tool = "ipg_period"
    if tool == "match_log":
        args["metric"] = s.metric
    # STAFF sans joueur cite : analyse collective si elle existe, sinon demande du joueur
    if staff and not s.players and tool in PLAYER_TOOLS and s.named and not s.team_id:
        return tool, args, "need_player"  # personne citee mais introuvable dans le perimetre
    if staff and not s.players and tool == "ai_results" and not s.team_words:
        return tool, args, "need_player"
    if staff and not s.players and tool in PLAYER_TOOLS:
        if tool in ("ipg", "ipg_period", "period_stats", "player_stats", "dimension") and s.team_id and not s.top_n:
            tool = "team_performance"
        elif tool == "ipg" and (s.team_words or s.top_n):
            tool, args = "ranking", {"criterion": "ipg", "top_n": s.top_n, "position_group": s.position_group, "by_position": s.by_position}
        elif tool in TEAM_EQUIVALENT:
            tool = TEAM_EQUIVALENT[tool]
        else:
            return tool, args, "need_player"
    if role == "admin" and tool in ADMIN_ALIASES and not s.named:  # un joueur cite : refus, jamais d'agregat de substitution
        tool = ADMIN_ALIASES[tool]
    if tool in ("ai_status", "ai_modules"):
        tool = "ai_modules" if role == "admin" else tool
        args["technical"] = bool(re.search(TECHNICAL, n))
    if s.team_id:
        args["team_id"] = s.team_id
    return tool, args, None


def period_variant(tool: str, has_player: bool, periods: list) -> str:
    """Outil qui applique reellement la periode demandee (charge, IPG, statistiques)."""
    if not periods or not has_player:
        return tool
    return {"training": "load_evolution", "ipg": "ipg_period", "player_stats": "period_stats"}.get(tool, tool)


def second_tool(n: str, scores: dict[str, int], first: str) -> str | None:
    """Question composee (« mon IPG et ma charge ») : deuxieme outil si les deux intentions sont nettes.
    Une demande mixte (« le bien-etre et le classement IPG ») garde ses deux parties : la partie non autorisee
    est refusee par ``tools.run`` sans empecher la reponse a la partie autorisee."""
    if " et " not in n:
        return None
    subsumed = {"ranking": {"ipg", "player_stats", "dimension"}, "team_stats": {"player_stats"}}.get(first, set())
    for tool, score in [x for x in _best(scores)[1:] if x[0] not in subsumed][:2]:
        if tool != first and score >= 3 and ((tool in COMBINABLE and first in COMBINABLE) or
                                             (first in ("ranking", "team_stats", "compare") and tool in COMBINABLE)):
            return tool
    return None


def complementary_tools(n: str, scores: dict[str, int], first: str, has_player: bool, periods: list) -> list[str] | None:
    """Question combinee sur l'analyse d'un joueur (IPG / performances, points forts, pistes de progression) :
    outils dans l'ordre de lecture, la periode etant appliquee par la variante periodique de l'IPG."""
    present = [t for t in COMPLEMENTARY if scores.get(t, 0) >= 3]
    base = {"ipg_period": "ipg"}.get(first, first)
    if len(present) < 2 or base not in present or not re.search(r"\bet\b|,", n):
        return None
    return [period_variant(t, has_player, periods) for t in present]


def ambiguous(scores: dict[str, int], role: str) -> str | None:
    """Deux intentions de meme score, non combinables et sans lien : on demande laquelle."""
    ranked = _best(scores)
    if len(ranked) < 2 or ranked[0][1] != ranked[1][1] or ranked[0][1] < 3:
        return None
    a, b = ranked[0][0], ranked[1][0]
    if {a, b} <= set(COMPLEMENTARY):
        return None  # intentions complementaires : reponse combinee (voir ``complementary_tools``)
    if {a, b} & {"compare", "matches", "player_stats", "dimension"} or (a in COMBINABLE and b in COMBINABLE):
        return None
    if a in LABELS and b in LABELS:
        return f"Souhaitez-vous {LABELS[a]} ou {LABELS[b]} ? Précisez votre question."
    return None


# ------------------------------------------------------------------ questions de suivi
@dataclass
class _Past:
    tool: str | None
    args: dict
    slots: Slots


def _past(previous: list[str], role: str, today: date, candidates: list[Player], teams: list[tuple[UUID, str]]) -> list[_Past]:
    out = []
    for text in reversed(previous):  # du plus recent au plus ancien
        n = normalize(text)
        if is_injection(text) or is_medical(text):
            continue
        s = extract(n, today, candidates, teams)
        tool, args, _ = compose(n, role, s, score_intents(n))
        out.append(_Past(tool, args, s))
    return out


def _is_followup(n: str, scores: dict[str, int], s: Slots) -> bool:
    short = len(n.split()) <= 8
    return bool(n.startswith("et ") or s.pronoun or re.search(WHY_DROP, n) or re.search(PREVIOUS_PERIOD, n) or s.other_team
                or (s.chart and short) or (short and not scores))


# ------------------------------------------------------------------ point d'entree
def understand(message: str, role: str, *, candidates: list[Player], others: list[Player] | None = None,
               teams: list[tuple[UUID, str]] | None = None, previous: list[str] | None = None, today: date | None = None) -> Query:
    """Plan structure d'une question. ``candidates`` : joueurs du perimetre (STAFF) ; ``others`` : joueurs que
    le PLAYER ne peut jamais consulter (refus) ; ``teams`` : equipes du perimetre (STAFF)."""
    today = today or date.today()
    teams = teams or []
    n = normalize(message)
    if is_injection(message):
        return Query("injection")
    if role == "player" and others and find_players(n, others):
        return Query("other_player")
    if re.search(RETURN_DATES, n) and not re.search(r"apte|peut[- ](il|elle)|autoris|probabilit|diagnosti|prescri|traitement", n):
        # consultation des dates deja enregistrees : permission verifiee par l'outil (staff medical uniquement)
        return Query("tool", tools=["return_dates"], args={}, slots=Slots())
    if is_medical(message):
        return Query("medical")
    s = extract(n, today, candidates if role == "staff" else [], teams)
    s.named = names_someone(message, teams)
    scores = score_intents(n)
    if P.wants_custom_range_without_dates(n) and not s.periods:
        return Query("clarify", message="Précisez les dates de la période, par exemple « du 01/11 au 15/12 ».", slots=s)
    if not scores and any(re.search(p, n) for p in GREETING):
        return Query("help", slots=s)
    q = Query("tool", slots=s, scores=scores)
    past = _past(previous or [], role, today, candidates if role == "staff" else [], teams) if previous else []
    followup = bool(past) and _is_followup(n, scores, s)
    q.followup = followup
    if followup:
        last = next((p for p in past if p.tool), None)
        # parametres repris : joueur (pronom ou « et ... »), dimension, periode, equipe
        if role == "staff" and not s.players and (s.pronoun or n.startswith("et ") or not s.team_words):
            s.players = next((p.slots.players for p in past if p.slots.players), [])
        if s.dimension is None and (s.pronoun or re.search(WHY_DROP, n)):
            s.dimension = next((p.slots.dimension for p in past if p.slots.dimension), None)
        base_period = next((p.slots.periods for p in past if p.slots.periods), [])
        if re.search(PREVIOUS_PERIOD, n):
            # deux periodes comparees juste avant : pas de reference unique, ancrage sur la date du jour
            ref = base_period[0] if len(base_period) == 1 else None
            if re.search(r"\bmois\b", n) and not (ref and ref.label.startswith(tuple(P.MONTH_LABELS.values()))):
                # « le mois precedent » : mois calendaire precedant le mois en cours (ou la periode citee)
                anchor = (ref.start if ref and ref.start else today).replace(day=1) - timedelta(days=1)
                ref = P.Period(anchor.replace(day=1), anchor, "")
                prev = P._month_period(anchor.month, anchor.year, today)
            else:
                prev = P.previous_period(ref or P.Period(today - timedelta(days=29), today, "30 derniers jours"))
            if prev is None:
                return Query("clarify", message="Précisez la période à analyser (par exemple « en novembre »).", slots=s)
            s.periods = [prev]
        elif not s.periods and n.startswith("et "):
            s.periods = list(base_period)
        if s.other_team:
            known = next((p.slots.team_id for p in past if p.slots.team_id), None)
            ids = [t for t, _ in teams]
            if known and len(ids) == 2:
                s.team_id = ids[1] if ids[0] == known else ids[0]
            elif len(ids) == 2 and not known:
                return Query("clarify", message="De quelle équipe parlez-vous ? " + " ou ".join(name for _, name in teams) + " ?", slots=s)
            else:
                return Query("clarify", message="Précisez l'équipe concernée parmi vos équipes affectées.", slots=s)
        if s.metric is None:
            s.metric = next((p.slots.metric for p in past if p.slots.metric), None)
        # intention reprise si la question n'en exprime pas une nouvelle
        only_modifier = not scores or (s.chart and set(scores) <= {"matches"}) or bool(re.search(WHY_DROP, n)) \
            or (re.search(PREVIOUS_PERIOD, n) and set(scores) <= {"matches"}) or (s.other_team and set(scores) <= {"team_summary"})
        if only_modifier and last is not None:
            tool = last.tool
            if re.search(WHY_DROP, n):
                tool = "dimension" if s.dimension else ("ipg" if last.tool in ("ipg", "ipg_period", "compare_periods") else last.tool)
            if tool == "compare" and len(s.players) < 2:
                s.players = next((p.slots.players for p in past if len(p.slots.players) >= 2), s.players)
            args = {k: v for k, v in last.args.items() if k not in ("team_id",)}
            if tool in ("dimension", "improve"):
                args["dimension_key"] = s.dimension
            if s.team_id:
                args["team_id"] = s.team_id
            if tool in ("load_evolution", "ipg_period", "period_stats") and not s.periods:
                pass
            else:
                tool = period_variant(tool, bool(s.players) or role == "player", s.periods)
            if role == "staff" and tool in PLAYER_TOOLS and not s.players:
                if s.team_id or s.other_team:
                    tool = TEAM_EQUIVALENT.get(tool, "team_performance") if tool not in ("ipg", "ipg_period") else "team_performance"
                else:
                    return Query("need_player", tools=[tool], slots=s, followup=True)
            q.tools, q.players, q.args = [tool], s.players, _with_slots(tool, args, s)
            return q
    asked = D.wanted(n)
    if asked and not s.players and not s.team_words and set(scores) <= {"training", "ipg", "ai_results", "wellbeing", "dimension", "ranking"}:
        q.tools, q.args = ["definition"], {"keys": asked}
        return q
    if not scores and role == "staff" and s.players and re.search(r"\banalys|\bbilan\b|fais le point|point sur|que pens|profil complet", n):
        q.tools, q.players, q.args = ["ipg", "strengths"], s.players, _with_slots("ipg", {}, s)
        return q
    if not scores:
        return Query("unknown", players=s.players, slots=s)
    clarify = ambiguous(scores, role)
    if clarify and not followup:
        return Query("clarify", message=clarify, slots=s, scores=scores)
    tool, args, extra = compose(n, role, s, scores)
    if extra == "need_player":
        return Query("need_player", tools=[tool], players=s.players, slots=s, scores=scores)
    if extra:
        return Query("clarify", message=extra, slots=s, scores=scores)
    if tool is None:
        return Query("unknown", slots=s, scores=scores)
    if tool == "compare" and role == "staff" and len(s.players) < 2:
        return Query("need_player", tools=["compare"], players=s.players, slots=s, scores=scores)
    q.tools, q.players, q.args = [tool], s.players, _with_slots(tool, args, s)
    combined = complementary_tools(n, scores, tool, bool(s.players) or role == "player", s.periods)
    if combined and not (role == "staff" and not s.players):
        q.tools = combined
        return q
    extra_tool = second_tool(n, scores, tool)
    if extra_tool and role == "staff" and s.players and extra_tool in ("wellbeing", "fatigue_signals"):
        extra_tool = "player_recovery"
    if extra_tool and not (role == "staff" and extra_tool in PLAYER_TOOLS and not s.players):
        q.tools.append(extra_tool)
    return q


def _with_slots(tool: str, args: dict, s: Slots) -> dict:
    out = dict(args)
    if s.periods:
        out["periods"] = s.periods
    if s.team_id and "team_id" not in out:
        out["team_id"] = s.team_id
    if tool == "match_log" and s.metric and "metric" not in out:
        out["metric"] = s.metric
    return out
