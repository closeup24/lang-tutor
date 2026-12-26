// Страница в Chrome без окна. Микрофон поддельный: играет файл out/mic.wav (готовит tests/mic.py). Проходим весь путь: разговор, перебивание,
// отметки, окна, журнал, словарик, схема, «Проверь сам», все языки, телефон и ПК, светлая и тёмная.
// Сервер запускать с LT_HOME=out/test_home — иначе проверка попадёт к настоящим записям.     node tests/browser.mjs [часть: talk words pages cloud]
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
  await js(`set({ mode: "fix", pick: 1 })`); await js(`$("#call").click()`); await until(`T.vad`, 20, "микрофон"); const t0 = Date.now(), at = () => ((Date.now() - t0) / 1000).toFixed(1) + " с";
  ok("разговор начат, разделы спрятаны", await js(`getComputedStyle($("#tabs")).display === "none"`)); ok("режим, придирчивость, голос и собеседник под рукой", (await js(`$$("#chips .chip").length`)) === 6);
  await until(`$(".me .text button")`, 45, "ошибка в реплике"); ok("ударение поймано, серьёзность в баллах", await js(`/звони\u0301т/.test($(".me .note").textContent) && +$(".me .note i").textContent >= 80`), at() + ": " + await js(`$(".me .note").textContent`)); ok("голос нарисован, ошибка закрашена", await js(`$$(".me .wave path").length > 20 && !!$(".me .wave .error")`));
  await until(`T.speaking`, 25, "репетитор заговорил"); ok("репетитор ответил голосом", true, at()); await shot("talk_light"); await theme("dark"); await shot("talk_dark"); await theme("light");
  await js(`voiceSheet()`); await sleep(200); const v = await js(`voice()`); await js(`$$("dialog .one button[aria-pressed=false]")[0].click()`); ok("голос меняется на ходу", (await js(`voice()`)) !== v && await js(`!!T.vad`)); await back();
  await until(`$(".bot.cut")`, 30, "перебивание"); ok("перебивание: репетитор замолчал", true, at());
  await until(`T.rows.length >= 2 && T.rows[1].ms && !T.abort && !T.speaking`, 45, "ответ на вторую реплику"); ok("ответ после перебивания", true, at()); console.log(await js(`$("#log").innerText`));
  await js(`$(".me .text button").click()`); await sleep(200); ok("окно слова со шкалой", (await open()) === 1 && await js(`!!$("dialog .scale")`)); await shot("word"); await press("Второе мнение", "dialog button"); await until(`$("dialog .second b")`, 20, "второе мнение"); ok("второе мнение получено", true, await js(`$("dialog .second").textContent`)); await shot("second"); await back(); ok("«назад» закрывает окно", !(await open()));
  await press("придираешься"); await until(`[...$$(".me button")].some(b => b.textContent === "отмечено: зря")`, 5, "«зря»"); await press("не то"); await until(`[...$$(".bot button")].some(b => b.textContent.startsWith("отмечено"))`, 5, "«не то»"); ok("отметки сохранены", true);
  await js(`$(".me .text .w").click()`); await until(`$("dialog input")`, 5, "окно слова"); ok("любое слово можно взять в словарик", await js(`$("dialog input").value.length > 0`)); await back();
  await js(`$("#call").click()`); await until(`$("dialog[open]")`, 5, "итоги"); ok("разговор закончен, итоги показаны", await js(`!T.vad && $("dialog h2").textContent === "Что поправить"`)); await shot("summary");
  await send("Input.dispatchKeyEvent", { type: "keyDown", key: "Escape", code: "Escape", windowsVirtualKeyCode: 27 }); await sleep(300); ok("Esc закрывает окно", !(await open()));
  await go("inside"); ok("схема показывает последнюю реплику", (await js(`$$("#inside .track .lane i").length`)) >= 6); await shot("path");
  await go("progress/talks"); await until(`$(".talks button")`, 5, "беседы"); await js(`$(".talks button").click()`); await until(`$("dialog .diary article")`, 5, "беседа"); ok("беседа в журнале, с отметками", (await js(`$$('dialog .diary [aria-pressed=true]').length`)) >= 2); await shot("diary"); await back();
  await go("progress/stats"); await until(`$(".rank")`, 5, "статистика"); ok("слово с ошибкой попало в статистику", await js(`/звонит/i.test($(".rank").textContent)`)); await js(`[...$$(".rank button")].find(b => /звонит/i.test(b.textContent)).click()`); await until(`$("dialog .takes li")`, 5, "прошлые разы"); ok("у слова есть все прошлые разы с записью", await js(`!!$("dialog .takes .ear") && !!$("dialog .takes .ball")`)); await shot("takes"); await back();
}
async function words() {     // словарик: добавить, картинка, карточка, повторение
  await go("words"); await js(`Promise.all(W.map(w => api("api/words/" + w.id, undefined, "DELETE")))`); await js(`$("#words .add input").value = "молоко"; $("#words .add button").click()`); await until(`$("dialog .card .word")`, 25, "карточка"); await until(`$("dialog .tr2, dialog .ex")`, 10, "заполнение"); ok("карточка заполнилась сама", await js(`!!$("dialog .ipa") && !!$("dialog .ex")`), await js(`$("dialog .card").innerText.replace(/\\n+/g, " | ")`));
  await js(`$("dialog .picbox").click()`); await until(`$(".gallery img")`, 25, "картинки"); ok("картинки на выбор", (await js(`$$(".gallery img").length`)) >= 4, await js(`$$(".gallery img").length`)); await sleep(1500); await shot("gallery"); await js(`$(".gallery button").click()`); await until(`$$("dialog").length === 1 && $("dialog img.pic")`, 15, "выбранная картинка"); ok("картинка сохранена у нас", await js(`$("dialog img.pic").getAttribute("src").startsWith("api/picture/")`)); await sleep(400); await shot("card"); await back(); await sleep(300);
  await until(`$(".review")`, 5, "повторение"); await shot("words"); await js(`$(".review").click()`); await until(`$("dialog .front")`, 5, "карточка повторения"); await press("Показать"); await until(`$("dialog .know")`, 5, "ответ"); await shot("review"); await press("Помню"); await sleep(500); ok("повторение дошло до конца или к следующей", await js(`!!$("dialog .finish, dialog .front")`)); await back();
}
async function pages(c) {
  await js(`enter("ru-${c}")`); ok(c + ": папка открыта", (await js(`S.pair`)) === "ru-" + c);
  for (const v of ["time", "cost", "case"]) { await go("inside"); await js(`document.querySelector('#inside .seg input[value="${v}"]').click()`); await sleep(100); ok(`${c}: схема «${v}»`, (await js(`$$("#inside .track, #inside .case li").length`)) >= (v === "cost" ? 4 : 7)); if (c === "ru") await shot("inside_" + v); }
  await js(`brainSheet()`); await sleep(200); ok(c + ": список собеседников с ценой", (await js(`$$("dialog .model").length`)) > 5); if (c === "ru") await shot("models"); await back();
  await go("inside/sounds"); if (await js(`!!$("#demo")`)) { await js(`$("#demo").value = "0"; $("#demo").onchange({ target: $("#demo") })`); await until(`$("#inside .wordsrow")`, 40, "разбор примера"); ok(c + ": пример с ошибкой помечен", await js(`!!$("#inside .fact.error")`), await js(`$("#inside .fact.error")?.innerText.split("\\n")[0]`)); await shot("sounds_" + c); }
  await go("inside/agents"); await until(`$$("#inside .prompt").length === 6`, 5, "указания"); ok(c + ": указания видны дословно", true);
  for (const w of [1200, 390, 320]) for (const s of ["talk", "words", "progress", "progress/talks", "inside", "inside/agents", "inside/stt", "inside/guess", "inside/sounds", "inside/talk", "inside/voice", "me"]) { await size(w, 800); await go(s); const v = await js(`document.documentElement.scrollWidth - innerWidth`); if (v > 0) ok(`${c} ${s} на ${w}: вбок не прокручивается`, false, v + " px"); }
  await size(320); for (const f of ["pairSheet()", "voiceSheet()", "brainSheet()", "pickSheet()", "moreSheet()", "keySheet('X','X','','')"]) { await js(f); await sleep(80); const v = await js(`Math.max(...$$("dialog").map(d => d.scrollWidth - d.clientWidth))`); if (v > 0) ok(`${f} на 320: вбок не прокручивается`, false, v + " px"); await back(); } await size(390);
}
async function cloud() {     // этапы, которым нужно облако
  await js(`enter("ru-ru")`); await js(`brainSheet()`); await sleep(150); await js(`$("dialog .seller").click()`); await until(`$$("dialog .sellers label").length > 2`, 20, "поставщики"); await shot("sellers"); await js(`$$("dialog .sellers input")[1].click()`); await sleep(400); ok("поставщик выбран и показан", await js(`S.talk.includes("@") && !/самый быстрый/.test($("dialog .seller b").textContent)`), await js(`S.talk + ": " + $("dialog .seller").innerText.replace(/\\n/g, " ")`)); await back();
  await go("inside/guess"); await press("Проверить"); await until(`$("#inside .res")`, 15, "догадка"); ok("догадка с причиной", await js(`!!$("#inside .res .yes, #inside .res .no")`), await js(`$("#inside .res").innerText.replace(/\\n/g, " ")`));
  for (const s of ["talk", "voice"]) {
    await go("inside/" + s); await press(s === "talk" ? "Спросить двоих" : "Озвучить"); await until(`[...$$("#inside button")].some(b => b.textContent === "Первый лучше")`, 30, "два ответа: " + s);
    ok(s + ": имена до выбора спрятаны", await js(`$(".duel h3").textContent === "Первый"`)); await press("Первый лучше"); await until(`$(".duel h3").textContent !== "Первый" && $("#inside table")`, 5, "рейтинг"); ok(s + ": выбор попал в рейтинг", true, await js(`$("#inside table").innerText.replace(/\\s+/g, " ")`));
  }
  await js(`set({ talk: null, sold: {} })`); await sleep(500);
}
try {
  let t; for (let i = 0; i < 50 && !t; i++) { await sleep(200); t = await fetch(`http://127.0.0.1:${port}/json`).then(r => r.json()).then(l => l.find(p => p.type === "page")).catch(() => 0); }
  ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  ws.onmessage = m => {
    const d = JSON.parse(m.data); if (d.id) { const [a, b] = wait.get(d.id); wait.delete(d.id); d.error ? b(new Error(d.error.message)) : a(d.result); }
    if (d.method === "Runtime.exceptionThrown") errs.push(d.params.exceptionDetails.exception?.description); if (d.method === "Log.entryAdded" && d.params.entry.level === "error") errs.push(d.params.entry.text + " " + (d.params.entry.url || ""));
  };
  for (const x of ["Runtime", "Log", "Page"]) await send(x + ".enable"); await size(390); await theme("light"); await send("Page.navigate", { url: PAGE }); await sleep(500); await until(`document.body.dataset.ready`, 15, "настройки");
  await js(`enter("ru-ru")`); if (part("talk")) await talk(); if (part("words")) await words(); if (part("pages")) for (const c of await js(`Object.keys(C.langs)`)) await pages(c); if (part("cloud")) await cloud();
  ok("ошибок в консоли нет", !errs.length, errs.slice(0, 4).join("\n"));
} catch (e) { ok("тест дошёл до конца", false, e.message + "\n" + errs.join("\n")); await shot("fail").catch(() => {}); } finally { ch.kill(); process.exit(code); }
