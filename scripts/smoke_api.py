r"""Test de fumee de l API reelle (PostgreSQL + JWT + roles).

Pre-requis : API lancee sur 127.0.0.1:8000 et comptes de demonstration crees.
Usage (depuis la racine) : .venv\Scripts\python.exe scripts\smoke_api.py
"""
import json, time, urllib.request, urllib.error
from pathlib import Path
creds = dict(l.split("=",1) for l in (Path(__file__).resolve().parents[1] / "backend" / ".env.demo").read_text().splitlines() if "=" in l and not l.startswith("#"))
B="http://127.0.0.1:8000/api"
def req(method, path, body=None, token=None, headers=None):
    h={"Content-Type":"application/json", **(headers or {})}
    if token: h["Authorization"]=f"Bearer {token}"
    r=urllib.request.Request(B+path, data=json.dumps(body).encode() if body else None, headers=h, method=method)
    try:
        with urllib.request.urlopen(r, timeout=10) as resp: return resp.status, dict(resp.headers), resp.read()
    except urllib.error.HTTPError as e: return e.code, dict(e.headers), e.read()
for _ in range(30):
    try:
        if req("GET","/health")[0]==200: break
    except Exception: time.sleep(1)
results=[]
def check(name, cond): results.append((name, cond)); print(("PASS " if cond else "FAIL ")+name)
check("health", req("GET","/health")[0]==200)
s,h,_=req("OPTIONS","/auth/login",headers={"Origin":"http://127.0.0.1:5173","Access-Control-Request-Method":"POST","Access-Control-Request-Headers":"content-type"})
check("CORS preflight 127.0.0.1:5173", s==200 and h.get("access-control-allow-origin")=="http://127.0.0.1:5173")
check("me sans jeton -> 401", req("GET","/auth/me")[0]==401)
check("jeton invalide -> 401", req("GET","/auth/me",token="x.y.z")[0]==401)
check("mauvais mot de passe -> 401", req("POST","/auth/login",{"email":creds["ADMIN_EMAIL"],"password":"WrongPassword-1"})[0]==401)
paths={"admin":["/dashboard/admin","/users","/users?role=player"],"staff":["/dashboard/staff"],"player":["/dashboard/player"]}
allp={"/dashboard/admin","/dashboard/staff","/dashboard/player","/users","/users?role=player"}
for role in ("admin","staff","player"):
    s,_,b=req("POST","/auth/login",{"email":creds[f"{role.upper()}_EMAIL"],"password":creds[f"{role.upper()}_PASSWORD"]})
    check(f"{role}: login JWT PostgreSQL", s==200)
    t=json.loads(b)["access_token"]
    s,_,b=req("GET","/auth/me",token=t); me=json.loads(b)
    check(f"{role}: /auth/me role={me.get('role')}", s==200 and me["role"]==role)
    for p in allp:
        s=req("GET",p,token=t)[0]
        exp=200 if p in paths[role] else 403
        check(f"{role}: GET {p} -> {s} (attendu {exp})", s==exp)
    if role=="admin":
        d=json.loads(req("GET","/dashboard/admin",token=t)[2]); print("   KPI admin:", d["kpis"])
ok=sum(c for _,c in results); print(f"\n{ok}/{len(results)} verifications reussies")
