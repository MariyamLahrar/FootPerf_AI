// Test de bout en bout de l interface (Edge headless + Chrome DevTools Protocol), environnement de TEST.
// Pre-requis : API de test sur 127.0.0.1:8001 et frontend de test sur 127.0.0.1:5174
// (scripts/test-env/start-test-backend.ps1 et start-test-frontend.ps1), base footperf_ai_test.
// Usage (depuis la racine) : node scripts/smoke_ui.mjs [dossier-captures]
// Garde-fous : refus si l API n est pas une instance de test (health.environment = "test"),
// identifiants lus uniquement dans backend/.env.test.demo, et echec si le navigateur envoie
// la moindre requete a une autre API que celle de test.
import { spawn } from "node:child_process";
import { readFileSync, mkdtempSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const API = process.env.SMOKE_API_URL || "http://127.0.0.1:8001/api";
const credsPath = "backend/.env.test.demo";
const shotDir = process.argv[2] ?? mkdtempSync(join(tmpdir(), "footperf-shots-"));
if (!existsSync(credsPath)) { console.error("Refus : backend/.env.test.demo absent (initialiser la base de test)."); process.exit(2); }
let health = null;
try { health = await (await fetch(`${API}/health`)).json(); } catch { /* instance absente */ }
if (health?.environment !== "test") {
  console.error(`Refus : ${API} n est pas une instance de TEST (environment=${health?.environment}). Les tests ne visent jamais la base principale.`);
  process.exit(2);
}
console.log(`Cible verifiee : ${API} (environment=test, base footperf_ai_test)`);
const creds = Object.fromEntries(readFileSync(credsPath, "utf8").split(/\r?\n/).filter(l => l.includes("=") && !l.startsWith("#")).map(l => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1)]));
const edge = spawn("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", ["--headless=new", "--remote-debugging-port=9333", "--window-size=1440,900", `--user-data-dir=${mkdtempSync(join(tmpdir(), "edge-e2e-"))}`, "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let target;
for (let i = 0; i < 40 && !target; i++) { try { target = (await (await fetch("http://127.0.0.1:9333/json")).json()).find(t => t.type === "page"); } catch { await sleep(250); } }
const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pending = new Map();
// Toutes les requetes du navigateur sont relevees : aucune ne doit viser une autre API que celle de test.
const apiRequests = [];
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.method === "Network.requestWillBeSent") apiRequests.push(m.params.request.url); if (pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async expr => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
const waitFor = async (expr, ms = 10000) => { for (let t = 0; t < ms; t += 200) { if (await ev(expr)) return true; await sleep(200); } return false; };
const go = async url => { await send("Page.navigate", { url }); await sleep(400); };
const shot = async name => { const r = await send("Page.captureScreenshot", { format: "png" }); (await import("node:fs")).writeFileSync(join(shotDir, name), Buffer.from(r.result.data, "base64")); };
await send("Page.enable");
await send("Network.enable");
await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
const B = "http://127.0.0.1:5174"; let pass = 0, total = 0;
const nav = async path => ev(`history.pushState({}, "", ${JSON.stringify(path)}); dispatchEvent(new PopStateEvent("popstate"))`);
const clickText = async (selector, text) => ev(`(() => { const el = [...document.querySelectorAll(${JSON.stringify(selector)})].find(e => e.innerText.includes(${JSON.stringify(text)})); if (el) el.click(); return !!el; })()`);
const setValue = (selector, value) => ev(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return false; const proto = el.tagName === "TEXTAREA" ? HTMLTextAreaElement.prototype : el.tagName === "SELECT" ? HTMLSelectElement.prototype : HTMLInputElement.prototype; Object.getOwnPropertyDescriptor(proto, "value").set.call(el, ${JSON.stringify(String(value))}); el.dispatchEvent(new Event("input", { bubbles: true })); el.dispatchEvent(new Event("change", { bubbles: true })); return true; })()`);
async function login(prefix) {
  await go(`${B}/login`); await waitFor(`!!document.querySelector("#email")`);
  await setValue("#email", creds[`${prefix}_EMAIL`]); await setValue("#password", creds[`${prefix}_PASSWORD`]);
  await ev(`document.querySelector(".login-submit").click()`);
  return waitFor(`location.pathname !== "/login"`, 15000);
}
let playerName = "";
async function playerSpace() {
  check("player: en-tete personnalise (bienvenue + nom)", await waitFor(`document.querySelector(".player-hero-greeting")?.innerText.includes("Bon") && !!document.querySelector(".player-hero-card h1")`));
  playerName = await ev(`document.querySelector(".player-hero-card h1").innerText`);
  check("player: KPI du tableau de bord", await waitFor(`document.querySelectorAll(".player-kpis .kpi-card").length >= 6`));
  check("player: graphiques ECharts du tableau de bord (dont radar)", await waitFor(`document.querySelectorAll(".chart-card canvas").length >= 5`, 20000));
  check("player: prochain match / entrainement / resultats", await waitFor(`document.querySelectorAll(".next-event").length >= 1 && document.querySelectorAll(".result-list li").length > 0`));
  await sleep(700); await shot("player-dashboard.png");
  // Cloche reelle
  await ev(`document.querySelector(".notification-button").click()`);
  check("player: cloche avec notifications PostgreSQL", await waitFor(`!!document.querySelector(".player-bell") && (document.querySelectorAll(".player-bell-item").length > 0 || document.querySelector(".player-bell").innerText.includes("Aucune notification"))`));
  await sleep(300); await shot("player-bell.png");
  await ev(`document.querySelector(".notification-button").click()`);
  const modules = [
    ["profil", "Mon profil", ".player-id-card"], ["statistiques", "Mes statistiques", ".stats-table tbody tr"],
    ["performances", "Mes performances", ".dimension-card"], ["matchs", "Mes matchs", ".match-row"],
    ["entrainements", "Mes entraînements", ".session-card"], ["bien-etre", "Mon bien-être", ".wellness-form-card"],
    ["recuperation", "Ma récupération", ".trend-card"], ["objectifs", "Mes objectifs", ".goal-card"],
    ["recommandations", "Mes recommandations", ".reco-card, .empty-state"], ["notifications", "Mes notifications", ".notification-list li, .empty-state"],
    ["assistant", "Coach Assistant", ".scope-list li"], ["parametres", "Paramètres", ".settings-card"],
  ];
  for (const [path, title, selector] of modules) {
    await nav(`/player/${path}`);
    const ok = await waitFor(`document.querySelector(".page-heading-row h1")?.innerText.startsWith(${JSON.stringify(title)}) && document.querySelectorAll(${JSON.stringify(selector)}).length > 0 && !document.querySelector(".error-card")`, 15000);
    check(`player: module ${path} charge avec donnees reelles`, ok);
    await sleep(600); await shot(`player-${path}.png`);
  }
  check("player: aucun module 'en preparation'", !(await ev(`!!document.querySelector(".module-empty-panel")`)));
  // Profil : champs officiels verrouilles
  await nav("/player/profil");
  check("player: fiche sportive verrouillee + champs personnels editables", await waitFor(`!!document.querySelector(".locked-tag") && !!document.querySelector('input[type="date"]:not([disabled])')`));
  // Statistiques : filtre competition
  await nav("/player/statistiques");
  await waitFor(`document.querySelectorAll(".stats-table tbody tr").length > 0`);
  const rowsBefore = await ev(`document.querySelectorAll(".stats-table tbody tr").length`);
  await setValue('input[aria-label="Date de début"]', "2099-01-01");
  check("player: filtre de periode applique (aucun match futur)", await waitFor(`!!document.querySelector(".empty-state") && !document.querySelector(".stats-table")`));
  await setValue('input[aria-label="Date de début"]', "");
  check("player: reinitialisation du filtre", await waitFor(`document.querySelectorAll(".stats-table tbody tr").length === ${rowsBefore}`));
  // Matchs : calendrier et fiche detaillee
  await nav("/player/matchs");
  await waitFor(`document.querySelectorAll(".match-row").length > 0`);
  await ev(`document.querySelector('.view-toggle button[aria-label="Vue calendrier"]').click()`);
  check("player: calendrier des matchs", await waitFor(`document.querySelectorAll(".month-day").length >= 28`));
  await ev(`document.querySelector('.view-toggle button[aria-label="Vue liste"]').click()`);
  await clickText(".tab", "Joués");
  await waitFor(`document.querySelectorAll(".match-row").length > 0`);
  await ev(`document.querySelector(".match-row").click()`);
  check("player: fiche match (mes stats + collectif sans autres joueurs)", await waitFor(`location.pathname.startsWith("/player/matchs/") && !!document.querySelector(".player-match-hero") && document.querySelectorAll(".mini-stat").length > 0`, 15000));
  await sleep(400); await shot("player-match-detail.png");
  // Questionnaire de bien-etre : saisie, enregistrement, persistance
  await nav("/player/bien-etre");
  await waitFor(`!!document.querySelector(".wellness-form-card")`);
  if (await ev(`!!document.querySelector(".wellness-done")`)) await clickText(".wellness-form-card button", "Modifier");
  await waitFor(`!!document.querySelector(".wellness-form")`);
  await setValue(".range-input", "7.5");
  await ev(`document.querySelectorAll(".scale-selector").forEach((g, i) => g.querySelectorAll(".scale-button")[[3, 2, 2, 3, 1, 3][i]].click())`);
  await setValue(".wellness-form textarea", "Test UI automatise");
  await sleep(150);
  check("player: apercu du score avant envoi", await ev(`document.querySelector(".wellness-preview").innerText.includes("/25")`));
  await ev(`document.querySelector('.wellness-form button[type="submit"]').click()`);
  check("player: questionnaire enregistre (confirmation)", await waitFor(`!!document.querySelector(".wellness-done") && !!document.querySelector(".toast-success")`, 10000));
  await sleep(300); await shot("player-wellness-saved.png");
  await go(`${B}/player/bien-etre`);
  check("player: questionnaire persiste apres actualisation", await waitFor(`!!document.querySelector(".wellness-done") && document.body.innerText.includes("Test UI automatise")`, 15000));
  // RPE (si une seance l'autorise) ; sinon le verrou est explique
  await nav("/player/entrainements");
  await waitFor(`document.querySelectorAll(".session-card").length > 0`);
  await clickText(".tab", "Historique");
  await sleep(300);
  if (await clickText(".session-card button", "RPE")) {
    await waitFor(`!!document.querySelector(".rpe-picker")`);
    await ev(`document.querySelectorAll(".rpe-button")[6].click()`);
    check("player: apercu sRPE dans la saisie RPE", await waitFor(`document.querySelector(".srpe-preview").innerText.includes("7 ×")`));
    await sleep(200); await shot("player-rpe.png");
    await clickText(".modal-footer button", "Enregistrer");
    check("player: RPE enregistre", await waitFor(`!document.querySelector(".rpe-picker") && document.body.innerText.includes("Mon RPE : 7/10")`, 10000));
  } else {
    check("player: saisie RPE verrouillee et expliquee", await ev(`document.querySelectorAll(".locked-hint").length > 0`));
  }
  // Objectifs : creation puis archivage
  await nav("/player/objectifs");
  await waitFor(`document.querySelectorAll(".goal-card").length > 0`);
  await clickText(".page-heading-actions button", "Nouvel objectif");
  await waitFor(`!!document.querySelector("#goal-form")`);
  await setValue('#goal-form input[maxlength="120"]', "Objectif test UI");
  await setValue('#goal-form input[inputmode="decimal"]', "80");
  await ev(`document.querySelector('button[form="goal-form"]').click()`);
  check("player: objectif cree", await waitFor(`!document.querySelector("#goal-form") && [...document.querySelectorAll(".goal-card h3")].some(h => h.innerText === "Objectif test UI")`, 10000));
  await ev(`[...document.querySelectorAll(".goal-card")].find(c => c.querySelector("h3").innerText === "Objectif test UI").querySelector('button[title="Archiver"]').click()`);
  await waitFor(`!!document.querySelector(".confirm-body, .modal")`);
  await clickText(".modal-footer button", "Archiver");
  check("player: objectif archive", await waitFor(`![...document.querySelectorAll(".goal-card h3")].some(h => h.innerText === "Objectif test UI")`, 10000));
  // Notifications : tout marquer comme lu
  await nav("/player/notifications");
  await waitFor(`!!document.querySelector(".notification-list li, .empty-state")`);
  await clickText(".page-heading-actions button", "Tout marquer");
  check("player: notifications marquees lues", await waitFor(`document.querySelectorAll(".notification-list li.is-unread").length === 0 && !document.querySelector(".notification-count")`, 10000));
  // Coach Assistant : FAB sans reponse simulee
  await ev(`document.querySelector(".coach-fab").click()`);
  check("player: Coach Assistant annonce le bloc IA", await waitFor(`document.querySelector(".coach-panel")?.innerText.includes("bloc IA")`));
  await ev(`document.querySelector(".coach-fab").click()`);
}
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
  check(`${role}: redirection automatique vers /${role}`, await waitFor(`location.pathname === "/${role}" && !!document.querySelector(".page-heading-row h1, .player-hero-card h1")`));
  if (role !== "player") check(`${role}: email reel affiche`, await waitFor(`document.body.innerText.includes(${JSON.stringify(creds[`${role.toUpperCase()}_EMAIL`].split("@")[0])})`));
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
  if (role === "player") await playerSpace();
  else {
    await ev(`history.pushState({}, "", "/${role}/profil"); dispatchEvent(new PopStateEvent("popstate"))`);
    check(`${role}: page profil`, await waitFor(`document.querySelector(".profile-card h2")?.innerText === ${JSON.stringify(creds[`${role.toUpperCase()}_EMAIL`].split("@")[0])}`));
  }
  await ev(`document.querySelector(".profile-trigger").click()`); await sleep(150);
  await ev(`document.querySelector(".signout-button").click()`);
  check(`${role}: deconnexion -> /login`, await waitFor(`location.pathname === "/login" && !sessionStorage.getItem("footperf_access_token")`));
}
// Second joueur : il voit son propre profil, jamais celui du premier.
await login("PLAYER2");
check("player2: tableau de bord personnel", await waitFor(`!!document.querySelector(".player-hero-card h1")`, 15000));
const name1 = playerName, name2 = await ev(`document.querySelector(".player-hero-card h1").innerText`);
check(`player2: identite differente du joueur 1 (${name2.trim()})`, !!name2 && name2 !== name1);
for (const path of ["profil", "performances", "matchs", "entrainements", "bien-etre", "recuperation", "objectifs", "recommandations", "notifications", "assistant", "parametres"]) {
  await nav(`/player/${path}`);
  check(`player2: module ${path} sans erreur`, await waitFor(`!!document.querySelector(".page-heading-row h1") && !document.querySelector(".inline-loader") && !document.querySelector(".error-card")`, 15000) && !(await ev(`document.body.innerText.includes(${JSON.stringify(name1.split(" ")[0])})`)));
}
await nav("/player/statistiques");
check("player2: aucune donnee du joueur 1 dans ses statistiques", await waitFor(`!!document.querySelector(".stats-table, .empty-state") && !document.body.innerText.includes(${JSON.stringify(name1.split(" ")[0])})`, 15000));
await ev(`document.querySelector(".profile-trigger").click()`); await sleep(150);
await ev(`document.querySelector(".signout-button").click()`);
await waitFor(`location.pathname === "/login"`);

await send("Emulation.setDeviceMetricsOverride", { width: 390, height: 844, deviceScaleFactor: 1, mobile: true });
await go(`${B}/login`); await sleep(800); await shot("login-mobile.png");
const apiCalls = apiRequests.filter(u => u.includes("/api/"));
const foreign = apiCalls.filter(u => !u.startsWith(API));
check(`navigateur : ${apiCalls.length} requetes API, toutes vers l API de test (8001)`, apiCalls.length > 0 && foreign.length === 0);
if (foreign.length) console.log("Requetes hors environnement de test :", [...new Set(foreign)].slice(0, 5));
console.log(`\n${pass}/${total} verifications UI reussies`);
ws.close(); edge.kill();
process.exit(pass === total ? 0 : 1);
