// Страница в Chrome без окна. Микрофон поддельный: играет файл. Проверяем: разговор, перебивание, отметки, «Фраза» на двух языках, схему и качество.
// node tests/browser.mjs  (сервер должен работать, с LT_MARKS=out/marks_test — иначе проверочная отметка попадёт к настоящим; запись для микрофона готовит tests/mic.py)
import { spawn } from "node:child_process"; import { mkdtempSync, writeFileSync } from "node:fs"; import { tmpdir } from "node:os"; import { join, resolve } from "node:path";
const mic = resolve("out/mic.wav"), port = 9333, dir = mkdtempSync(join(tmpdir(), "lt-"));
const ch = spawn(process.env.CHROME || (process.platform === "win32" ? "C:/Program Files/Google/Chrome/Application/chrome.exe" : "google-chrome"), ["--headless=new", ...(process.platform === "linux" ? ["--no-sandbox"] : []), `--remote-debugging-port=${port}`, `--user-data-dir=${dir}`, "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${mic}%noloop`, "--autoplay-policy=no-user-gesture-required", "--mute-audio", "--window-size=1000,1100", "about:blank"], { stdio: "ignore" });
const sleep = ms => new Promise(r => setTimeout(r, ms)); let ws, id = 0; const wait = new Map(), errs = [];
const send = (method, params = {}) => new Promise((ok, no) => { const i = ++id; wait.set(i, [ok, no]); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async x => { const r = await send("Runtime.evaluate", { expression: x, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
const until = async (x, s, what) => { for (let i = 0; i < s * 10; i++) { if (await js(`!!(${x})`)) return; await sleep(100); } throw new Error("не дождался: " + what + " | состояние: " + await js(`$("#state").textContent+" / "+$("#pstat").textContent`)); };
const shot = async (n, w = 1000) => { await send("Emulation.setDeviceMetricsOverride", { width: w, height: 1100, deviceScaleFactor: 1, mobile: w < 600 }); const { data } = await send("Page.captureScreenshot", { format: "png" }); writeFileSync(`out/${n}.png`, Buffer.from(data, "base64")); };
let code = 0; const ok = (n, v, x = "") => { console.log(v ? "✓" : "✗", n, x); if (!v) code = 1; };
try {
  let t; for (let i = 0; i < 50 && !t; i++) { await sleep(200); t = await fetch(`http://127.0.0.1:${port}/json`).then(r => r.json()).then(l => l.find(p => p.type === "page")).catch(() => 0); }
  ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) { const [a, b] = wait.get(d.id); wait.delete(d.id); d.error ? b(new Error(d.error.message)) : a(d.result); } else if (d.method === "Runtime.exceptionThrown") errs.push(d.params.exceptionDetails.exception?.description); else if (d.method === "Log.entryAdded" && d.params.entry.level === "error") errs.push(d.params.entry.text + " " + (d.params.entry.url || "")); };
  await send("Runtime.enable"); await send("Log.enable"); await send("Page.enable"); await send("Page.navigate", { url: "http://127.0.0.1:8791/" }); await sleep(500); await until(`document.querySelectorAll("#demo option").length>1`, 15, "настройки");
  const tab = n => js(`document.querySelector('[data-tab=${n}]').click()`);
  await js(`$("#call").click()`); await until(`!!T.vad`, 20, "микрофон"); const t0 = Date.now(), at = () => ((Date.now() - t0) / 1000).toFixed(1) + " с";
  await until(`T.speaking`, 25, "репетитор заговорил"); ok("репетитор ответил голосом", true, at() + ": " + await js(`[...document.querySelectorAll(".me p")].map(x=>x.textContent).join(" | ")`));
  ok("ударение поймано", await js(`/звони\u0301т/.test($(".me .facts")?.textContent||"")`), await js(`$(".me .facts")?.textContent`));
  await js(`$(".me .mk button").click()`); await until(`$(".me .mk [aria-pressed=true]")`, 5, "отметка"); ok("отметка «верно» сохранена", (await js(`fetch("/api/marks?lang=ru").then(r=>r.json()).then(m=>m.n)`)) > 0);
  await until(`T.turn>=1 && !!document.querySelector('[data-cut="1"]')`, 25, "перебивание"); ok("перебивание: репетитор замолчал", await js(`!T.srcs.length`), at());
  await until(`T.turn>=2 && T.speaking`, 30, "ответ на вторую реплику"); await until(`document.querySelectorAll(".bot .ms").length>=1 && !T.abort`, 30, "конец ответа"); ok("ответ после перебивания", true, at());
  await shot("page_talk"); await shot("page_talk_phone", 390); console.log(await js(`$("#log").innerText.slice(0,1500)`)); await js(`$("#call").click()`); await sleep(300); ok("разговор закончен", await js(`!T.vad`));
  for (const c of ["ru", "cs"]) {
    await js(`document.querySelector('#langs [data-c=${c}]').click()`); await tab("phrase"); await js(`$("#demo").value="0"; $("#demo").onchange({target:$("#demo")})`); await until(`!$("#result").hidden`, 20, "разбор примера");
    ok(c + ": пример с ошибкой помечен", await js(`!!document.querySelector("#result .facts b.error")`), await js(`$("#result .facts").textContent`)); await shot(`page_phrase_${c}`);
    const snd = await js(`(async()=>{const o=[];const real=fetch;for(const b of document.querySelectorAll("#result .row button")){let u;window.fetch=x=>{u=x;return real(x)};b.click();await new Promise(r=>setTimeout(r,50));const r=await real(u);o.push(b.textContent+" "+r.status+" "+Math.round((await r.arrayBuffer()).byteLength/1000)+" КБ")}window.fetch=real;return o.join("; ")})()`);
    ok(c + ": кнопки звука отвечают", (snd.match(/ 200 /g) || []).length === (c === "cs" ? 3 : 2), snd);
    await tab("how"); ok(c + ": схема", (await js(`document.querySelectorAll("#how .node").length`)) === 8); await shot(`page_how_${c}`); await shot(`page_how_${c}_phone`, 390);
    await tab("quality"); await until(`$("#quality .bars")`, 5, "качество"); ok(c + ": качество", (await js(`document.querySelectorAll("#quality .bars i").length`)) > 5); await shot(`page_quality_${c}`); await shot(`page_quality_${c}_phone`, 390);
    for (const n of ["talk", "phrase", "how", "quality"]) for (const w of [1000, 390, 320]) { await tab(n); await send("Emulation.setDeviceMetricsOverride", { width: w, height: 900, deviceScaleFactor: 1, mobile: w < 600 }); const v = await js(`document.documentElement.scrollWidth-innerWidth`); if (v > 0) ok(`${c}: ${n}, ширина ${w}: прокрутка вбок`, false, v); }
  }
  ok("прокрутки вбок нет нигде", !code);
  ok("ошибок в консоли нет", !errs.length, errs.slice(0, 4).join("\n"));
} catch (e) { ok("тест дошёл до конца", false, e.message + "\n" + errs.join("\n")); await shot("page_fail").catch(() => {}); } finally { ch.kill(); process.exit(code); }
