// Страница в Chrome без окна. Микрофон поддельный: играет файл out/mic.wav (готовит tests/mic.py). Проходим весь путь: разговор, перебивание,
// отметки, окна, журнал, схема, «Проверь сам», оба языка, телефон и ПК, светлая и тёмная.
// Сервер запускать с LT_MARKS=out/test_marks LT_JOURNAL=out/test_journal — иначе проверка попадёт к настоящим записям.     node tests/browser.mjs [часть: talk pages cloud]
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
const PART = process.argv.slice(2), part = p => !PART.length || PART.includes(p), port = 9300 + Math.floor(Math.random() * 600), dir = mkdtempSync(join(tmpdir(), "lt-")), PAGE = process.env.LT_URL || "http://127.0.0.1:8791/";
const chrome = process.env.CHROME || ["/opt/pw-browsers/chromium", "C:/Program Files/Google/Chrome/Application/chrome.exe"].find(existsSync) || "google-chrome";
const ch = spawn(chrome, ["--headless=new", ...(process.platform === "linux" ? ["--no-sandbox"] : []), `--remote-debugging-port=${port}`, `--user-data-dir=${dir}`, "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${resolve("out/mic.wav")}%noloop`, "--autoplay-policy=no-user-gesture-required", "--mute-audio", "--window-size=390,844", "about:blank"], { stdio: "ignore" });
let ws, id = 0, code = 0; const wait = new Map(), errs = [], sleep = ms => new Promise(r => setTimeout(r, ms)), ok = (n, v, x = "") => { console.log(v ? "✓" : "✗", n, x); if (!v) code = 1; };
const send = (method, params = {}) => new Promise((yes, no) => { const i = ++id; wait.set(i, [yes, no]); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async x => { const r = await send("Runtime.evaluate", { expression: x, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
const until = async (x, s, what) => { for (let i = 0; i < s * 10; i++) { if (await js(`!!(${x})`)) return; await sleep(100); } throw new Error(`не дождался: ${what}; на странице: ${await js(`$("#state").textContent`)}`); };
const size = (w, h = 844) => send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: w < 600 }), theme = v => send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: v }] });
const shot = async n => { await sleep(350); writeFileSync(`out/page_${n}.png`, Buffer.from((await send("Page.captureScreenshot", { format: "png" })).data, "base64")); };
const go = async h => { await js(`location.hash=${JSON.stringify(h)}`); await sleep(250); }, back = async () => { await js(`history.back()`); await sleep(250); }, open = () => js(`document.querySelectorAll("dialog[open]").length`);
const press = t => js(`[...document.querySelectorAll("dialog[open] button, main:not([hidden]) button, #dock button")].reverse().find(b => b.textContent.includes(${JSON.stringify(t)}) && b.offsetParent).click()`);
const pick = (q, v) => js(`document.querySelector('${q} input[value="${v}"]').click()`);

async function talk() {
  await pick("#modes", "fix"); await js(`$("#call").click()`); await until(`T.vad`, 20, "микрофон"); const t0 = Date.now(), at = () => ((Date.now() - t0) / 1000).toFixed(1) + " с";
  ok("разговор начат, разделы спрятаны", await js(`getComputedStyle($("#tabs")).display === "none"`));
  ok("режим, язык, придирчивость, темп и голос на виду", (await js(`[...$$("#modes, #tune .cell")].filter(x => x.offsetParent && x.getBoundingClientRect().bottom <= innerHeight).length`)) === 5);
  await until(`$(".me p button.error")`, 40, "ошибка в реплике"); ok("ударение поймано", await js(`/звони\\u0301т/.test($(".me .note").textContent)`), at() + ": " + await js(`$(".me .note").textContent`));
  await until(`T.speaking`, 25, "репетитор заговорил"); ok("репетитор ответил голосом", true, at()); await shot("talk_light"); await theme("dark"); await shot("talk_dark"); await theme("light");
  await until(`$(".bot.cut")`, 30, "перебивание"); ok("перебивание: репетитор замолчал", true, at());
  await until(`T.rows.length >= 2 && T.rows[1].ms && !T.abort && !T.speaking`, 45, "ответ на вторую реплику"); ok("ответ после перебивания", true, at()); console.log(await js(`$("#log").innerText`));
  await js(`$(".me p button.error").click()`); ok("окно слова открылось", (await open()) === 1); await press("верно"); await until(`$("dialog [aria-pressed=true]")`, 5, "отметка");
  ok("отметка «верно» сохранена", (await js(`fetch("api/marks?lang=ru").then(r => r.json()).then(m => m.n)`)) > 0); await shot("word"); await back(); ok("«назад» закрывает окно", !(await open()));
  await press("не то"); await until(`[...$$(".bot button")].some(b => b.textContent.startsWith("отмечено"))`, 5, "«не то»"); ok("«не то» отмечено", true);
  await js(`$("#call").click()`); await until(`$("dialog[open]")`, 5, "итоги"); ok("разговор закончен, итоги показаны", await js(`!T.vad && $("dialog h2").textContent === "Что поправить"`)); await shot("summary");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 }); await sleep(300); ok("Esc закрывает окно", !(await open()));
  await go("journal"); await until(`$(".talks button")`, 5, "журнал"); await shot("journal"); await js(`$(".talks button").click()`); await until(`$("dialog .diary article")`, 5, "беседа");
  ok("беседа в журнале, с отметкой", await js(`!!$('dialog .diary [aria-pressed=true]')`)); await shot("diary"); await back();
}
async function pages(c) {
  await go("talk"); await pick("#tune", c);
  for (const v of ["do", "cost", "case"]) { await go("how"); await pick("#how .seg", v); await sleep(100); ok(`${c}: схема «${v}», 8 станций`, (await js(`$$(".stop").length`)) === 8); if (c === "ru") await shot("how_" + v); }
  await js(`$$(".stop button")[6].click()`); await sleep(200); ok(c + ": выбор модели в окне станции", (await js(`$$("dialog .model").length`)) > 5); if (c === "ru") await shot("models"); await back();
  await go("try/sounds"); await js(`$("#demo").value = $("#demo").options[1].value; $("#demo").onchange({ target: $("#demo") })`); await until(`$("#try .words")`, 40, "разбор примера");
  ok(c + ": пример с ошибкой помечен", await js(`!!$("#try .fact.error")`), await js(`$("#try .fact.error")?.innerText.split("\\n")[0]`)); await shot("sounds_" + c);
  for (const w of [1200, 390, 320]) for (const s of ["talk", "try/stt", "try/guess", "try/sounds", "try/talk", "try/voice", "how", "journal"]) { await size(w, 800); await go(s); const v = await js(`document.documentElement.scrollWidth - innerWidth`); if (v > 0) ok(`${c} ${s} на ${w}: вбок не прокручивается`, false, v + " px"); }
  await size(390);
}
async function cloud() {     // этапы, которым нужно облако
  await go("try/guess"); await press("Проверить"); await until(`$("#try .res")`, 15, "догадка"); ok("догадка с причиной", await js(`!!$("#try .res .yes, #try .res .no")`), await js(`$("#try .res").innerText.replace(/\\n/g, " ")`)); await shot("guess");
  for (const s of ["talk", "voice"]) {
    await go("try/" + s); await press(s === "talk" ? "Спросить двоих" : "Озвучить"); await until(`[...$$("#try button")].some(b => b.textContent === "Первый лучше")`, 30, "два ответа: " + s);
    ok(s + ": имена до выбора спрятаны", await js(`$(".duel h3").textContent === "Первый"`)); await press("Первый лучше"); await until(`$(".duel h3").textContent !== "Первый" && $("#try table")`, 5, "рейтинг");
    ok(s + ": выбор попал в рейтинг", true, await js(`$("#try table").innerText.replace(/\\s+/g, " ")`)); await shot("duel_" + s);
  }
}
try {
  let t; for (let i = 0; i < 50 && !t; i++) { await sleep(200); t = await fetch(`http://127.0.0.1:${port}/json`).then(r => r.json()).then(l => l.find(p => p.type === "page")).catch(() => 0); }
  ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  ws.onmessage = m => {
    const d = JSON.parse(m.data); if (d.id) { const [a, b] = wait.get(d.id); wait.delete(d.id); d.error ? b(new Error(d.error.message)) : a(d.result); }
    if (d.method === "Runtime.exceptionThrown") errs.push(d.params.exceptionDetails.exception?.description); if (d.method === "Log.entryAdded" && d.params.entry.level === "error") errs.push(d.params.entry.text + " " + (d.params.entry.url || ""));
  };
  for (const x of ["Runtime", "Log", "Page"]) await send(x + ".enable"); await size(390); await theme("light"); await send("Page.navigate", { url: PAGE }); await sleep(500); await until(`document.body.dataset.ready`, 15, "настройки");
  if (part("talk")) await talk(); if (part("pages")) { await pages("ru"); await pages("cs"); } if (part("cloud")) await cloud();
  ok("ошибок в консоли нет", !errs.length, errs.slice(0, 4).join("\n"));
} catch (e) { ok("тест дошёл до конца", false, e.message + "\n" + errs.join("\n")); await shot("fail").catch(() => {}); } finally { ch.kill(); process.exit(code); }
