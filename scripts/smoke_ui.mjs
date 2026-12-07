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
  if (role === "admin") check("admin: KPI PostgreSQL affiches", await waitFor(`document.querySelectorAll(".kpi-value").length === 4 && [...document.querySelectorAll(".recent-list li")].length >= 3`));
  if (role === "admin") check("admin: graphique ECharts rendu", await waitFor(`!!document.querySelector(".chart-wrap canvas")`, 20000));
  await sleep(600); await shot(`${role}-dashboard.png`);
  for (const other of ["admin", "staff", "player"].filter(r => r !== role)) {
    await ev(`history.pushState({}, "", "/${other}"); dispatchEvent(new PopStateEvent("popstate"))`);
    check(`${role}: acces /${other} refuse -> /${role}`, await waitFor(`location.pathname === "/${role}"`));
  }
  if (role === "admin") {
    await ev(`history.pushState({}, "", "/admin/utilisateurs"); dispatchEvent(new PopStateEvent("popstate"))`);
    check("admin: liste utilisateurs PostgreSQL", await waitFor(`document.querySelectorAll(".data-table tbody tr").length === 3`));
    await sleep(300); await shot("admin-users.png");
  } else {
    await ev(`history.pushState({}, "", "/${role}/utilisateurs"); dispatchEvent(new PopStateEvent("popstate"))`);
    check(`${role}: module admin /${role}/utilisateurs refuse`, await waitFor(`location.pathname === "/${role}"`));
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
