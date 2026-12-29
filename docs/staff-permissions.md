# Matrice des permissions STAFF — FootPerf AI

L'application compte trois acteurs : **ADMIN**, **STAFF** et **PLAYER**. Le rôle STAFF regroupe
quatre profils internes (valeurs de `staff_members.profile`) qui partagent un seul espace
(`/staff`) : menus, tableaux de bord, données et actions s'adaptent au profil connecté.

Toutes les règles sont appliquées **côté FastAPI** :

1. le jeton identifie l'utilisateur ; la route exige le rôle `staff` ;
2. le compte doit être relié à un profil staff **actif** (sinon `403 staff_profile_missing`) ;
3. la capacité requise par l'action doit figurer dans la matrice du profil
   (`backend/app/permissions/scopes.py`, `PROFILE_CAPABILITIES`) ;
4. la ressource (équipe, joueur, match, séance, dossier) doit appartenir à une **équipe active
   affectée** au membre du staff (`staff_team_assignments`, gérées par l'ADMIN).

Le contexte est résolu à chaque requête par `get_staff_context`
(`backend/app/permissions/staff_context.py`). Le navigateur ne reçoit que la liste des modules
autorisés pour l'affichage ; il ne prend aucune décision d'accès. Principe du moindre privilège :
une capacité absente de la matrice est refusée.

## Capacités par profil (référence vérifiée par les tests)

| Profil | Capacités |
|---|---|
| `coach` | `view_team` `view_availability` `view_reports` `view_performance` `manage_matches` `manage_lineup` `edit_match_stats` `manage_training` `record_attendance` `view_load` `view_wellness` `manage_availability` |
| `physical_trainer` | `view_team` `view_availability` `view_reports` `view_performance` `manage_training` `record_attendance` `edit_physical_data` `view_load` `view_wellness` `view_wellness_comments` |
| `performance_analyst` | `view_team` `view_availability` `view_reports` `view_performance` `edit_match_stats` |
| `medical` | `view_team` `view_availability` `view_reports` `view_load` `view_wellness` `view_wellness_comments` `manage_availability` `view_medical` `edit_medical` |

`backend/tests/test_staff_space.py::test_permission_matrix_is_documented` échoue si ce tableau et
le code divergent.

## Lecture fonctionnelle

| Fonctionnalité | Entraîneur | Préparateur physique | Analyste | Staff médical | ADMIN |
|---|:-:|:-:|:-:|:-:|:-:|
| Équipes affectées, effectif, calendrier | ✓ | ✓ | ✓ | ✓ | toutes (espace ADMIN) |
| Disponibilité partageable (sans détail médical) | ✓ | ✓ | ✓ | ✓ | ✓ |
| Statistiques, 7 dimensions, comparaisons | ✓ | ✓ | ✓ | ✗ | ✓ |
| Créer / modifier un match, saisir le score | ✓ | ✗ | ✗ | ✗ | ✓ |
| Composition (terrain, titulaires, remplaçants) | ✓ | ✗ | ✗ | ✗ | ✓ |
| Statistiques individuelles et temps de jeu | ✓ | ✗ | ✓ | ✗ | ✓ |
| Planifier / modifier / annuler une séance | ✓ | ✓ | ✗ | ✗ | ✓ |
| Présences et absences aux séances | ✓ | ✓ | ✗ | ✗ | ✓ |
| Données physiques (GPS, FC, RPE officiel), import CSV | ✗ | ✓ | ✗ | ✗ | ✓ |
| Charge d'entraînement, ACWR | ✓ | ✓ | ✗ | ✓ | — |
| Questionnaires de bien-être (scores) | ✓ | ✓ | ✗ | ✓ | ✗ |
| Commentaires libres des questionnaires | ✗ | ✓ | ✗ | ✓ | ✗ |
| Absences non médicales (suspension, sélection…) | ✓ | ✗ | ✗ | ✓ | ✓ |
| Dossiers médicaux (blessures, suivi, décisions) | ✗ | ✗ | ✗ | ✓ | ✗ |
| Journal des accès médicaux | ✗ | ✗ | ✗ | ✓ | ✗ |
| Rapports et exports (filtrés par les capacités ci-dessus) | ✓ | ✓ | ✓ | ✓ | ✓ |
| Notifications et alertes (filtrées par profil) | ✓ | ✓ | ✓ | ✓ | — |
| Modifier son profil professionnel, ses permissions, ses affectations | ✗ | ✗ | ✗ | ✗ | ✓ (ADMIN) |

## Interface (frontend)

- `GET /api/staff-space/me` renvoie `capabilities` et `modules` (table `MENU` de
  `backend/app/services/staff_space.py`). La barre latérale (`frontend/src/lib/navigation.ts`)
  n'affiche que les modules reçus ; une catégorie vide est masquée.
- Chaque page STAFF est enveloppée dans `StaffGate` : un module non autorisé affiche une page
  verrouillée sans appeler l'API correspondante. Les boutons d'action (créer, composer, saisir,
  importer, exporter) dépendent des drapeaux `permissions` renvoyés par l'API.
- Ce filtrage n'est qu'un confort d'affichage : le serveur refuse toute requête hors capacité
  ou hors équipe affectée (403), même forgée à la main.

## Confidentialité médicale

- Le dossier détaillé (type, zone, mécanisme, observations, étapes, décisions de retour) est
  stocké dans `injuries` / `injury_updates` et n'est servi qu'aux profils `view_medical`.
- Les autres profils, l'ADMIN et le joueur ne reçoivent que la **disponibilité partageable** :
  « Raison médicale », « En reprise », dates d'indisponibilité et de retour prévu.
- Chaque consultation ou modification d'un dossier est tracée dans `medical_access_logs`
  (consultable par le profil médical).
- L'ADMIN n'a pas accès aux questionnaires de bien-être individuels (douleurs, sommeil, fatigue),
  ni par l'API, ni par les modules IA (vigilance et écarts de fatigue exclus de
  `ADMIN_CAPABILITIES`), ni par le Coach Assistant. Il ne reçoit que des **comptages anonymes**
  (`ADMIN_AGGREGATE_CAPABILITIES`, utilisé uniquement par `ai.tools.admin_overview`).
- Aucun export ni aucune notification ne contient de détail médical.
- Aucun diagnostic n'est généré automatiquement ; les décisions de retour sont saisies par le
  personnel habilité (champ « décidé par » obligatoire).

## Règles d'alerte (transparentes, sans valeur de diagnostic)

Voir `ALERT_RULES` dans `backend/app/services/staff_analytics.py` : ACWR (> 1,5 critique,
1,3-1,5 attention, < 0,8 sous-charge), z-score du bien-être (≤ −1,5 critique, −1,5 à −1
attention), sommeil (< 6 h sur 3 nuits, moyenne 6-7 h), fatigue ≥ 4/5 sur 3 réponses, vitesse
maximale (< 90 % du maximum des 60 jours), questionnaires manquants, retour prévisionnel dépassé.
