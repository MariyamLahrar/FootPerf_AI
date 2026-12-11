r"""Test de fumee de l API de TEST (PostgreSQL footperf_ai_test + JWT + roles).

Pre-requis : instance backend de test lancee sur 127.0.0.1:8001 (scripts/test-env/start-test-backend.ps1)
et comptes de demonstration de la base de test (backend/.env.test.demo).
Usage (depuis la racine) : .venv\Scripts\python.exe scripts\smoke_api.py

Garde-fou : le script refuse de s executer si l API ciblee n est pas une instance de test
(GET /api/health doit repondre environment=test ; une telle instance refuse elle-meme de demarrer
sur la base principale). Il ne lit jamais backend/.env.demo (comptes de la base principale).
"""
import json, os, sys, time, urllib.request, urllib.error
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
CREDS_FILE = ROOT / "backend" / ".env.test.demo"
B = os.environ.get("SMOKE_API_URL", "http://127.0.0.1:8001/api")
FRONT_ORIGIN = "http://127.0.0.1:5174"
if not CREDS_FILE.exists():
    sys.exit("Refus : backend/.env.test.demo absent (initialiser la base de test, voir docs/database-safety.md).")
creds = dict(l.split("=",1) for l in CREDS_FILE.read_text(encoding="utf-8").splitlines() if "=" in l and not l.startswith("#"))
def req(method, path, body=None, token=None, headers=None):
    h={"Content-Type":"application/json", **(headers or {})}
    if token: h["Authorization"]=f"Bearer {token}"
    r=urllib.request.Request(B+path, data=json.dumps(body).encode() if body else None, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp: return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e: return e.code, dict(e.headers), e.read()
health = None
for _ in range(30):
    try:
        status, _, body = req("GET","/health")
        if status==200: health=json.loads(body); break
    except Exception: time.sleep(1)
if not health or health.get("environment")!="test":
    sys.exit(f"Refus : {B} n est pas une instance de TEST (environment={health and health.get('environment')}). "
             "Les tests ne doivent jamais viser la base principale.")
print(f"Cible verifiee : {B} (environment=test, base footperf_ai_test)")
results=[]
def check(name, cond): results.append((name, cond)); print(("PASS " if cond else "FAIL ")+name)
check("health", req("GET","/health")[0]==200)
s,h,_=req("OPTIONS","/auth/login",headers={"Origin":FRONT_ORIGIN,"Access-Control-Request-Method":"POST","Access-Control-Request-Headers":"content-type"})
check(f"CORS preflight {FRONT_ORIGIN}", s==200 and h.get("access-control-allow-origin")==FRONT_ORIGIN)
check("me sans jeton -> 401", req("GET","/auth/me")[0]==401)
check("jeton invalide -> 401", req("GET","/auth/me",token="x.y.z")[0]==401)
check("mauvais mot de passe -> 401", req("POST","/auth/login",{"email":creds["ADMIN_EMAIL"],"password":"WrongPassword-1"})[0]==401)
ADMIN_ONLY=["/dashboard/admin","/users","/users?role=player","/teams","/teams/filters","/staff","/staff/capabilities",
            "/players","/matches","/trainings","/performance/players","/availability/summary","/availability/absences",
            "/reports/players.csv","/reports/teams.csv","/reports/match-stats.csv"]
paths={"admin":ADMIN_ONLY,"staff":["/dashboard/staff"],"player":["/dashboard/player"]}
allp=set(ADMIN_ONLY)|{"/dashboard/staff","/dashboard/player"}
tokens={}
for role in ("admin","staff","player"):
    s,_,b=req("POST","/auth/login",{"email":creds[f"{role.upper()}_EMAIL"],"password":creds[f"{role.upper()}_PASSWORD"]})
    check(f"{role}: login JWT PostgreSQL", s==200)
    t=tokens[role]=json.loads(b)["access_token"]
    s,_,b=req("GET","/auth/me",token=t); me=json.loads(b)
    check(f"{role}: /auth/me role={me.get('role')}", s==200 and me["role"]==role)
    for p in sorted(allp):
        s=req("GET",p,token=t)[0]
        exp=200 if p in paths[role] else 403
        check(f"{role}: GET {p} -> {s} (attendu {exp})", s==exp)

t=tokens["admin"]
J=lambda r: json.loads(r[2])
d=J(req("GET","/dashboard/admin",token=t)); print("   KPI admin:", d["kpis"])
check("dashboard: 5 graphiques", set(d["charts"])=={"positions","teams","results","availability","training_load"})
teams=J(req("GET","/teams",token=t))
check("equipes de demonstration presentes", sum(x["is_demo"] for x in teams)>=2)
demo=next(x for x in teams if x["is_demo"])
detail=J(req("GET",f"/teams/{demo['id']}",token=t))
check("fiche equipe (effectif, staff, matchs)", len(detail["players"])>0 and len(detail["matches"])>0)
s,h,b=req("GET",f"/reports/teams/{demo['id']}.pdf",token=t)
check("rapport PDF equipe", s==200 and b[:5]==b"%PDF-")
players=J(req("GET","/players?page_size=200",token=t))
check("joueurs pagines", players["total"]>=25)
pd=J(req("GET",f"/players/{players['items'][0]['id']}",token=t))
check("fiche joueur", "season_totals" in pd and "absences" in pd)
abs_=J(req("GET","/availability/absences",token=t))
med=[a for a in abs_ if a["type"]=="medical"]
check("confidentialite medicale (notes masquees)", all(a["note"] is None and a["confidential"] for a in med))
check("absence medicale interdite a l admin",
      req("POST","/availability/absences",{"player_id":players["items"][0]["id"],"type":"medical","start_date":"2026-01-01"},token=t)[0]==403)

# Scenario CRUD idempotent : equipe de test reutilisee puis archivee.
NAME="Equipe test smoke"
existing=[x for x in J(req("GET","/teams?status=archived",token=t))+teams if x["name"]==NAME]
if existing:
    tid=existing[0]["id"]; req("PATCH",f"/teams/{tid}",{"status":"active"},token=t)
else:
    s,_,b=req("POST","/teams",{"name":NAME,"category":"Seniors","season":"2026-2027","description":"Donnee de test"},token=t)
    check("creation equipe", s==201); tid=json.loads(b)["id"]
stamp=f"Verification {int(time.time())}"
check("modification equipe", req("PATCH",f"/teams/{tid}",{"description":stamp},token=t)[0]==200)
check("persistance PostgreSQL", J(req("GET",f"/teams/{tid}",token=t))["team"]["description"]==stamp)
check("archivage equipe", J(req("PATCH",f"/teams/{tid}",{"status":"archived"},token=t))["status"]=="archived")
check("validation saison invalide -> 422", req("POST","/teams",{"name":"X","category":"U19","season":"2026-2030"},token=t)[0]==422)

# ---------------------------------------------------------------- espace PLAYER
PLAYER_ROUTES=["/profile","/dashboard","/statistics","/matches","/trainings","/wellness","/recovery","/performance",
               "/goals","/recommendations","/notifications","/assistant"]
ptok={}
for who in ("PLAYER","PLAYER2"):
    s,_,b=req("POST","/auth/login",{"email":creds[f"{who}_EMAIL"],"password":creds[f"{who}_PASSWORD"]})
    check(f"{who.lower()}: login", s==200); ptok[who]=json.loads(b)["access_token"]
    for r in PLAYER_ROUTES:
        check(f"{who.lower()}: GET /player/me{r}", req("GET","/player/me"+r,token=ptok[who])[0]==200)
p1,p2=(J(req("GET","/player/me/profile",token=ptok[w])) for w in ("PLAYER","PLAYER2"))
check("player: identite resolue par le jeton (2 profils distincts)", p1["id"]!=p2["id"])
for role in ("admin","staff"):
    check(f"{role}: /player/me refuse (403)", req("GET","/player/me/dashboard",token=tokens[role])[0]==403)
for path in ("/players","/users","/teams","/matches","/dashboard/admin"):
    check(f"player: route admin {path} refusee", req("GET",path,token=ptok["PLAYER"])[0]==403)
check("player: champ officiel refuse (poste) -> 422", req("PATCH","/player/me/profile",{"primary_position":"ST"},token=ptok["PLAYER"])[0]==422)
check("player: sans jeton -> 401", req("GET","/player/me/profile")[0]==401)
m2=J(req("GET","/player/me/matches",token=ptok["PLAYER2"]))
m1_ids={m["id"] for m in J(req("GET","/player/me/matches",token=ptok["PLAYER"]))["items"]}
foreign=[m["id"] for m in m2["items"] if m["id"] not in m1_ids]
if foreign: check("player: match d une autre equipe -> 404", req("GET",f"/player/me/matches/{foreign[0]}",token=ptok["PLAYER"])[0]==404)
w=J(req("GET","/player/me/wellness",token=ptok["PLAYER"]))
body={"sleep_hours":7.5,"sleep_quality":4,"fatigue":2,"stress":2,"mood":4,"soreness":2,"motivation":4,"comment":None}
if w["today_entry"]: body={k:w["today_entry"][k] for k in body}
s,_,b=req("PUT","/player/me/wellness/today",body,token=ptok["PLAYER"])
check("player: questionnaire du jour enregistre (upsert)", s==200 and json.loads(b)["entry"]["entry_date"]==w["today"])
check("player: echelle hors bornes -> 422", req("PUT","/player/me/wellness/today",{**body,"fatigue":9},token=ptok["PLAYER"])[0]==422)
w2=J(req("GET","/player/me/wellness",token=ptok["PLAYER2"]))
check("player2: ne voit pas les reponses du joueur 1", all(e["id"]!=json.loads(b)["entry"]["id"] for e in w2["entries"]))
n=J(req("GET","/player/me/notifications",token=ptok["PLAYER"]))
keys=[(x["kind"],x["title"],x["body"]) for x in n["items"]]
check("player: notifications sans doublon", len(keys)==len(set(keys)))
if n["items"]:
    check("player2: notification du joueur 1 -> 404", req("POST",f"/player/me/notifications/{n['items'][0]['id']}/read",token=ptok["PLAYER2"])[0]==404)
ok=sum(c for _,c in results); print()
print(f"{ok}/{len(results)} verifications reussies")
raise SystemExit(0 if ok==len(results) else 1)
