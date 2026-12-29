# Corrections finales après les tests manuels des six espaces

Branche `feature/corrections-finales` (créée depuis `feature/finalisation` @ `438417b`), 29/12/2026.
Environnement de travail : base `footperf_ai_test`, API 8001, frontend 5174, Ollama `qwen2.5:3b`.
La base principale `footperf_ai` n'a reçu aucune commande d'écriture. Elle a été vérifiée en lecture seule
avant et après l'intervention (voir § 5). Aucune migration, aucun réentraînement ML.

Statuts utilisés : **corrigée**, **partiellement corrigée**, **non reproduite**, **bloquée**.

## 1. Coach Assistant (P1)

| # | Anomalie constatée | Cause | Correction | Fichiers | Statut |
|---|---|---|---|---|---|
| 3.1 | Comparaison Nabil Amrani / Yassir Kettani : texte, tableau et graphique incohérents ; IPG différents selon la réponse, période non dite | Période implicite différente selon l'outil ; rédaction libre du modèle sur des écarts fins ; plantage pour un joueur sans match | Une seule période commune affichée, ligne IPG dans le tableau, « Lecture : aucune conclusion globale », dimensions non notées listées (jamais mises à 0), réponse **déterministe** (`exact_only`) ; contrôle `wrong_leaders` (le joueur cité doit être le meneur de l'indicateur) | `chatbot/tools.py`, `chatbot/guard.py`, `chatbot/assistant.py` | corrigée |
| 3.2 | ACWR mal développé ; monotonie de 0,41 qualifiée d'« élevée » | Pas de définition centralisée ; le modèle interprétait seul | `chatbot/definitions.py` : définitions uniques (ACWR = Acute:Chronic Workload Ratio, monotonie, sRPE, échelles, z-score, IPG, MAE, PlayeRank) et lectures aux seuils implémentés (ACWR 0,8 / 1,3 / 1,5 ; monotonie > 2) ; contrôle `wrong_definitions` | `chatbot/definitions.py`, `tools.py`, `guard.py` | corrigée |
| 3.3 | Analyse médicale de Karim Fassi : réponse collective, chiffres déformés | Routage vers l'outil collectif `fatigue_signals` | Nouvel outil `player_recovery` : ce joueur uniquement, moyennes de la période, dernier questionnaire, z-score, ACWR et monotonie si autorisés, module ML 4, limites ; réponse déterministe | `chatbot/analyses.py`, `understanding.py` | corrigée |
| 3.4 | ADMIN : comparaison Seniors / U19 de décembre 2026 refusée ; staff médical : dates de retour refusées | Pas d'outil de comparaison d'équipes ; la question était classée « médicale » | Outil `compare_teams` (ADMIN : équipes actives ; staff : équipes affectées ; sans `VIEW_PERFORMANCE`, résultats et buts seulement). Outil `return_dates` réservé au staff qui a déjà `VIEW_MEDICAL` dans l'application : dates et statut uniquement, « ne signifie pas que le joueur est apte », consultation journalisée. **Aucune permission élargie** | `analyses.py`, `tools.py`, `understanding.py` | corrigée |
| 3.5 | Période absente ou silencieuse | Valeur par défaut non affichée | Période demandée et période couverte écrites dans chaque réponse concernée, y compris « période par défaut » | `tools.py`, `analyses.py` | corrigée |
| 3.6 | Younes Ziani présent à deux niveaux | Liste par alerte, pas par joueur | Un niveau global par joueur (alerte la plus prioritaire) ; joueurs comptés séparément des alertes ; tableau Joueur / Niveau global / Alertes / Signaux | `tools.py` (`attention`) | corrigée |
| 3.7 | Synthèse ADMIN ambiguë | Termes imprécis | « Disponibilité actuelle (aujourd'hui) » ; séances enregistrées / réalisées / planifiées / annulées ; matchs enregistrés / joués ; période indiquée ; libellé de données de démonstration | `analyses.py` (`platform_overview`) | corrigée |
| 3.8 | Modules IA : 3 artefacts, chemins et versions affichés | Liste technique brute | 4 modules (objectif, état réel, fonctionnement, données, limites) ; chemins et versions seulement sur demande technique | `analyses.py` (`ai_modules`) | corrigée |
| 3.9 | Demande mixte (bien-être + IPG pour le médical) entièrement refusée | Un refus annulait toute la réponse | La partie autorisée est servie, la partie interdite est refusée avec son motif | `assistant.py`, `understanding.py` | corrigée |
| — | Campagne Qwen : chiffres déformés (« baisse de 18,9 », « 375 UA sur 7 séances par semaine »), « consulter un spécialiste », « sous-charge recommandée », allusion à une blessure | Rédaction libre du modèle 3B | Réponses exactes pour la charge, la récupération, les comparaisons, les échéances, les alertes et le calendrier ; contrôle des unités (`unbound_units`) ; formulations interdites ajoutées | `guard.py`, `tools.py` | corrigée |

## 2. Tableaux de bord (P2)

| # | Anomalie | Cause | Correction | Fichiers | Statut |
|---|---|---|---|---|---|
| 4.1 | Analyste : le filtre 7 / 30 jours ne changeait pas les KPI ; libellé « Moyennes » inexact | Requêtes statistiques sans `date_from` / `date_to` | Période transmise aux requêtes (y compris plage personnalisée) ; « Taux agrégés par ligne » ; période affichée sous les KPI | `StaffDashboard.tsx`, `StaffRoleDashboards.tsx` | corrigée |
| 4.2 | Graphique de comparaison divisé par 10 ; infobulle `8.870000000000001` | Mise à l'échelle artificielle pour un seul axe | Deux graphiques : volumes par 90 min, taux de réussite en % (0–100) ; formateur d'infobulle commun (fr-FR, 2 décimales au plus) | `StaffAnalysisPages.tsx`, `components/ui/Chart.tsx` | corrigée |
| 4.3 | ADMIN : « Membres STAFF » et « Comptes actifs » insensibles au filtre d'équipe | Indicateurs globaux non signalés | `scope` renvoyé par l'API ; mention « filtré » ou « global » sous chaque KPI | `api/routes/dashboard.py`, `AdminDashboard.tsx` | corrigée |
| 4.4 | « Données réelles » affiché en test / démo | Libellé fixe | « Données de démonstration (fictives) » si l'environnement est test ou démo | `dashboard.py`, `AdminDashboard.tsx` | corrigée |

## 3. Suivi médical (P3)

| # | Anomalie | Correction | Fichiers | Statut |
|---|---|---|---|---|
| 5.1 | Statuts incohérents ; lien dossiers / absences obscur | Badges Médicale / Non médicale et En cours / Terminée ; note : absence et dossier médical sont indépendants | `StaffMedicalPages.tsx` | corrigée |
| 5.2 | Échéance du 24/12 encore présentée comme à venir le 29/12 | `overdue_days` et `days_until_return` calculés à chaque lecture ; « Dépassé de N j — dossier à revoir » ; échéances futures et dépassées séparées ; légende du calendrier | `services/medical.py`, `StaffMedicalPages.tsx`, `StaffRoleDashboards.tsx`, `theme.css` | corrigée |
| 5.3 | « Absences non médicales » contenait des absences médicales | Section renommée « Historique des absences » avec le type de chaque absence | `StaffMedicalPages.tsx` | corrigée |
| 5.4 | Colonne Action du journal médical tronquée | Tableau à disposition fixe, défilement, présentation en cartes sous 640 px | `StaffMedicalPages.tsx`, `styles.css` | corrigée (la colonne Utilisateur reste étroite à 1366 px : adresse coupée sur plusieurs lignes) |

## 4. Comptes ADMIN (P4)

| # | Anomalie | Correction | Fichiers | Statut |
|---|---|---|---|---|
| 6.1 | « Staff technique » au lieu du sous-rôle | `UserRead` expose `staff_profile_label` ; liste, fiche et dernières connexions affichent « Staff — Préparateur physique », etc. | `schemas/auth.py`, `routes/users.py`, `UsersPage.tsx`, `AdminDashboard.tsx` | corrigée |
| 6.2 | Équipes affectées invisibles | Équipes dans la liste et la fiche ; lien vers la gestion existante (`/admin/staff?modifier=<id>` ouvre la fenêtre d'édition déjà en place) | `UsersPage.tsx`, `StaffPage.tsx` | corrigée |
| 6.3 | Sécurité des comptes à vérifier | Vérifié par le code et les tests automatiques, qui créent leurs propres comptes dans la base de test : compte désactivé refusé à chaque requête ; désactivation et réinitialisation révoquent toutes les sessions ; changement de mot de passe temporaire imposé ; dernier administrateur protégé. Aucun compte personnel modifié ; le compte STAFF créé par la propriétaire est conservé | `tests/test_users_sessions.py`, `tests/test_sport_admin.py` | vérifiée (pas de parcours manuel dans le navigateur) |
| 6.4 | Pied des fenêtres modales blanc en mode sombre | `var(--surface-2)` et règles sombres (pied de modale, encadrés d'information, erreurs) | `styles.css`, `theme.css` | corrigée |

## 5. Présentation de l'IA (P5) et page Alertes (P6)

| # | Anomalie | Correction | Fichiers | Statut |
|---|---|---|---|---|
| 7.1 | « Prédictions IA » : chemins `.joblib` / `.json`, présentation technique | Page « Intelligence artificielle et aide à la décision » : 4 cartes (objectif, fonctionnement, données, résultats actuels, limites, état réel, maturité) ; détails techniques repliés ; 4 graphiques ECharts issus de `/api/ai/admin/overview` (profils par groupe de postes, statuts du profilage, écarts de fatigue, vigilance) ; tableau de bord ADMIN en version courte sans chemin | `AiInsights.tsx`, `AdminAiPages.tsx`, `ai/tools.py`, `schemas/ai.py`, `navigation.ts` | corrigée |
| 7.2 | Fiche IA : cartes sans marge intérieure, MAE expliquée trois fois | Marge des `SectionCard` hors espace PLAYER ; MAE expliquée une seule fois (et retirée de la liste de limites) ; PlayeRank « ni IPG ni note sur 100 » ; rang centile « un rang, pas une probabilité » ; tendances « du profil type, pas les statistiques du joueur » ; décimales au format français | `AiInsights.tsx`, `PlayerUI.tsx`, `styles.css`, `ai/service.py` | corrigée |
| 7.3 | Défenseurs centraux présentés comme « Latéral offensif » | Le modèle ML 3 regroupe CB, LB et RB dans le groupe DF ; « Latéral offensif » est le nom d'un des 3 profils de ce groupe. Le poste enregistré est maintenant transmis et affiché à côté du « profil statistique le plus proche … parmi les défenseurs », avec une note ; recommandation et Coach Assistant reformulés. **Pas de réentraînement** | `ai/service.py`, `ai/recommendations.py`, `chatbot/tools.py`, `AiInsights.tsx` | corrigée (présentation). Le nom du profil appris reste celui du modèle |
| 7.4 | Conclusions ML à préserver | ML 1 expérimental (R² 0,023) ; ML 2 sans modèle de blessure validé ; ML 3 exploratoire (silhouettes 0,18–0,23) ; ML 4 sans valeur de diagnostic : repris tels quels dans les cartes | — | respectée |
| P6 | Page Alertes peu hiérarchisée | Synthèse (à traiter / pour information / joueurs dans les agrégats), groupes par niveau, graphiques anonymes, date et heure de dernière actualisation, bouton Actualiser ; aucun nom dans les agrégats | `AdminAiPages.tsx`, `ai.css` | corrigée |

## 6. Interface (P7)

- Mode sombre vérifié sur captures : tableau de bord Entraîneur, pages IA et Alertes ADMIN, suivi médical.
- Responsive : aucun débordement horizontal mesuré (`page_overflow_px` ≤ 0) à 390, 820 et 1366 px sur les pages
  modifiées (IA, Alertes, Utilisateurs, suivi médical, tableau de bord médical).
- « VERSION 0.2 » reste supprimé.
- Captures : `docs/tests/phase15/avant/` et `docs/tests/phase15/apres/`.

## 7. Tests et preuves

| Contrôle | Résultat |
|---|---|
| Suite backend complète (`footperf_ai_test`) | **174 réussis, 0 échec, 0 erreur** |
| `test_assistant.py` + `test_assistant_engine.py` | 48 réussis (dont 8 nouveaux tests de cette étape) |
| `test_ai.py` | 16 réussis (assertions ajoutées : poste réel, groupes de profils, recommandation de profil) |
| `npx tsc --noEmit`, `npm run build` | sans erreur (avertissement connu : bundle ≈ 1,15 Mo) |
| `npm audit --omit=dev` | 0 vulnérabilité |
| `pip-audit` | **absent** : audit des dépendances Python non réalisé |
| Historique Git (`conftest.py`) | 2 identifiants anciens trouvés dans 4 commits ; comparés à 22 secrets actuels sans affichage : **aucune correspondance** |
| Campagne Qwen réelle | 20 questions (dont les 16 imposées) : routage et refus 20/20 ; aucune formulation interdite ; 2 défauts (calendrier peu informatif, allusion à une blessure) corrigés puis rejoués (`campagne-ollama-1.json`, `campagne-ollama-2-rejeu.json`) |
| Base principale | Instantanés avant / après identiques (`p15_main_before.json`, `p15_main_after.json`) : `changes {}`, `lost {}` ; Alembic `0004_staff_space` ; intégrité : 27 clés étrangères, 0 ligne orpheline |

## 8. Limites restantes

- Qwen 2.5 3B rédige encore quelques réponses (points forts, pistes de progression, synthèses) : le contrôle vérifie
  les nombres, les unités, les formulations interdites et certains contresens, pas toutes les affirmations
  qualitatives. Les tableaux font foi.
- Les noms des profils ML 3 viennent du modèle appris : un défenseur central peut rester « Latéral offensif »
  (style statistique). L'interface l'explique ; renommer les profils supposerait de reprendre le modèle (non autorisé).
- La sécurité des comptes (6.3) a été vérifiée par les tests automatiques, pas par un parcours manuel.
- Bundle frontend non découpé ; `pip-audit` absent.
- La conformité au cahier des charges original n'a pas été vérifiée (document absent du dépôt).
