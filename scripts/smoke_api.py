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
check("dashboard: 5 graphiques", {"positions","teams","results","availability","training_load"} <= set(d["charts"]))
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
keys=[(x["kind"],x["title"],x["body"],x["created_at"][:10]) for x in n["items"]]  # rappels quotidiens : un par jour
check("player: notifications sans doublon", len(keys)==len(set(keys)))
if n["items"]:
    check("player2: notification du joueur 1 -> 404", req("POST",f"/player/me/notifications/{n['items'][0]['id']}/read",token=ptok["PLAYER2"])[0]==404)
# ---------------------------------------------------------------- espace STAFF (4 profils)
STAFF_ACCOUNTS={"STAFF":"coach","STAFF_PHYSICAL":"physical_trainer","STAFF_ANALYST":"performance_analyst","STAFF_MEDICAL":"medical"}
# Route -> capacite requise (None = toute personne du staff avec une equipe affectee).
STAFF_ROUTES={"/overview":None,"/teams":None,"/players":None,"/calendar":None,"/matches":None,"/trainings":None,
              "/alerts":None,"/notifications":None,"/assistant":None,"/availability":"view_availability",
              "/statistics":"view_performance","/load":"view_load","/wellness":"view_wellness","/recovery":"view_wellness",
              "/medical/injuries":"view_medical","/medical/audit":"view_medical"}
stok, sme = {}, {}
for key, profile in STAFF_ACCOUNTS.items():
    s,_,b=req("POST","/auth/login",{"email":creds[f"{key}_EMAIL"],"password":creds[f"{key}_PASSWORD"]})
    check(f"staff/{profile}: login", s==200)
    stok[profile]=json.loads(b)["access_token"]
    me=sme[profile]=J(req("GET","/staff-space/me",token=stok[profile]))
    check(f"staff/{profile}: profil resolu par le serveur ({len(me['modules'])} modules, {len(me['teams'])} equipe(s))", me["member"]["profile"]==profile and len(me["teams"])>0)
    for route, cap in STAFF_ROUTES.items():
        st=req("GET","/staff-space"+route,token=stok[profile])[0]
        exp=200 if cap is None or cap in me["capabilities"] else 403
        check(f"staff/{profile}: GET {route} -> {st} (attendu {exp})", st==exp)
for role in ("admin","player"):
    tok = tokens[role] if role=="admin" else ptok["PLAYER"]
    check(f"{role}: /staff-space refuse (403)", req("GET","/staff-space/me",token=tok)[0]==403)
check("staff-space sans jeton -> 401", req("GET","/staff-space/me")[0]==401)
coach, phys, analyst, medic = (stok[p] for p in ("coach","physical_trainer","performance_analyst","medical"))
# Confidentialite medicale : statut partageable seulement pour les profils non medicaux.
inj=J(req("GET","/staff-space/medical/injuries?status=active",token=medic))["items"]
if inj:
    i0=inj[0]
    check("medical: dossier detaille avec observations confidentielles", "confidential_notes" in J(req("GET",f"/staff-space/medical/injuries/{i0['id']}",token=medic)))
    check("coach: dossier medical -> 403", req("GET",f"/staff-space/medical/injuries/{i0['id']}",token=coach)[0]==403)
    pc=J(req("GET",f"/staff-space/players/{i0['player_id']}",token=coach))
    # Le libelle depend de la date (absence de test eventuellement terminee) ; il ne doit jamais reveler la cause.
    check("coach: fiche joueur sans section medicale, motif « Raison médicale »", "medical" not in pc and pc["availability"]["label"] in ("Raison médicale","En reprise","Disponible") and i0["injury_type"] not in json.dumps(pc, ensure_ascii=False))
    pm=J(req("GET",f"/staff-space/players/{i0['player_id']}",token=medic))
    check("medical: fiche joueur avec section medicale", isinstance(pm.get("medical"), list) and len(pm["medical"])>0)
    audit=J(req("GET","/staff-space/medical/audit",token=medic))
    check("medical: acces trace dans le journal", any(a["action"] in ("view","list","view_player") for a in audit))
# Matchs : composition validee cote serveur.
played=J(req("GET","/staff-space/matches?status=played&page_size=1",token=coach))["items"]
if played:
    mid=played[0]["id"]; md=J(req("GET",f"/staff-space/matches/{mid}",token=coach))
    rows=[{"player_id":p["id"],"is_starter":True} for p in md["roster"][:12]]
    check("coach: composition de 12 titulaires refusee (422)", req("PUT",f"/staff-space/matches/{mid}/lineup",{"formation":"4-3-3","rows":rows},token=coach)[0]==422)
    check("analyste: composition refusee (403)", req("PUT",f"/staff-space/matches/{mid}/lineup",{"formation":"4-3-3","rows":rows[:11]},token=analyst)[0]==403)
    s,_,b=req("GET",f"/staff-space/reports/matches/{mid}?format=pdf",token=coach)
    check("coach: rapport de match PDF", s==200 and b[:5]==b"%PDF-")
# Entrainements : import GPS (previsualisation seulement, rien n'est enregistre) et presences.
done=J(req("GET","/staff-space/trainings?status=completed&page_size=1",token=phys))["items"]
if done:
    sid=done[0]["id"]
    s,_,tpl=req("GET",f"/staff-space/trainings/gps-template.csv?session_id={sid}",token=phys)
    check("prepa: modele CSV GPS pre-rempli", s==200 and b"distance_km" in tpl)
    s,_,b=req("POST",f"/staff-space/trainings/{sid}/gps-import",{"csv":tpl.decode("utf-8-sig"),"confirm":False},token=phys)
    pv=json.loads(b) if s==200 else {}
    check("prepa: previsualisation GPS (aucune ecriture)", s==200 and pv.get("applied") is False and pv["summary"]["rows"]>0)
    bad="numero;distance_km;vitesse_max_kmh\n999;55;80\n"
    s,_,b=req("POST",f"/staff-space/trainings/{sid}/gps-import",{"csv":bad,"confirm":False},token=phys)
    check("prepa: lignes invalides signalees (joueur inconnu, unites)", s==200 and json.loads(b)["summary"]["invalid"]==1)
    check("coach: import GPS refuse (403)", req("POST",f"/staff-space/trainings/{sid}/gps-import",{"csv":bad},token=coach)[0]==403)
    check("analyste: presences refusees (403)", req("PUT",f"/staff-space/trainings/{sid}/attendance",{"rows":[]},token=analyst)[0]==403)
# Bien-etre : commentaires reserves au preparateur et au medical ; aucun droit d'ecriture.
check("coach: commentaires de bien-etre masques", J(req("GET","/staff-space/wellness",token=coach))["comments_visible"] is False)
check("prepa: commentaires de bien-etre visibles", J(req("GET","/staff-space/wellness",token=phys))["comments_visible"] is True)
# Rapports et notifications.
team0=sme["coach"]["teams"][0]["id"]
s,_,b=req("GET",f"/staff-space/reports/teams/{team0}?format=csv",token=coach)
check("coach: rapport d'equipe CSV", s==200 and b.startswith(b"\xef\xbb\xbf"))
check("analyste: rapport de charge refuse (403)", req("GET","/staff-space/reports/load?format=pdf",token=analyst)[0]==403)
s,_,b=req("GET","/staff-space/reports/load?format=pdf",token=phys)
check("prepa: rapport de charge PDF", s==200 and b[:5]==b"%PDF-")
n1=J(req("GET","/staff-space/notifications",token=coach)); n2=J(req("GET","/staff-space/notifications",token=coach))
check("coach: notifications sans doublon (2 synchronisations)", n1["total"]==n2["total"] and len({(x["kind"],x["title"],x["body"],x["created_at"][:10]) for x in n2["items"]})==n2["total"])
if n2["items"]:
    check("medical: notification d'un autre membre -> 404", req("POST",f"/staff-space/notifications/{n2['items'][0]['id']}/read",token=medic)[0]==404)
ok=sum(c for _,c in results); print()
print(f"{ok}/{len(results)} verifications reussies")
raise SystemExit(0 if ok==len(results) else 1)
