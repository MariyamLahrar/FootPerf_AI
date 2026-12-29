# Guide utilisateur — FootPerf AI

FootPerf AI propose trois espaces. Le menu dépend du rôle et, pour le STAFF, du profil. Une page
non autorisée n'apparaît pas, ou s'affiche verrouillée ; le serveur refuse de toute façon la
requête (403).

## Connexion

- Se connecter avec l'e-mail et le mot de passe reçus. Un mot de passe temporaire doit être
  changé à la première connexion (10 caractères minimum, lettres et chiffres).
- La session reste ouverte tant que l'onglet est utilisé (jeton de 15 min renouvelé
  automatiquement, au plus 7 jours).
- Le bouton **Déconnexion** ferme la session et efface la conversation du Coach Assistant.
- Thème clair ou sombre : bouton en haut de page. Le choix est conservé dans le navigateur.

## Espace ADMIN

| Menu | Rôle |
|---|---|
| Vue d'ensemble | Comptes, équipes, matchs, points d'attention |
| Équipes, Joueurs, Staff | Création, modification, archivage ; import CSV de joueurs |
| Matchs, Entraînements | Calendrier, scores, statistiques, présences |
| Performances | IPG et sept dimensions par joueur et par équipe |
| Disponibilité | Synthèse des indisponibilités (sans détail médical) |
| Intelligence artificielle | Les quatre modules (objectif, état réel, résultats agrégés, limites) et la fiche IA d'un joueur. Le « profil statistique » K-Means est affiché à côté du poste enregistré : il ne le remplace pas |
| Alertes | Points d'attention classés « à traiter » / « pour information », comptages anonymes de vigilance et d'écarts de fatigue, heure de dernière actualisation |
| Utilisateurs | Comptes, rôles, réinitialisation du mot de passe |
| Rapports | Exports CSV et PDF |

L'ADMIN ne voit **aucune donnée de bien-être individuelle** (douleurs, sommeil, fatigue déclarés) ni
le détail médical. Seuls des comptages anonymes lui sont présentés.

## Espace STAFF

Quatre profils : entraîneur, préparateur physique, analyste de performance, staff médical. Chaque
profil ne voit que ses équipes affectées et les modules de son métier (voir
[`staff-permissions.md`](staff-permissions.md)).

| Groupe | Menus |
|---|---|
| Équipe | Tableau de bord, Mes équipes, Calendrier, Joueurs, Matchs, Entraînements, Disponibilité |
| Analyse | Statistiques, Performances, Comparaisons, Rapports |
| Physique | Charge physique (ACWR, import GPS), Fatigue, Bien-être, Récupération |
| Médical | Blessures, Suivi médical (dossiers, étapes de reprise, journal d'accès) |
| Suivi | Alertes, Notifications, Coach Assistant |

**Import GPS** : choisir la séance, déposer le CSV, contrôler la prévisualisation (lignes refusées
signalées), puis confirmer. Rien n'est enregistré avant la confirmation.

## Espace PLAYER

- **Mon bien-être** : un questionnaire par jour (sommeil, fatigue, douleurs, stress, humeur). La
  date est celle du jour, fixée par le serveur (aucune date future possible) ; une nouvelle saisie
  le même jour modifie le questionnaire existant.
- **Mes entraînements** : le bouton **Renseigner** ouvre la saisie du RPE (effort ressenti de 1 à
  10) de la séance en attente. L'indicateur se met à jour après l'enregistrement.
- **Mes statistiques**, **Mes performances**, **Mes matchs** : données personnelles uniquement.
- **Mes recommandations** : priorité haute, action à réaliser ou information. Ce ne sont jamais
  des avis médicaux.
- **Mes objectifs**, **Mes notifications**, **Ma récupération**.

## Coach Assistant

Le Coach Assistant est accessible par le bouton flottant ou par le menu « Coach Assistant ».

- Il répond à partir des données que le compte a le droit de voir. Un joueur peut comparer ses
  propres matchs et périodes, mais pas consulter un autre joueur.
- Périodes reconnues :
  - « ce mois-ci », « le mois dernier », « en novembre » ;
  - « les 3 derniers mois », « depuis le début de saison » ;
  - « les 5 derniers matchs », « le dernier match ».

  La réponse indique la période demandée et la période réellement couverte.
- Questions de suivi possibles :
  - « Et le mois précédent ? » ;
  - « Et sa charge d'entraînement ? » ;
  - « Montre-moi cela sous forme de graphique » ;
  - « Et pour l'autre équipe ? ».
- **Nouvelle conversation** efface l'historique. L'historique n'est jamais conservé après une
  déconnexion, un changement de compte ou un rechargement de la page.
- Les réponses portent la mention de leur source : fonctions FootPerf, et texte rédigé par le
  modèle local ou réponse structurée.
- **Limites** : aucun diagnostic, traitement, probabilité de blessure ni décision de reprise. Les
  compositions proposées sont indicatives. Toute recommandation de charge reste à valider par le
  staff.
