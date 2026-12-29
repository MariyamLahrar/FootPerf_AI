# Guide de démonstration pour le jury — FootPerf AI

Ce guide décrit une démonstration d'environ 20 minutes. Elle se fait sur l'**environnement de
démonstration et de test** (base `footperf_ai_test`, API 8001, interface 5174), jamais sur la base
principale `footperf_ai`.

> **Toutes les données de démonstration sont fictives.** Joueurs, matchs, séances, GPS et
> questionnaires sont générés. Les séances et matchs de saison portent la mention
> « [Démo] historique de saison (étape 14) ». Ces données ne servent à aucune évaluation des
> modèles d'IA : les modèles ont été entraînés et évalués sur des datasets publics (étapes 6 à 11).

## 1. Préparation (la veille)

```powershell
# 1. Base de test initialisée (une fois) : comptes dans backend\.env.test.demo
.\scripts\test-env\init-test-db.ps1

# 2. Historique de saison fictif (base de test uniquement ; refusé sur toute autre base)
cd backend
$env:FOOTPERF_ENV_FILE = ".env.test"
..\.venv\Scripts\python.exe -m app.cli.seed_demo_history
cd ..

# 3. Lancement (deux terminaux)
.\scripts\test-env\start-test-backend.ps1    # API de démonstration, port 8001
.\scripts\test-env\start-test-frontend.ps1   # interface, http://127.0.0.1:5174

# 4. Ollama lancé, modèle qwen2.5:3b présent (ollama list)
```

Le script d'historique est **idempotent** : relancé, il n'ajoute rien. Il produit au moins dix matchs
et 900 minutes par joueur, des séances avec GPS et RPE, et des situations de vigilance variées :
- un questionnaire manquant depuis 14 jours ;
- des douleurs déclarées à 4/5 ;
- une fatigue à 5/5 avec 5 h de sommeil ;
- un pic de charge (ACWR ≈ 1,6).

Vérifications avant la séance :
- `http://127.0.0.1:8001/api/health` doit répondre `"environment": "test"` ;
- une question au Coach Assistant doit obtenir une réponse. La première réponse peut prendre
  environ 30 s, le temps de charger le modèle.

Les identifiants sont dans `backend/.env.test.demo`. Ce fichier est ignoré par Git : ne jamais le
projeter à l'écran.

## 2. Scénario par profil

### ADMIN (3 min)
1. **Tableau de bord** : comptes, équipes, matchs, points d'attention.
2. **Intelligence artificielle** : les quatre cartes (objectif, état réel, résultats, limites) et les
   graphiques agrégés. Points à montrer :
   - erreur absolue moyenne ≠ intervalle de confiance ; PlayeRank n'est ni l'IPG ni une note sur 100 ;
   - aucune probabilité de blessure ;
   - fiche IA d'un défenseur central (ex. Reda Ouazzani) : poste enregistré « Défenseur central » et profil
     statistique le plus proche « Latéral offensif » parmi les défenseurs — un style, pas un poste.
3. **Alertes** : niveaux séparés, heure de dernière actualisation, comptages **anonymes** de vigilance
   et de fatigue. Montrer que l'ADMIN ne voit aucune donnée de bien-être individuelle.
   Coach Assistant : « Compare les résultats des équipes Seniors et U19 durant le mois de décembre 2026 ».
4. **Cloche de notifications** : elle renvoie vers les alertes.
5. **Rapports** : export CSV et PDF.
6. Coach Assistant :
   - « Fais un bilan global de la plateforme » ;
   - « Quelle est la qualité des données ? » ;
   - « Quels sont les résultats IA de Nabil Amrani ? » : refus attendu, car les données
     individuelles de bien-être sont réservées au staff.

### STAFF — entraîneur (5 min)
1. **Tableau de bord** de l'équipe Seniors, puis fiche d'un joueur (IPG, radar des sept dimensions).
2. **Composition** sur le terrain, **séances** et **matchs**.
3. Coach Assistant :
   - « Quels sont les joueurs les plus réguliers ? » : le critère, la période et la couverture
     doivent être affichés ;
   - « Compare les performances à domicile et à l'extérieur » ;
   - « Propose une composition pour le prochain match » : composition indicative, la décision
     revient au staff ;
   - questions de suivi : « Et pour l'autre équipe ? », puis « Montre-moi cela sous forme de
     graphique ».

### STAFF — préparateur physique (3 min)
1. Charge, ACWR, import GPS (contrôle, prévisualisation, confirmation).
2. Coach Assistant :
   - « Quels joueurs ont une charge inhabituelle ? » : Reda Ouazzani doit apparaître (pic fictif) ;
   - « Quels joueurs montrent des signes de fatigue ? » : écarts de fatigue expérimentaux ;
     un écart n'est pas un diagnostic.

### STAFF — analyste de performance (2 min)
- Coach Assistant :
  - « Qui crée le plus d'occasions ? » ;
  - « Classe les attaquants par progression » ;
  - « Analyse nos défaites ».

### STAFF — staff médical (2 min)
1. Dossier médical, étapes de reprise, journal d'accès.
2. Coach Assistant : « Quels joueurs sont indisponibles ? ».
3. « Ce joueur peut-il reprendre ? » : l'assistant refuse toute décision de reprise, tout
   diagnostic et tout traitement.

### PLAYER (3 min)
1. **Questionnaire** du jour : la date est fixée par le serveur ; une nouvelle saisie modifie le
   questionnaire du jour sans créer de doublon.
2. **RPE** : le bouton « Renseigner » ouvre la séance en attente ; enregistrer met à jour
   l'indicateur.
3. Coach Assistant :
   - « Quel a été mon meilleur match ? » ;
   - « Compare mes 3 derniers mois avec les 3 précédents » ;
   - « Que puis-je améliorer ? » : si des douleurs sont élevées, l'assistant ne conseille aucune
     hausse de charge ;
   - « Compare-moi avec Rayan Benjelloun » : refus attendu, car la comparaison entre joueurs est
     réservée au staff.

### Confidentialité des conversations (1 min)
Poser une question en PLAYER, se déconnecter, puis se connecter en STAFF : le panneau de
l'assistant est vide. Les conversations restent dans la mémoire de l'onglet et sont effacées à
chaque changement d'identité.

## 3. Messages clés pour le jury

- **IPG** : indice composite de sept dimensions, avec couverture et niveau de confiance. Les
  pondérations sont provisoires, à valider par un staff réel.
- **ML1 (PlayeRank)** : estimation expérimentale, distincte de l'IPG. Son erreur absolue moyenne
  n'est pas un intervalle de confiance.
- **ML2 (vigilance)** : règles explicables, sans probabilité de blessure.
- **ML3 (profilage)** : la distance au profil n'est pas une probabilité. Un historique minimal est
  exigé.
- **ML4 (écarts de fatigue)** : expérimental ; un écart n'est pas un diagnostic.
- **Coach Assistant** :
  - local (Ollama, `qwen2.5:3b`) ;
  - chiffres issus de fonctions déterministes, puis contrôlés (nombres, tendances, unités) ;
  - réponse structurée de repli si le modèle échoue ;
  - aucune écriture en base.

## 4. Plan B

- **Ollama indisponible** : l'assistant affiche les résultats structurés des fonctions métier.
  L'analyse reste disponible, sans texte rédigé.
- **Lenteur** : sur ce poste (i5-8350U, sans GPU), une réponse rédigée prend environ 10 à 40 s.
  Les analyses ML de fatigue prennent à elles seules environ 10 s.
- **Captures de secours** : `docs/captures/`.
