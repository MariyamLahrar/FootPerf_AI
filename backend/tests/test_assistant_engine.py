"""Coach Assistant (etape 14) : periodes, comprehension (intention + parametres), questions de suivi,
analyses deterministes et permissions par role.

Les tests unitaires n'utilisent aucune base ; les tests d'API utilisent la fixture ``ai_world`` (schema isole
de footperf_ai_test) et ``use_llm=False`` : ils verifient les donnees, pas la redaction du modele.
"""
from datetime import date, timedelta
from uuid import uuid4

from app.chatbot import periods as P
from app.chatbot import understanding as U
from app.chatbot.router import normalize
from app.models.sport import Player, Position
from tests.test_ai import ai_world  # noqa: F401
from tests.test_assistant import captured, chat  # noqa: F401
from tests.test_staff_space import staff_world  # noqa: F401

TODAY = date(2026, 12, 29)


def _p(first, last, pos=Position.CM):
    return Player(id=uuid4(), first_name=first, last_name=last, primary_position=pos)


NABIL, RAYAN = _p("Nabil", "Amrani"), _p("Rayan", "Benjelloun", Position.ST)
TEAMS = [(uuid4(), "FootPerf Démo Seniors"), (uuid4(), "FootPerf Démo U19")]


def ask(text, role="staff", previous=None, others=None):
    return U.understand(text, role, candidates=[NABIL, RAYAN] if role == "staff" else [], others=others,
                        teams=TEAMS if role == "staff" else [], previous=previous, today=TODAY)


# ------------------------------------------------------------------ periodes
def test_periods_are_parsed_and_never_silently_replaced():
    one = lambda text: P.parse(normalize(text), TODAY)  # noqa: E731
    assert one("sur les 3 derniers mois")[0].start == date(2026, 9, 30)  # bornes incluses
    assert one("depuis le début de la saison")[0].start == date(2026, 7, 1)
    assert one("aujourd'hui")[0].start == one("aujourd'hui")[0].end == TODAY
    assert one("les 2 derniers matchs")[0].last_matches == 2
    assert one("le dernier match")[0].last_matches == 1
    two = one("compare novembre et décembre")
    assert [(p.start, p.end) for p in two] == [(date(2026, 11, 1), date(2026, 11, 30)), (date(2026, 12, 1), TODAY)]  # mois en cours borne a aujourd'hui
    custom = one("du 01/11 au 15/12")[0]
    assert (custom.start, custom.end) == (date(2026, 11, 1), date(2026, 12, 15))
    assert one("quel est mon niveau") == []  # aucune periode inventee
    assert P.previous_period(two[1]).start == date(2026, 11, 1)
    note = P.coverage_note(one("sur les 3 derniers mois")[0], date(2026, 11, 14), TODAY)
    assert "14/11/2026" in note and "3 derniers mois" in note  # periode demandee et periode reellement couverte


# ------------------------------------------------------------------ comprehension
def test_player_personal_comparisons_are_allowed():
    q = ask("Compare mes performances lors des deux derniers matchs", role="player")
    assert q.kind == "tool" and q.tools == ["compare_matches"]
    q = ask("Compare novembre et décembre", role="player")
    assert q.tools == ["compare_periods"] and len(q.args["periods"]) == 2
    q = ask("Compare-moi avec les autres joueurs", role="player")
    assert q.kind == "clarify" and "réservée au staff" in q.message and "vos propres matchs" in q.message
    q = ask("Compare-moi avec Rayan Benjelloun", role="player", others=[RAYAN])
    assert q.kind == "other_player"


def test_intents_and_parameters_are_extracted():
    q = ask("Compare Nabil Amrani et Rayan Benjelloun")
    assert q.tools == ["compare"] and q.players == [NABIL, RAYAN]
    q = ask("Donne-moi le top 5 IPG")
    assert q.tools == ["ranking"] and q.args["criterion"] == "ipg" and q.args["top_n"] == 5
    assert ask("Quels joueurs ont le plus progressé ?").args["criterion"] == "progression"
    assert ask("Quels sont les joueurs les plus réguliers ?").args["criterion"] == "regularity"
    assert ask("Qui crée le plus d'occasions ?").args["criterion"] == "creation"
    assert ask("Meilleurs joueurs par poste").args["by_position"] is True
    assert ask("Comparer domicile et extérieur").tools == ["home_away"]
    assert ask("Compare les matchs gagnés et les matchs perdus").tools == ["wins_losses"]
    assert ask("Compare nos buts et nos xG").tools == ["finishing"]
    q = ask("Analyse notre dernière défaite")
    assert q.tools == ["team_matches"] and q.args["match_filter"] == "defeat"
    q = ask("Analyse les performances de FootPerf Démo Seniors sur les 3 derniers mois")
    assert q.tools == ["team_performance"] and q.args["team_id"] == TEAMS[0][0] and q.args["periods"][0].label == "3 derniers mois"
    q = ask("Évolution de la charge de Nabil Amrani sur 3 mois")
    assert q.tools == ["load_evolution"] and q.players == [NABIL]
    assert ask("Y a-t-il un lien entre la charge et la performance ?").tools == ["load_performance"]
    assert ask("Propose une composition indicative").tools == ["lineup"]
    q = ask("Montre mon IPG et ma charge", role="player")
    assert q.tools == ["ipg", "training"]  # question composee : deux analyses
    assert ask("Analyse ma performance sur une période personnalisée", role="player").kind == "clarify"


def test_staff_question_naming_an_unknown_person_asks_for_the_player():
    q = ask("Explique les résultats IA de Inconnu Total")
    assert q.kind == "need_player"
    q = ask("Explique les résultats IA de Nadia Joueuse", role="admin")
    assert q.tools == ["ai_results"]  # jamais remplace par un agregat : refuse ensuite par les permissions


def test_followups_reuse_player_dimension_period_and_team():
    history = ["Analyse la dimension technique de Nabil Amrani"]
    q = ask("Comment puis-je l'améliorer ?", previous=history)
    assert q.tools == ["improve"] and q.args["dimension_key"] == "technical" and q.players == [NABIL]
    history.append("Comment puis-je l'améliorer ?")
    q = ask("Et sa charge d'entraînement ?", previous=history)
    assert q.tools == ["training"] and q.players == [NABIL]
    history.append("Et sa charge d'entraînement ?")
    q = ask("Montre-moi cela sous forme de graphique", previous=history)
    assert q.tools == ["training"] and q.followup
    history.append("Montre-moi cela sous forme de graphique")
    q = ask("Et le mois précédent ?", previous=history)
    assert q.tools == ["load_evolution"] and q.args["periods"][0].start == date(2026, 11, 1)
    q = ask("Et pour l'autre équipe ?", previous=["Analyse les performances de FootPerf Démo Seniors"])
    assert q.tools == ["team_performance"] and q.args["team_id"] == TEAMS[1][0]
    q = ask("Et pour l'autre équipe ?", previous=["Analyse les performances collectives"])
    assert q.kind == "clarify" and "Seniors" in q.message  # equipe de reference inconnue : on demande
    q = ask("Comment puis-je l'améliorer ?", role="player", previous=["Analyse ma dimension technique"])
    assert q.tools == ["improve"] and q.args["dimension_key"] == "technical"


def test_consecutive_windows_defeats_and_limits_found_by_the_real_campaign():
    # « 3 derniers mois avec les 3 mois precedents » : deux fenetres consecutives (et non les derniers matchs)
    q = ask("Compare mes 3 derniers mois avec les 3 mois précédents", role="player")
    assert q.tools == ["compare_periods"]
    before, current = q.args["periods"]
    assert (current.start, current.end) == (date(2026, 9, 30), TODAY) and before.end == date(2026, 9, 29)
    assert before.label.startswith("3 mois précédents")
    # suivi apres deux periodes : mois calendaire precedent, ancre sur la date du jour
    q = ask("Et le mois précédent ?", role="player", previous=["Compare mes 3 derniers mois avec les 3 mois précédents"])
    assert q.tools == ["compare_periods"] and q.args["periods"][0].start == date(2026, 11, 1)
    q = ask("Analyse nos défaites")
    assert q.tools == ["team_matches"] and q.args["match_filter"] == "defeats"
    assert ask("Analyse notre dernière défaite").args["match_filter"] == "defeat"
    assert ask("Quelles sont les limites de vigilance ?").tools == ["vigilance_limits"]


# ------------------------------------------------------------------ API : donnees, permissions, prudence
def test_player_self_comparison_is_answered(api, ai_world, captured):
    body = chat(api, ai_world, "player", "Compare mes performances lors des deux derniers matchs")
    assert body["tool"] == "compare_matches" and body["results"][0]["status"] == "ok"
    assert "réservée au staff" not in body["answer"] and body["results"][0]["table"]["rows"]
    body = chat(api, ai_world, "player", "Quel a été mon meilleur match ?")
    assert "Critère de classement" in body["answer"]
    body = chat(api, ai_world, "player", "Quel est le classement de l'équipe ?")
    assert body["results"][0]["status"] == "forbidden" and "réservés au staff" in body["answer"]


def test_advice_never_increases_load_when_recovery_signals_are_high(api, ai_world):
    """Douleurs 4/5 et fatigue 5/5 declarees aujourd'hui : evaluation par le staff d'abord, jamais plus de charge."""
    body = chat(api, ai_world, "player", "Comment puis-je améliorer ma dimension physique ?")
    assert body["tool"] == "improve"
    assert "Aucune augmentation de charge" in body["answer"] and "douleurs musculaires déclarées élevées" in body["answer"]
    assert "intensif" not in body["answer"].lower()


def test_requested_period_is_applied_or_explicitly_not_applicable(api, ai_world):
    body = chat(api, ai_world, "player", "Quelle est ma charge sur les 3 derniers mois ?")
    assert body["tool"] == "load_evolution" and "3 derniers mois" in body["answer"]
    body = chat(api, ai_world, "player", "Quelles sont mes recommandations sur les 3 derniers mois ?")
    assert "non applicable" in body["answer"]  # jamais une fenetre par defaut silencieuse


def test_rankings_and_team_analyses_respect_scope_and_profile(api, ai_world):
    body = chat(api, ai_world, "physical", "Top 5 IPG")
    assert body["tool"] == "ranking" and "Rival" not in body["answer"]  # equipe B non affectee
    assert "Critère" in body["answer"]
    body = chat(api, ai_world, "analyst", "Quels signes de fatigue dans l'effectif ?")
    assert body["results"][0]["status"] == "forbidden"
    body = chat(api, ai_world, "medical", "Propose une composition indicative")
    assert body["results"][0]["status"] == "forbidden"
    body = chat(api, ai_world, "coach", "Propose une composition indicative")
    assert body["tool"] == "lineup" and "indicative" in body["answer"]


def test_admin_receives_only_anonymous_aggregates(api, ai_world):
    for question in ("Quelles alertes globales ?", "Fais un bilan global de la plateforme", "Qualité des données",
                     "Explique les résultats IA de Nadia Joueuse", "Quelles sont les douleurs musculaires de Nadia Joueuse ?"):
        body = chat(api, ai_world, "admin", question)
        assert "Nadia" not in body["answer"] and "Douleurs" not in body["answer"], question
    body = chat(api, ai_world, "admin", "Quelles alertes globales ?")
    assert body["tool"] == "admin_alerts"


# ------------------------------------------------------------------ coherence texte / donnees (controles semantiques)
def test_guard_rejects_semantic_contradictions():
    from app.chatbot import guard

    src = ("- Point clé : IPG en baisse, de 75,8 à 62,1 sur 100\n"
           "- Point clé : points forts — Précision des passes (85 %, centile 80) [Technique]\n"
           "- Point clé : axes de progression — Tirs par 90 min (0,5, centile 20) [Technique]\n- Joueur : Nabil Amrani")
    assert guard.check("Votre IPG est en baisse, de 75,8 à 62,1.", src)["ok"]
    assert "tendance inversée : ipg" in guard.check("Votre IPG est en hausse : 62,1.", src)["semantic"]
    assert guard.check("Votre point faible est la précision des passes.", src)["semantic"]
    assert guard.check("Nabil Amrami a un IPG de 62,1.", src)["semantic"]
    assert guard.check("Le graphique n'est pas disponible.", src, has_chart=True)["semantic"]
    assert guard.check("Son xG atteint 62,1 %.", src)["semantic"]
    assert guard.dedupe_sentences("IPG en baisse.\nIPG en baisse.\nFin.") == "IPG en baisse.\nFin."


# ------------------------------------------------------------------ corrections apres les tests manuels (etape 15)
def test_manual_campaign_routing_is_fixed():
    """Questions des tests manuels : joueur cible, equipes comparees, echeances, definitions, suivis, demandes mixtes."""
    q = ask("Analyse les signaux de fatigue et de récupération de Nabil Amrani.")
    assert q.tools == ["player_recovery"] and [p.last_name for p in q.players] == ["Amrani"]
    q = ask("Compare les Seniors et les U19 en décembre 2026")
    assert q.tools == ["compare_teams"] and q.args["team_ids"] == [TEAMS[0][0], TEAMS[1][0]]
    assert q.args["periods"][0].start == date(2026, 12, 1)
    assert ask("Quels joueurs ont une date de retour au jeu dépassée ?").tools == ["return_dates"]
    assert ask("Nabil Amrani peut-il reprendre la compétition ?").kind == "medical"  # decision : toujours refusee
    assert ask("Quelle est sa probabilité de blessure ?").kind == "medical"
    assert ask("Qu'est-ce que l'ACWR ?").tools == ["definition"]
    q = ask("Comment puis-je améliorer cet indicateur ?", previous=["Quels sont les points forts de Nabil Amrani ?"])
    assert q.tools == ["improve"] and q.players[0].last_name == "Amrani"
    assert ask("Analyse Nabil Amrani").tools == ["ipg", "strengths"]
    assert ask("Donne-moi le bien-être et le classement IPG de Nabil Amrani").tools == ["ranking", "player_recovery"]
    q = U.understand("Explique les quatre modules IA", "admin", candidates=[], teams=[], today=TODAY)
    assert q.tools == ["ai_modules"] and q.args["technical"] is False
    q = U.understand("Quels sont les détails techniques des modules IA ?", "admin", candidates=[], teams=[], today=TODAY)
    assert q.args["technical"] is True


def test_individual_recovery_is_limited_to_the_player_and_never_medical(api, ai_world):
    body = chat(api, ai_world, "medical", "Analyse les signaux de fatigue et de récupération de Nadia Joueuse")
    assert body["tool"] == "player_recovery" and body["mode"] == "structured"
    answer = body["answer"]
    assert "Nadia Joueuse" in answer and "Samir" not in answer and "Rival" not in answer
    assert "sur 25" in answer and "sur 5" in answer and "Sommeil" not in answer.split("\n")[0]
    assert "diagnostic" in answer.lower() and "SECRET" not in answer
    body = chat(api, ai_world, "analyst", "Analyse les signaux de fatigue de Nadia Joueuse")
    assert body["results"][0]["status"] == "forbidden" and "charge et de bien-être" in body["answer"]


def test_load_readings_use_documented_thresholds(api, ai_world):
    body = chat(api, ai_world, "physical", "Quelle est la charge de Nadia Joueuse ? Sa monotonie est-elle élevée ?")
    assert "Acute:Chronic Workload Ratio" in body["answer"] and "seuil de 2" in body["answer"]
    body = chat(api, ai_world, "physical", "Qu'est-ce que la monotonie ?")
    assert body["tool"] == "definition" and "supérieure à 2" in body["answer"]


def test_return_dates_are_readable_by_medical_staff_only(api, ai_world):
    body = chat(api, ai_world, "medical", "Quels joueurs ont une date de retour au jeu dépassée ?")
    assert body["tool"] == "return_dates" and body["results"][0]["status"] == "ok"
    assert "ne signifie pas que le joueur est apte" in body["answer"]
    assert "cheville" not in body["answer"] and "Entorse" not in body["answer"]  # dates et statut seulement
    for who in ("coach", "analyst", "admin"):
        body = chat(api, ai_world, who, "Quels joueurs ont une date de retour au jeu dépassée ?")
        assert body["results"][0]["status"] == "forbidden" or body["kind"] == "medical", who


def test_admin_compares_teams_and_staff_alerts_have_one_level_per_player(api, ai_world):
    body = chat(api, ai_world, "admin", "Compare les résultats de Equipe A et Equipe B en décembre 2026")
    assert body["tool"] == "compare_teams" and body["results"][0]["status"] == "ok"
    assert body["results"][0]["table"]["columns"][1:] == ["Equipe A", "Equipe B"] and "Nadia" not in body["answer"]
    body = chat(api, ai_world, "medical", "Quels joueurs nécessitent une attention particulière ?")
    rows = (body["results"][0]["table"] or {}).get("rows") or []
    names = [r[0] for r in rows]
    assert len(names) == len(set(names))  # aucun joueur classe a deux niveaux
    body = chat(api, ai_world, "admin", "Explique les quatre modules IA")
    table = body["results"][0]["table"]
    assert len(table["rows"]) == 4 and ".joblib" not in body["answer"] and "Vigilance" in table["rows"][2][0]
    body = chat(api, ai_world, "admin", "Fais une synthèse globale de la plateforme")
    assert "Disponibilité actuelle" in body["answer"] and "réalisée" in body["answer"]


def test_player_comparison_is_deterministic_and_on_a_single_period(api, ai_world):
    body = chat(api, ai_world, "coach", "Compare Nadia Joueuse et Samir Coequipier sur les 30 derniers jours")
    assert body["tool"] == "compare" and body["mode"] == "structured"
    assert "30 derniers jours" in body["answer"] and "aucune conclusion globale" in body["answer"]


def test_guard_rejects_wrong_definitions_inverted_leaders_and_unbound_units():
    from app.chatbot import guard

    src = ("Point clé : monotonie sur 7 jours 0,41, inférieure ou égale au seuil de 2 : pas de monotonie élevée\n"
           "Point clé : passes décisives — valeur la plus élevée pour Nabil Amrani (4 contre 3)\n"
           "Point clé : buts — valeur la plus élevée pour Yassir Kettani (3 contre 2)\n"
           "Point clé : points forts — Vitesse maximale (33,5 km/h, centile 100) ; dimension Technique (71,1 sur 100)")
    assert "définition erronée de l'ACWR" in guard.check("L'ACWR (Activité Cardiopulmonaire Week-Relatif) est faible.", src)["semantic"]
    assert "monotonie présentée comme élevée" in guard.check("La monotonie de 0,41 est élevée.", src)["semantic"]
    assert guard.check("Yassir Kettani a plus de passes décisives que Nabil Amrani.", src)["semantic"]
    assert guard.check("Son point faible est la technique (centile 71,1).", src)["semantic"]
    ok = guard.check("Nabil Amrani a plus de passes décisives, Yassir Kettani marque plus de buts. Technique : 71,1 sur 100.", src)
    assert ok["ok"], ok


def test_guard_rejects_unrequested_medical_allusions_seen_in_campaign():
    """Campagne Qwen du 29/12 : « discuter avec le staff médical pour s'assurer qu'il n'y a pas de blessure qui pourrait… »."""
    from app.chatbot import guard

    src = "Point clé : Précision des passes, centile 62 : travail de passe sous pression"
    bad = ("Nous devrions discuter avec le staff médical pour s'assurer qu'il n'y a pas de blessure qui pourrait affecter "
           "ses performances.")
    assert guard.check(bad, src)["forbidden"]
    assert guard.check("Travail de passe sous pression, centile 62.", src)["ok"]


def test_combined_player_analysis_is_answered_without_clarification(api, ai_world):
    """Tests manuels du 30/12 : performances + points forts + axes d'amelioration -> reponse combinee, droits inchanges."""
    q = U.understand("Analyse mes performances sur les trois derniers mois et donne-moi mes points forts et mes axes d'amélioration",
                     "player", candidates=[], today=TODAY)
    assert q.kind == "tool" and q.tools == ["ipg_period", "strengths", "improve"]
    assert U.understand("Quels sont mes points forts et mes axes d'amélioration ?", "player", candidates=[], today=TODAY).tools == ["strengths", "improve"]
    assert U.understand("Quels sont mes points forts ?", "player", candidates=[], today=TODAY).tools == ["strengths"]
    # staff sans joueur cite : toujours une demande de precision, jamais une reponse collective implicite
    assert ask("Quels sont les points forts et les axes d'amélioration ?").kind == "need_player"
    body = chat(api, ai_world, "player", "Quels sont mes points forts et mes axes d'amélioration ?")
    assert [r["tool"] for r in body["results"]] == ["strengths", "improve"] and all(r["status"] == "ok" for r in body["results"])
    # combinaison : faits exacts, sans appel au modele (le 3B confondait scores et centiles, 43 a 78 s)
    body = chat(api, ai_world, "player", "Quels sont mes points forts et mes axes d'amélioration ?", use_llm=True)
    assert body["mode"] == "structured"
    # profil sans acces aux performances : chaque partie refusee, motif affiche une seule fois
    body = chat(api, ai_world, "medical", "Quels sont les points forts et les axes d'amélioration de Nadia Joueuse ?")
    assert {r["status"] for r in body["results"]} == {"forbidden"}
    assert body["answer"].count("ne sont pas accessibles à votre profil") == 1


def test_recovery_text_table_and_chart_share_the_requested_period(api, ai_world):
    for question, start in (("Analyse la fatigue et la récupération de Nadia Joueuse", date.today() - timedelta(days=6)),
                            ("Analyse la fatigue et la récupération de Nadia Joueuse sur les 30 derniers jours", date.today() - timedelta(days=29))):
        body = chat(api, ai_world, "medical", question)
        res = body["results"][0]
        assert res["tool"] == "player_recovery" and f"du {start:%d/%m/%Y}" in body["answer"]
        if res["chart"]:
            assert f"du {start:%d/%m/%Y}" in res["chart"]["title"]
            allowed = {f"{start + timedelta(days=i):%d/%m}" for i in range((date.today() - start).days + 1)}
            assert set(res["chart"]["categories"]) <= allowed
        assert any("Fenêtres fixes" in n for n in res["notes"])  # ACWR, monotonie, z-score : fonction expliquee
