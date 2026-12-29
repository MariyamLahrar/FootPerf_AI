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
