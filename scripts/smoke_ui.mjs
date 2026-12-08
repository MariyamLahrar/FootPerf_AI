// Test de bout en bout de l interface (Edge headless + Chrome DevTools Protocol).
// Pre-requis : API sur 127.0.0.1:8000, frontend sur 127.0.0.1:5173, comptes de demonstration.
// Usage (depuis la racine) : node scripts/smoke_ui.mjs [backend/.env.demo] [dossier-captures]
import { spawn } from "node:child_process";
import { readFileSync, mkdtempSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const credsPath = process.argv[2] ?? "backend/.env.demo";
const shotDir = process.argv[3] ?? mkdtempSync(join(tmpdir(), "footperf-shots-"));
const creds = Object.fromEntries(readFileSync(credsPath, "utf8").split(/\r?\n/).filter(l => l.includes("=") && !l.startsWith("#")).map(l => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1)]));
const edge = spawn("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", ["--headless=new", "--remote-debugging-port=9333", "--window-size=1440,900", `--user-data-dir=${mkdtempSync(join(tmpdir(), "edge-e2e-"))}`, "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let target;
for (let i = 0; i < 40 && !target; i++) { try { target = (await (await fetch("http://127.0.0.1:9333/json")).json()).find(t => t.type === "page"); } catch { await sleep(250); } }
const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pending = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async expr => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
const waitFor = async (expr, ms = 10000) => { for (let t = 0; t < ms; t += 200) { if (await ev(expr)) return true; await sleep(200); } return false; };
const go = async url => { await send("Page.navigate", { url }); await sleep(400); };
const shot = async name => { const r = await send("Page.captureScreenshot", { format: "png" }); (await import("node:fs")).writeFileSync(join(shotDir, name), Buffer.from(r.result.data, "base64")); };
await send("Page.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
const B = "http://127.0.0.1:5173"; let pass = 0, total = 0;
const check = (name, ok) => { total++; if (ok) pass++; console.log(`${ok ? "PASS" : "FAIL"} ${name}`); };

await go(`${B}/admin`);
check("route protegee sans session -> /login", await waitFor(`location.pathname === "/login"`));
await shot("login.png");
for (const role of ["admin", "staff", "player"]) {
  await go(`${B}/login`); await waitFor(`!!document.querySelector("#email")`);
  await ev(`(() => { const set = (el, v) => { Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(el, v); el.dispatchEvent(new Event("input", { bubbles: true })); };
    set(document.querySelector("#email"), ${JSON.stringify(creds[`${role.toUpperCase()}_EMAIL`])});
    set(document.querySelector("#password"), ${JSON.stringify(creds[`${role.toUpperCase()}_PASSWORD`])});
    document.querySelector(".login-submit").click(); })()`);
  check(`${role}: redirection automatique vers /${role}`, await waitFor(`location.pathname === "/${role}" && !!document.querySelector(".page-heading-row h1")`));
  check(`${role}: email reel affiche`, await waitFor(`document.body.innerText.includes(${JSON.stringify(creds[`${role.toUpperCase()}_EMAIL`].split("@")[0])})`));
  if (role === "admin") check("admin: 8 KPI PostgreSQL affiches", await waitFor(`document.querySelectorAll(".kpi-value").length === 8 && document.querySelector(".kpi-value").innerText !== "0"`));
  if (role === "admin") check("admin: 5 graphiques ECharts rendus", await waitFor(`document.querySelectorAll(".chart-card canvas").length >= 5`, 20000));
  if (role === "admin") check("admin: activite recente et prochains evenements", await waitFor(`document.querySelectorAll(".activity-list li").length > 0 && document.querySelectorAll(".event-list li").length > 0`));
  await sleep(600); await shot(`${role}-dashboard.png`);
  for (const other of ["admin", "staff", "player"].filter(r => r !== role)) {
    await ev(`history.pushState({}, "", "/${other}"); dispatchEvent(new PopStateEvent("popstate"))`);
    check(`${role}: acces /${other} refuse -> /${role}`, await waitFor(`location.pathname === "/${role}"`));
  }
  if (role === "admin") {
    await ev(`history.pushState({}, "", "/admin/utilisateurs"); dispatchEvent(new PopStateEvent("popstate"))`);
    check("admin: liste utilisateurs PostgreSQL", await waitFor(`document.querySelectorAll(".data-table tbody tr").length >= 3`));
    await sleep(300); await shot("admin-users.png");
    const modules = [
      ["equipes", "Équipes", ".team-card"], ["staff", "Staff", ".data-table tbody tr"], ["joueurs", "Joueurs", ".data-table tbody tr"],
      ["matchs", "Matchs", ".data-table tbody tr"], ["entrainements", "Entraînements", ".data-table tbody tr"],
      ["performances", "Performances", ".data-table tbody tr"], ["disponibilite", "Disponibilité", ".data-table tbody tr"],
      ["rapports", "Rapports", ".report-card"], ["parametres", "Paramètres", ".settings-card"],
    ];
    for (const [path, title, selector] of modules) {
      await ev(`history.pushState({}, "", "/admin/${path}"); dispatchEvent(new PopStateEvent("popstate"))`);
      const ok = await waitFor(`document.querySelector(".page-heading-row h1")?.innerText.startsWith(${JSON.stringify(title)}) && document.querySelectorAll(${JSON.stringify(selector)}).length > 0 && !document.querySelector(".error-card")`, 15000);
      check(`admin: module ${path} charge avec donnees reelles`, ok);
      await sleep(400); await shot(`admin-${path}.png`);
    }
    for (const [list, detail] of [["joueurs", ".detail-hero h1"], ["matchs", ".match-hero"], ["entrainements", ".detail-hero h1"], ["equipes", ".detail-hero h1"]]) {
      await ev(`history.pushState({}, "", "/admin/${list}"); dispatchEvent(new PopStateEvent("popstate"))`);
      await waitFor(`!!document.querySelector('a[href^="/admin/${list}/"]')`);
      await ev(`document.querySelector('a[href^="/admin/${list}/"]').click()`);
      check(`admin: fiche detaillee ${list}`, await waitFor(`location.pathname.startsWith("/admin/${list}/") && location.pathname.length === ${`/admin/${list}/`.length + 36} &&!!document.querySelector(${JSON.stringify(detail)})`, 15000));
      await sleep(500); await shot(`admin-${list}-detail.png`);
    }
    await ev(`history.pushState({}, "", "/admin/entrainements"); dispatchEvent(new PopStateEvent("popstate"))`);
    await waitFor(`!!document.querySelector('.view-toggle button[title="Calendrier"]')`);
    await ev(`document.querySelector('.view-toggle button[title="Calendrier"]').click()`);
    check("admin: calendrier des entrainements", await waitFor(`document.querySelectorAll(".calendar-cell").length >= 28`));
    await go(`${B}/admin/joueurs`);
    check("admin: session restauree apres actualisation (refresh token)", await waitFor(`location.pathname === "/admin/joueurs" && document.querySelectorAll(".data-table tbody tr").length > 0`, 15000));
    await ev(`history.pushState({}, "", "/admin/predictions"); dispatchEvent(new PopStateEvent("popstate"))`);
    check("admin: predictions IA marquees non disponibles", await waitFor(`document.body.innerText.includes("Non disponible dans cette version")`));
  } else {
    // Modules reserves a l'admin : redirection. Modules prevus pour l'espace : simple page d'attente, sans donnees admin.
    const forbidden = role === "staff" ? ["utilisateurs", "parametres", "disponibilite"] : ["utilisateurs", "equipes", "joueurs", "rapports"];
    for (const mod of forbidden) {
      await ev(`history.pushState({}, "", "/${role}/${mod}"); dispatchEvent(new PopStateEvent("popstate"))`);
      check(`${role}: module admin /${role}/${mod} refuse`, await waitFor(`location.pathname === "/${role}"`));
    }
    if (role === "staff") for (const mod of ["equipes", "joueurs", "rapports"]) {
      await ev(`history.pushState({}, "", "/staff/${mod}"); dispatchEvent(new PopStateEvent("popstate"))`);
      check(`staff: /staff/${mod} = espace en preparation, aucune donnee admin`, await waitFor(`!!document.querySelector(".module-empty-panel") && !document.querySelector(".data-table, .team-card")`));
    }
  }
  await ev(`history.pushState({}, "", "/${role}/profil"); dispatchEvent(new PopStateEvent("popstate"))`);
  check(`${role}: page profil`, await waitFor(`document.querySelector(".profile-card h2")?.innerText === ${JSON.stringify(creds[`${role.toUpperCase()}_EMAIL`].split("@")[0])}`));
  if (role === "player") { await sleep(300); await shot("player-profile.png"); }
  await ev(`document.querySelector(".profile-trigger").click()`); await sleep(150);
  await ev(`document.querySelector(".signout-button").click()`);
  check(`${role}: deconnexion -> /login`, await waitFor(`location.pathname === "/login" && !sessionStorage.getItem("footperf_access_token")`));
}
await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
await go(`${B}/login`); await sleep(800); await shot("login-mobile.png");
console.log(`\n${pass}/${total} verifications UI reussies`);
ws.close(); edge.kill();
process.exit(pass === total ? 0 : 1);
