// Captures des six tableaux de bord (environnement de TEST uniquement).
// Usage (depuis la racine) : node scripts/ui_screenshots.mjs <dossier> [theme=light|dark|both]
// Resolutions : 1366x768 et 1920x1080 (pleine page). Pre-requis : API 8001 + frontend 5174.
// Garde-fous identiques au smoke UI : refus si l API n est pas une instance de test,
// identifiants lus uniquement dans backend/.env.test.demo.
import { spawn } from "node:child_process";
import { readFileSync, mkdtempSync, mkdirSync, writeFileSync, existsSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const API = "http://127.0.0.1:8001/api";
const B = "http://127.0.0.1:5174";
const outDir = process.argv[2];
const themeArg = process.argv[3] ?? "light";
if (!outDir) { console.error("Usage : node scripts/ui_screenshots.mjs <dossier> [light|dark|both]"); process.exit(2); }
const credsPath = "backend/.env.test.demo";
if (!existsSync(credsPath)) { console.error("Refus : backend/.env.test.demo absent."); process.exit(2); }
let health = null;
try { health = await (await fetch(`${API}/health`)).json(); } catch { /* absente */ }
if (health?.environment !== "test") { console.error(`Refus : ${API} n est pas une instance de TEST.`); process.exit(2); }
mkdirSync(outDir, { recursive: true });
const creds = Object.fromEntries(readFileSync(credsPath, "utf8").split(/\r?\n/).filter(l => l.includes("=") && !l.startsWith("#")).map(l => [l.slice(0, l.indexOf("=")), l.slice(l.indexOf("=") + 1)]));
const edge = spawn("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe", ["--headless=new", "--remote-debugging-port=9334", "--window-size=1920,1080", `--user-data-dir=${mkdtempSync(join(tmpdir(), "edge-shots-"))}`, "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let target;
for (let i = 0; i < 40 && !target; i++) { try { target = (await (await fetch("http://127.0.0.1:9334/json")).json()).find(t => t.type === "page"); } catch { await sleep(250); } }
const ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
let id = 0; const pending = new Map();
ws.onmessage = e => { const m = JSON.parse(e.data); if (pending.has(m.id)) { pending.get(m.id)(m); pending.delete(m.id); } };
const send = (method, params = {}) => new Promise(r => { const i = ++id; pending.set(i, r); ws.send(JSON.stringify({ id: i, method, params })); });
const ev = async expr => (await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true })).result?.result?.value;
const waitFor = async (expr, ms = 15000) => { for (let t = 0; t < ms; t += 200) { if (await ev(expr)) return true; await sleep(200); } return false; };
const setValue = (selector, value) => ev(`(() => { const el = document.querySelector(${JSON.stringify(selector)}); if (!el) return false; Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(el, ${JSON.stringify(value)}); el.dispatchEvent(new Event("input", { bubbles: true })); return true; })()`);
await send("Page.enable");
await send("Network.enable");

const accounts = [["admin", "ADMIN"], ["player", "PLAYER"], ["coach", "STAFF"], ["prepa", "STAFF_PHYSICAL"], ["analyste", "STAFF_ANALYST"], ["medical", "STAFF_MEDICAL"]];
const sizes = process.env.SIZES === "small" ? [[1366, 768]] : process.env.SIZES === "responsive" ? [[390, 844], [820, 1180]] : [[1366, 768], [1920, 1080]];
const only = process.env.ONLY ? process.env.ONLY.split(",") : null;
const themes = themeArg === "both" ? ["light", "dark"] : [themeArg];

async function shot(name, width, height) {
  await send("Emulation.setDeviceMetricsOverride", { width, height, deviceScaleFactor: 1, mobile: false });
  await sleep(900);
  // debordement horizontal de la page (hors conteneurs a defilement volontaire : tableaux, onglets)
  const overflow = await ev(`document.documentElement.scrollWidth - window.innerWidth`);
  console.log(JSON.stringify({ overflow_check: name, width, page_overflow_px: overflow }));
  const fullHeight = Math.min(await ev(`Math.max(document.documentElement.scrollHeight, ${height})`), 4200);
  await send("Emulation.setDeviceMetricsOverride", { width, height: fullHeight, deviceScaleFactor: 1, mobile: false });
  await sleep(900);
  const r = await send("Page.captureScreenshot", { format: "png" });
  writeFileSync(join(outDir, name), Buffer.from(r.result.data, "base64"));
  console.log("capture", name);
}

for (const theme of themes) {
  for (const [slug, prefix] of accounts.filter(([s]) => !only || only.includes(s))) {
    await send("Emulation.setDeviceMetricsOverride", { width: 1440, height: 900, deviceScaleFactor: 1, mobile: false });
    await send("Page.navigate", { url: `${B}/login` });
    await waitFor(`!!document.querySelector("#email")`);
    await ev(`localStorage.setItem("footperf.theme", ${JSON.stringify(theme)})`);
    await send("Page.reload"); await sleep(600); await waitFor(`!!document.querySelector("#email")`);
    await setValue("#email", creds[`${prefix}_EMAIL`]); await setValue("#password", creds[`${prefix}_PASSWORD`]);
    await ev(`document.querySelector(".login-submit").click()`);
    if (!(await waitFor(`location.pathname !== "/login"`))) { console.error("connexion impossible", slug); continue; }
    await waitFor(`document.querySelectorAll("canvas").length > 0 || !!document.querySelector(".empty-state")`, 20000);
    await sleep(2500);
    for (const [w, h] of sizes) await shot(`${slug}-${w}x${h}${themes.length > 1 || theme === "dark" ? `-${theme}` : ""}.png`, w, h);
    // Pages secondaires facultatives : PAGES=equipes,joueurs (relatives a l'espace du role).
    for (const page of (process.env.PAGES ? process.env.PAGES.split(",") : [])) {
      const role = slug === "admin" ? "admin" : slug === "player" ? "player" : "staff";
      await send("Emulation.setDeviceMetricsOverride", { width: 1366, height: 768, deviceScaleFactor: 1, mobile: false });
      await ev(`history.pushState({}, "", "/${role}/${page}"); dispatchEvent(new PopStateEvent("popstate"))`);
      await waitFor(`!!document.querySelector(".page-heading-row h1, .dash-hero h1") && !document.querySelector(".inline-loader")`, 15000);
      await sleep(1800);
      await shot(`${slug}-page-${page.replace(/\//g, "_")}-${theme}.png`, 1366, 768);
    }
    await ev(`localStorage.clear(); sessionStorage.clear()`);
    await send("Network.clearBrowserCookies");
  }
}
ws.close(); edge.kill();
process.exit(0);
