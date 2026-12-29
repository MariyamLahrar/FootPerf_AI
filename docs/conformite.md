# Matrice de conformité — FootPerf AI (étape 14)

> **Source.** Le cahier des charges original n'est pas présent dans le dépôt. Cette matrice se fonde sur
> les exigences détaillées dans les consignes des étapes 1 à 14 et sur la documentation du dépôt
> (`README.md`, `PROGRESS.md`, `docs/`). **La conformité au document original n'a pas été vérifiée.**
> Les exigences qui n'existent que dans ce document (liste exacte des 12 modules, liste des neuf
> dashboards et des cinq dashboards MVP) sont classées « Non vérifiable faute de source ».

Statuts :
- **Vérifiée** : terminée et vérifiée par des tests ou une capture ;
- **Incomplète** : fonctionnelle mais incomplète ;
- **Non fonctionnelle** ;
- **Manquante** ;
- **N/A** : non applicable, avec justification ;
- **Non vérifiable** : faute de source.

Audit initial du 29/12/2026, avant les corrections de l'étape 14. La colonne « Correction » renvoie à la
sous-phase qui traite le point ; le statut final est donné au § 2.

## 1. Audit initial

| Exigence | Fonctionnalité | Statut initial | Preuve | Correction |
|---|---|---|---|---|
| 12 modules fonctionnels | Liste exacte absente du dépôt | Non vérifiable | `PROGRESS.md` (« hors 12 modules ») | — |
| Trois espaces ADMIN, STAFF, PLAYER | Routes `/admin`, `/staff`, `/player`, gardes par rôle | Vérifiée | `test_staff_space`, `test_player_space`, smoke UI | — |
| Six profils | ADMIN, PLAYER, entraîneur, préparateur, analyste, médical | Vérifiée | `docs/staff-permissions.md`, tests de matrice | — |
| Sept dimensions et IPG | Moteur `services/ipg.py`, couverture, confiance | Vérifiée | `test_kpi_ipg.py` (20 tests), `docs/kpi-ipg.md` | Pondérations provisoires (validation staff) |
| Tableaux de bord | 6 dashboards (ADMIN, PLAYER, 4 profils STAFF) | Vérifiée | captures étape 5 | — |
| Neuf dashboards, cinq dashboards MVP | Définition absente du dépôt | Non vérifiable | — | — |
| Statistiques individuelles et collectives | Pages PLAYER et STAFF, comparaisons | Vérifiée | `test_staff_space`, `test_player_space` | — |
| Matchs | Création, score, composition, statistiques | Vérifiée | tests ADMIN et STAFF | — |
| Entraînements, présences, RPE | Séances, présences, RPE officiel et déclaré | Non fonctionnelle (bouton « Renseigner » sans effet) | vérification manuelle du 28/12 | 14.2 A |
| Données GPS | Import CSV (contrôle, prévisualisation, confirmation) | Vérifiée | `test_staff_space` (import GPS) | Import multi-séances non fait |
| Bien-être et récupération | Questionnaire quotidien, tendances, récupération | Incomplète (lectures sans borne de date supérieure) | `player_space.py` | 14.2 B |
| Suivi médical | Dossiers, étapes, décisions, journal d'accès | Vérifiée | `test_staff_space` (médical) | — |
| Alertes | Règles STAFF filtrées par profil | Vérifiée (STAFF) ; Manquante (page ADMIN « Bientôt ») | `navigation.ts` | 14.4 |
| Notifications | PLAYER et STAFF | Vérifiée ; Manquante pour l'ADMIN | `PROGRESS.md` | 14.4 |
| Exports | Rapports CSV et PDF (ADMIN, STAFF) | Vérifiée | tests rapports | PDF sans graphiques |
| ML 1 — performance | Estimation PlayeRank expérimentale | Incomplète (MAE affichée « marge ± ») | vérification manuelle | 14.5 I |
| ML 2 — vigilance (risque de blessure) | Règles de vigilance, aucune probabilité | Vérifiée | `docs/ml/ml2-risque-blessure.md`, `test_ai.py` | — |
| ML 3 — profilage | KMeans par poste, statuts hors domaine | Incomplète (historique de démonstration insuffisant) | `PROGRESS.md` étape 12 | 14.6 |
| ML 4 — écarts de fatigue | Norme des z robustes, seuils p95/p99 | Vérifiée (expérimental) | `docs/ml/ml4-detection-fatigue.md` | — |
| Page ADMIN « Prédictions IA » | — | Manquante (« Bientôt ») | `navigation.ts` | 14.4 |
| Coach Assistant | Ollama local, 15 fonctions, contrôle | Incomplète (fuite de conversation entre comptes, compréhension limitée, périodes absentes) | vérification manuelle du 29/12 | 14.5 |
| Confidentialité des conversations | — | Non fonctionnelle (bug critique) | capture de l'utilisateur | 14.5 A |
| Permissions et sécurité | JWT, refresh token, RBAC, équipes, CORS | Vérifiée ; ADMIN voit les douleurs déclarées (pages IA) | `docs/staff-permissions.md` (ADMIN ✗ bien-être) | 14.7 |
| Mode sombre et lisibilité | Thèmes clair et sombre | Incomplète (contrastes, infobulles, radars) | vérification manuelle | 14.3 |
| Mention « VERSION 0.2 » | Pied de la barre latérale | À supprimer | `AppShell.tsx` | 14.3 C |
| Données de démonstration | Seed idempotent | Incomplète (au plus 4 matchs par joueur) | `PROGRESS.md` | 14.6 |
| Heatmaps de positionnement | Coordonnées de tracking absentes | N/A (données indisponibles, limite affichée) | `PROGRESS.md` | — |

## 2. Statut final (29/12/2026, après les corrections de l'étape 14)

| Exigence | Statut final | Preuve |
|---|---|---|
| 12 modules fonctionnels | Non vérifiable | Liste absente du dépôt |
| Trois espaces, six profils | Vérifiée | 165 tests backend (0 échec), isolation navigateur (9 scénarios), captures des six tableaux de bord |
| Sept dimensions et IPG | Vérifiée (pondérations provisoires) | `test_kpi_ipg.py` |
| Six dashboards (ADMIN, PLAYER, 4 STAFF) | Vérifiée | Captures étape 5 et étape 14 |
| Neuf dashboards, cinq dashboards MVP | Non vérifiable | Définition absente du dépôt |
| Statistiques, matchs, entraînements, GPS | Vérifiée | `test_staff_space`, `test_sport_admin` |
| RPE « Renseigner » | Vérifiée | `test_rpe_flow_updates_pending_count_load_and_recommendations` |
| Bien-être (date du jour serveur, doublon = mise à jour, lignes futures ignorées) | Vérifiée | `test_wellness_daily_upsert_validation_and_isolation`, `test_future_dated_wellness_row_is_never_counted` |
| Suivi médical | Vérifiée | `test_staff_space` |
| Alertes et notifications ADMIN | Vérifiée (agrégats sans nom) | `AdminAiPages.tsx`, `AdminNotificationBell.tsx`, captures |
| Exports CSV et PDF | Vérifiée ; PDF sans graphiques (limite) | Tests rapports |
| ML1 performance (PlayeRank) | Vérifiée (expérimental) ; MAE ≠ intervalle de confiance | `test_ai.py`, libellés corrigés |
| ML2 vigilance | Vérifiée, aucune probabilité | `test_ai.py` |
| ML3 profilage | Vérifiée sur la base de démonstration (≥ 900 min par joueur) ; distance ≠ probabilité | `seed_demo_history`, `test_ai.py` |
| ML4 écarts de fatigue | Vérifiée (expérimental) ; écart ≠ diagnostic | `test_ai.py` |
| Page ADMIN « Intelligence artificielle et aide à la décision » (ex-« Prédictions IA ») | Vérifiée après les tests manuels : quatre modules, état réel, graphiques agrégés anonymes, poste réel distinct du profil K-Means | Route `/admin/predictions` ; `docs/corrections-finales-tests-manuels.md` § 5 |
| Coach Assistant (compréhension, périodes, analyses, suivi) | Vérifiée (voir `docs/coach-assistant.md` § 9) | `test_assistant_engine.py` ; campagne Qwen réelle, six profils : 32/32 (`docs/tests/phase14/campaign-results-2.json`) |
| Confidentialité des conversations | Vérifiée (bug critique corrigé) | 9 scénarios navigateur (changement de compte, 4 profils STAFF, déconnexion pendant la génération, rechargement, jeton expiré, plusieurs onglets) |
| Permissions et sécurité (ADMIN sans bien-être individuel) | Vérifiée | `test_ai.py`, `test_kpi_ipg.py`, audit 14.7 |
| Mode sombre et lisibilité | Vérifiée sur les six tableaux de bord et la page Performances (contrôle visuel non exhaustif des autres pages) | Thèmes ECharts `footperf-light` / `footperf-dark` ; `docs/captures/phase14/*-dark.png` |
| Responsive (ordinateur, tablette, mobile) | Vérifiée : aucun débordement horizontal à 1366, 820 et 390 px après correction de deux défauts | `docs/tests/phase14/ui-checks.json` |
| Mention « VERSION 0.2 » | Supprimée | `AppShell.tsx` |
| Données de démonstration | Vérifiée (base de test uniquement, fictives, marquées) | `seed_demo_history`, `test_demo_history.py` |
| Heatmaps de positionnement | N/A | Coordonnées de tracking absentes |
| Audit automatisé des dépendances Python | Manquante | `pip-audit` non installé ; versions relevées manuellement |
| Intégrité de la base principale `footperf_ai` | Vérifiée : aucune modification pendant l'étape 14 | Instantanés `docs/tests/phase14/p14_main_before.json` (29/12, 10:54) et `p14_main_after.json` : nombres de lignes identiques, révision Alembic `0004_staff_space` inchangée ; `db_tools integrity` : 27 clés étrangères validées, 0 ligne orpheline |

### Corrections finales après les tests manuels (étape 15)

| Exigence | Statut | Preuve |
|---|---|---|
| Cohérence texte / tableau / graphique du Coach Assistant, période visible | Vérifiée | `test_assistant_engine.py` (8 nouveaux tests) ; campagne Qwen réelle 20/20 routages et refus (`docs/tests/phase15/`) |
| Définitions et seuils (ACWR, monotonie, échelles) | Vérifiée | `chatbot/definitions.py`, `test_load_readings_use_documented_thresholds` |
| Permissions inchangées (échéances de retour : staff médical, dates seulement) | Vérifiée | `test_return_dates_are_readable_by_medical_staff_only` |
| Filtres de période Analyste, unités des comparaisons, portée des KPI ADMIN | Vérifiée | captures `docs/tests/phase15/`, `test_staff_space.py` |
| Échéances médicales dépassées, historique des absences | Vérifiée | `services/medical.py` (`overdue_days`), captures |
| Sous-rôle STAFF et équipes dans les comptes ADMIN | Vérifiée | `test_admin_accounts_show_staff_sub_role_and_teams` |
| Base principale inchangée | Vérifiée | `docs/tests/phase15/p15_main_before.json` / `p15_main_after.json` : aucune différence ; intégrité 27 clés, 0 orpheline |

**Synthèse.**
- **Exigences vérifiables** : toutes sont « Vérifiée », sauf l'audit automatisé des dépendances Python (« Manquante ») et les heatmaps de positionnement (« N/A »).
- **Non vérifiables faute de source** : la liste exacte des 12 modules, et celle des neuf dashboards et des cinq dashboards MVP. Leur conformité au cahier des charges original n'a pas été vérifiée.
- **Validées à titre expérimental** : les quatre modules IA. Les pondérations de l'IPG restent provisoires, à valider par un staff réel.
