// Звуки и тренировка в Chrome без окна. По умолчанию адреса api/drill, api/today и api/sample подменены примерами — сервер их не считает и денег не тратит.
//   node tests/drill.mjs            круг целиком: удача, «почти», третья неудача, тишина, «не разобрал», без рук и с касаниями, на слух, уход со страницы, ширины
//   node tests/drill.mjs mic        настоящий поиск речи по поддельному микрофону out/mic.wav (готовит tests/mic.py): микрофон открыт один раз
//   LT_REAL=1 node tests/drill.mjs mic   то же, но оценивает сервер; LT_MIC — своя запись вместо out/mic.wav
// Части (sounds lesson first trouble touch byEar offline widths empty silent mic; themes — только снимки) независимы: их можно гнать рядом, дав каждой свой LT_PORT=1, 2, 3…
// LT_JOIN — ссылка-приглашение: сначала завести человека на сайте со входом.
// LT_URL — адрес, LT_SHOTS — папка для снимков.
import { spawn } from "node:child_process";
import { existsSync, mkdirSync, mkdtempSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
const parts = process.argv.slice(2), part = parts.includes("mic") ? "mic" : parts.length ? "" : "all", REAL = process.env.LT_REAL, SHOTS = process.env.LT_SHOTS, PAGE = process.env.LT_URL || "http://127.0.0.1:8794/",
  port = 11620 + (+process.env.LT_PORT || 0), dir = mkdtempSync(join(tmpdir(), "lt-drill-"));
const chrome = process.env.CHROME || ["/opt/pw-browsers/chromium", "C:/Program Files/Google/Chrome/Application/chrome.exe"].find(existsSync) || "google-chrome";
const ch = spawn(chrome, ["--headless=new", ...(process.platform === "linux" ? ["--no-sandbox"] : []), `--remote-debugging-port=${port}`, `--user-data-dir=${dir}`, "--use-fake-ui-for-media-stream",
  "--use-fake-device-for-media-stream", `--use-file-for-fake-audio-capture=${resolve(process.env.LT_MIC || "out/mic.wav")}`, "--autoplay-policy=no-user-gesture-required", "--mute-audio", "about:blank"],
  { stdio: "ignore" });
let ws, id = 0, bad = 0; const wait = new Map(), errs = [], sleep = ms => new Promise(r => setTimeout(r, ms)), ok = (n, v, x = "") => { console.log(v ? "✓" : "✗", n, x); if (!v) bad = 1; };
const send = (method, params = {}) => new Promise((yes, no) => { const i = ++id; wait.set(i, [yes, no]); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async x => { const r = await send("Runtime.evaluate", { expression: x, awaitPromise: true, returnByValue: true, userGesture: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
const title = () => js(`document.querySelector(".dr-field h1")?.textContent || ""`), phase = () => js(`document.querySelector(".dr-field")?.dataset.phase || ""`);
const until = async (x, s, what) => { for (let i = 0; i < s * 20; i++) {
  if (await js(`!!(${x})`)) return true; await sleep(50); } throw new Error(`не дождался: ${what}; на экране «${await title()}» (${await phase()})`); };
const at = (p, s = 8) => until(`document.querySelector(".dr-field")?.dataset.phase === "${p}"`, s, p), press = k => js(`document.querySelector('#drill [data-k="${k}"]').click()`),
  go = async h => { await js(`location.hash = ${JSON.stringify(h)}`); await sleep(150); };
const size = (w, h = 844) => send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: SHOTS ? 2 : 1, mobile: w < 600 }),
  look = (v, calm) => send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: v }, { name: "prefers-reduced-motion", value: calm ? "reduce" : "no-preference" }] });
const shot = async n => { if (!SHOTS) return; mkdirSync(SHOTS, { recursive: true }); await sleep(1000);
  writeFileSync(join(SHOTS, n + ".png"), Buffer.from((await send("Page.captureScreenshot", { format: "png" })).data, "base64")); };

// Подмена сервера: D.next — очередь ответов на попытки; микрофон (кроме части mic) «говорит» сам, если D.talk
const stub = `(() => { const D = window.D = { posts: [], early: {}, ear: [], said: [], next: [], talk: true, mic: 0, open: 0 }, real = window.fetch,
  J = (x, s = 200) => new Response(JSON.stringify(x), { status: s, headers: { "Content-Type": "application/json" } });
  const L = [["č","č","čaj","чай",41,"твёрже русского «ч»"],["ř","ř","řeka","река",33,"«р» и «ж» сразу"],["ou","ou","mouka","мука",55,"«оу» одним звуком"],
    ["h","h","hora","гора",62,"звонкий выдох из горла"],["ť","ť","ťava","верблюд",70,"между «ть» и «кь»"],["ě","ě","město","город",74,"«е» с мягкостью перед ней"],
    ["š","š","škola","школа",88,"мягче русского «ш»"],["ž","ž","žena","женщина",91,"мягче русского «ж»"],["c","c","cena","цена",95,"как русское «ц»"],
    ["ch","ch","chléb","хлеб",79,"как русское «х»"],["á","á","káva","кофе",83,"тянем вдвое дольше"],["ů","ů","dům","дом",null,"долгое «у»"],["ď","ď","ďábel","чёрт",null,"между «дь» и «гь»"],
    ["ň","ň","kůň","конь",null,"как «нь»"]];
  const tone = sec => { const n = 16000 * sec | 0, f = new Float32Array(n).map((_, i) => Math.sin(i * .12) * .1), b = new DataView(new ArrayBuffer(44 + n * 2));
    [["RIFF",0],["WAVEfmt ",8],["data",36]].forEach(([t, o]) => [...t].forEach((c, i) => b.setUint8(o + i, c.charCodeAt(0)))); b.setUint32(4, 36 + n * 2, true); b.setUint32(16, 16, true); b.setUint16(20, 1, true);
    b.setUint16(22, 1, true); b.setUint32(24, 16000, true); b.setUint32(28, 32000, true); b.setUint16(32, 2, true); b.setUint16(34, 16, true); b.setUint32(40, n * 2, true);
    f.forEach((v, i) => b.setInt16(44 + i * 2, v * 32767, true)); return b.buffer; };
  const gum = navigator.mediaDevices?.getUserMedia.bind(navigator.mediaDevices); if (gum) navigator.mediaDevices.getUserMedia = async c => { if (D.asks) await new Promise(r => setTimeout(r, D.asks)); if (D.deny) throw new DOMException("Permission denied", "NotAllowedError"); const s = await gum(c); D.mic++; D.stream = s; return s; };
  navigator.permissions.query = async () => ({ state: D.perm || "granted" });
  ${REAL ? "return;" : ""}
  window.fetch = async (u, o = {}) => { const x = new URL(u?.url || u, document.baseURI), p = decodeURIComponent(x.pathname), q = x.searchParams;
    if (D.off && p.includes("/api/")) throw new TypeError("Failed to fetch");
    if (p.endsWith("/api/today")) return J({ sound: D.empty ? null : { id: "č", letter: "č", word: "černou", tr: "чёрный", level: 41, why: "вчера трижды вышло «ц»" }, words: { n: 3, list: [] }, last: null });
    if (p.endsWith("/api/drill")) return J({ clean: 75, sounds: L.map(([id, letter, word, tr, level, as]) => ({ id, letter, word, tr, level: D.empty ? null : level, as, best: level, tries: 3, last: 1766730000,
      due: false, hard: false })) });
    if (p.endsWith("/ear")) { D.ear.push(JSON.parse(o.body)); return J({}); }
    if (D.silent && (p.includes("/api/sample") || p.endsWith("/api/say"))) { D.said.push("нет: " + p); return new Response("нет образца", { status: 404 }); }
    if (p.includes("/api/sample") || p.includes("/api/voice/") || p.endsWith("/api/say")) { D.said.push([q.get("text") || p, q.get("v"), q.get("slow")].join("|")); return new Response(tone(D.long || .25)); }
    if (p.endsWith("/api/early")) { D.early[q.get("id")] = o.body.size; return J({}); }
    const m = p.match(/api\\/drill\\/(.+)$/); if (!m) return real(u, o);
    if (o.method === "POST") { D.posts.push({ text: q.get("text"), size: o.body?.size ?? D.early[q.get("early")], early: q.get("early") }); await new Promise(r => setTimeout(r, 150)); const r = D.next.shift() || { level: 88, got: true };
      if (r.fail) return new Response("Оценка сейчас недоступна", { status: 503 });
      return J({ heard: r.got ? "" : "ts", letter: r.got ? "" : "ц", mouth: r.got ? "" : "alveolar", tip: r.got ? "" : "Ещё слышно «ц». Сдвинь язык чуть назад и округли губы.", good: "Остальные звуки верные",
        from: .05, to: .2, others: r.got ? [{ letter: "ou", text: "нужно ou, прозвучало u", bad: 55 }] : [], turn: 813, unsure: false, ...r }); }
    const w = q.get("word"), S = [{ text: "če", kind: "part", hit: [0, 1] }, { text: "oči", kind: "part", hit: [1, 2] }, { text: "čaj", kind: "word", tr: "чай", hit: [0, 1] },
      { text: "čas", kind: "word", tr: "время", hit: [0, 1] }, { text: "včera", kind: "word", tr: "вчера", hit: [1, 2] }, { text: "Dám si černou kávu.", kind: "phrase", tr: "Я возьму чёрный кофе.", hit: [7, 8] }];
      if (w) S.unshift({ text: w, kind: "word", tr: "чёрный", hit: [0, 1] });
    return J({ id: "č", letter: "č", as: "твёрже русского «ч»", tip: "Кончик языка за бугорками, губы вперёд. Скажи «тш» одним звуком.", mouth: "post", voice: false, steps: S,
      heard: { c: { letter: "c", mouth: "alveolar", tip: "Это «ц»: сдвинь язык чуть назад и округли губы." } }, ear: [{ a: "čas", b: "cas", tr: "время" }, { a: "být", b: "byt", tr: "быть, а не «квартира»" }],
      takes: w && !D.empty ? [{ turn: 812, text: "černou", level: 41, at: 1766643600 }] : [] }); };
  ${part === "mic" ? "" : `addEventListener("DOMContentLoaded",
    () => { vad.MicVAD.new = async o => { let on = false, tm; await o.getStream(); D.open++;
    return { start: async () => { on = true; clearTimeout(tm); if (D.talk) tm = setTimeout(() => { if (!on) return; o.onSpeechStart();
    for (let i = 0; i < 6; i++) o.onFrameProcessed({ isSpeech: 1 }, new Float32Array(512).fill(.05)); tm = setTimeout(() => on && o.onSpeechEnd(new Float32Array(9600).fill(.02)), 250); }, 200); },
    setOptions() {}, pause: async () => { on = false; }, destroy: async () => { D.open--; on = false; } }; }; });`}
})();`;

async function sounds() {
  await go("#sounds"); await until(`document.querySelectorAll(".dr-tile").length === 14`, 5, "доска");
    ok("доска: три группы, сверху звук дня", await js(`document.querySelectorAll("#sounds h2").length === 3 && document.querySelector(".dr-first strong").textContent === "černou"`)); await shot("sounds");
}
async function lesson() {
  await js(`ME.keys.OPENROUTER_API_KEY = "свой"; D.next = [{ level: 58, got: false }, { level: 88, got: true }, { level: 81, got: true }, { level: 84, got: true }]; localStorage.removeItem("hands")`); const t0 = Date.now();
    await js(`document.querySelector("#sounds .primary").click()`); await at("sample");
    ok("слово из поправки — первым", await js(`document.querySelector(".dr-goal span").textContent === "černou" && document.querySelector(".dr-goal em").textContent === "č"`));
  await at("you"); ok("микрофон открыт", await js(`D.mic === 1`)); await at("think"); await at("almost");
    ok("«почти»: подсказка, разрез рта, обе записи, две литеры",
    await js(`/Ещё слышно «ц»/.test(document.querySelector(".dr-tip").textContent) && document.querySelectorAll(".dr-hear").length === 2 && document.querySelectorAll(".dr-steps b").length === 2`));
  await at("yes", 12); const said = await js(`D.said.slice()`); ok("маршрут короткий: слово, ещё слово, фраза", await js(`document.querySelectorAll(".dr-dots i").length === 3`));
    ok("после «почти» — своя запись и образец другим голосом", said.length >= 2 && said[0].split("|")[1] !== said[1].split("|")[1], said.join("  ")); await at("done", 25);
  ok("до конца без единого касания", true, `${((Date.now() - t0) / 1000).toFixed(1)} с, попыток ${await js(`D.posts.length`)}: ${await js(`D.posts.map(x => x.text).join(" → ")`)}`);
    ok("микрофон открывали один раз", await js(`D.mic === 1 && D.open === 1`)); await shot("done");
  await press("talk"); await until(`location.hash === "#talk"`, 3, "разговор"); await sleep(200);
    ok("ушли в разговор — микрофон отпущен", await js(`D.open === 0 && D.stream.getTracks().every(t => t.readyState === "ended")`));
}
async function first() {     // самый первый раз: спросили разрешение — и только потом образец; без ключа в разговор не зовём
  const line = () => js(`document.querySelector(".dr-line")?.textContent || ""`), key = await js(`ME.keys.OPENROUTER_API_KEY`), id = "#drill/" + encodeURIComponent("č");
  await js(`Object.assign(D, { perm: "prompt", asks: ${SHOTS ? 2500 : 900}, mic: 0, said: [], posts: [], next: [] }); ME.keys.OPENROUTER_API_KEY = ""; localStorage.removeItem("hands")`); await go(id); await at("allow", 3);
    ok("первый раз: «Нужен микрофон», образец молчит", (await title()) === "Нужен микрофон" && /Разрешить/.test(await line()) && await js(`document.querySelectorAll(".dr-acts button").length === 0`), await line()); await shot("allow");
  await at("sample", 5); ok("разрешили — звучит образец, микрофон один", await js(`D.mic === 1`)); ok("слог подписан", await js(`document.querySelector(".dr-tr").textContent === "слог"`), await js(`document.querySelector(".dr-goal").textContent`));
  await at("done", 30); ok("слово с плитки — первым из слов", await js(`D.posts[1].text === "čaj"`), await js(`D.posts.map(x => x.text).join(" → ")`));
    ok("конец без ключа: «На слух» и «Другой звук», в разговор не зовём", await js(`document.querySelector(".dr-acts").textContent === "На слухДругой звук" && document.querySelector(".dr-acts .primary").dataset.k === "other"`)); await shot("done_nokey");
  await js(`Object.assign(D, { asks: 100, deny: true, said: [] })`); await go("#sounds"); await go(id); await until(`document.querySelector("dialog[open]")`, 5, "окно про микрофон");
    ok("отказ: где разрешить, без 127.0.0.1", await js(`(t => /запрещён/.test(t) && /Микрофон/.test(t) && /Попробовать снова/.test(t) && !/127|HTTPS/.test(t))(document.querySelector("dialog").textContent)`), await js(`document.querySelector("dialog p").textContent`)); await shot("denied");
  await js(`D.deny = false; D.perm = "granted"; document.querySelector("dialog .primary").click()`); await at("you", 6); ok("«Попробовать снова» продолжает", await js(`!document.querySelector("dialog[open]")`));
  await go("#sounds"); await sleep(200); ok("ушли — микрофон отпущен", await js(`D.open === 0 && D.stream.getTracks().every(t => t.readyState === "ended")`));
  await js(`Object.assign(D, { asks: 700, perm: "prompt" })`); await go(id); await at("allow", 3); await go("#sounds"); await sleep(1000); ok("ушли, не ответив, — микрофон не остаётся включённым", await js(`D.stream.getTracks().every(t => t.readyState === "ended")`));
  await js(`Object.assign(D, { perm: "", asks: 0, posts: [] }); ME.keys.OPENROUTER_API_KEY = ${JSON.stringify(key)}`);
}
async function offline() {     // пропала сеть: так и говорим, а не «образцов ещё нет»
  const lost = () => js(`document.querySelector(".dr-field h1").textContent === "Нет связи" && document.querySelector(".dr-acts").textContent === "Ещё раз" && !document.querySelector("dialog[open]")`), id = "#drill/" + encodeURIComponent("č");
  await go("#sounds"); await go(id + "/~ear"); await at("ask"); await js(`D.off = true`); await press("a"); await at("lost", 12); ok("на слух без сети: «Нет связи» и «Ещё раз»", await lost(), await js(`document.querySelector(".dr-line").textContent`)); await shot("lost");
  await js(`D.off = false`); await press("go"); await at("ask"); ok("сеть вернулась — упражнение продолжается", true);
  await js(`D.next = []`); await go("#sounds"); await go(id); await at("you"); await js(`D.off = true`); await at("lost", 12); ok("тренировка без сети — то же, без окна с ошибкой", await lost()); await js(`D.off = false`); await press("go"); await at("yes", 12); ok("«Ещё раз» — и дальше", true); await go("#sounds");
}
async function trouble() {
  await js(`Object.assign(D, { posts: [], said: [], mic: 0, next: [{ level: 30, got: false }, { level: 41, got: false }, { level: 52, got: false }, { level: 60, got: false }, { level: 60, got: false }, { level: 66, got: false }] })`); await go("#drill/" + encodeURIComponent("č") + "/" + encodeURIComponent("černou"));
  await until(`document.querySelector(".dr-field h1")?.textContent === "Давай проще"`, 30, "упрощение");
    ok("третья неудача: проще и медленнее", await js(`["če", "oči"].includes(document.querySelector(".dr-goal span").textContent) && document.querySelector('[data-k="slow"]').ariaPressed === "true"`));
    await at("later", 30); ok("ещё три — «оставим на завтра»", await js(`/Было 41, стало 66/.test(document.querySelector(".dr-line").textContent)`), await js(`document.querySelector(".dr-line").textContent`));
    await shot("later");
  await js(`Object.assign(D, { posts: [], next: [{ unsure: true, level: null }, { level: 90, got: true }] })`); await go("#sounds"); await go("#drill/" + encodeURIComponent("č")); await at("unsure", 10);
    ok("причины нет — «Не расслышал» и что сделать", (await title()) === "Не расслышал" && await js(`/громче/.test(document.querySelector(".dr-line").textContent)`)); await shot("quiet");
    await at("yes", 10); ok("«не расслышал» не считается попыткой", await js(`document.querySelectorAll(".dr-steps b").length === 1`)); await press("stop").catch(() => {});
  await js(`Object.assign(D, { posts: [], next: [1, 2, 3].map(() => ({ unsure: true, level: null, why: "other" })) })`); await go("#sounds"); await go("#drill/" + encodeURIComponent("č")); await at("unsure", 10);
    ok("другое слово — назвали нужное", (await title()) === "Другое слово?" && await js(`(w => document.querySelector(".dr-line").textContent === "Скажи только «" + w + "».")(document.querySelector(".dr-goal span").textContent)`)); await shot("other");
    await at("pause", 20); ok("третий раз подряд — пауза, что делать и «Дальше»", await js(`D.posts.length === 3 && /нажми «Дальше»/.test(document.querySelector(".dr-line").textContent) && document.querySelector('[data-k="go"]').textContent === "Дальше"`), await js(`document.querySelector(".dr-line").textContent`)); await shot("other_pause");
    await press("go"); await at("yes", 12); ok("«Дальше» — и подсказка на месте", await js(`!document.querySelector(".dr-line")`));
  await js(`D.next = [{ fail: true }]`); await go("#sounds"); await go("#drill/" + encodeURIComponent("č")); await until(`document.querySelector("dialog[open]")`, 10, "сообщение");
    ok("сервер не ответил — причина и пауза", (await phase()) === "pause" && await js(`/недоступна/.test(document.querySelector("dialog").textContent)`)); await js(`history.back()`); await sleep(300);
    ok("окно закрылось, тренировка на месте", (await phase()) === "pause");
  await js(`D.talk = false`); await go("#sounds"); await go("#drill/" + encodeURIComponent("č")); await at("hush", 14); await at("pause", 14); ok("тишина дважды — пауза, микрофон не слушает зря", true);
    await js(`D.talk = true`);
}
async function touch() {
  await js(`D.next = [{ level: 58, got: false }, { level: 88, got: true }]; D.posts = []`); await go("#sounds"); await go("#drill/" + encodeURIComponent("č")); await at("sample");
    await js(`document.querySelector(".dr-hands").click()`); await at("wait"); await sleep(700); ok("с касаниями: сам не слушает", (await phase()) === "wait"); await shot("wait"); await press("go");
    await at("almost"); await sleep(1500); ok("после «почти» ждёт", (await phase()) === "almost"); await shot("almost");
  await press("tip"); await until(`document.querySelector("dialog[open] .mouth")`, 3, "разрез рта"); await shot("mouth"); await js(`history.back()`); await sleep(300); await press("go");
    await until(`["sample", "wait", "you"].includes(document.querySelector(".dr-field").dataset.phase)`, 5, "дальше"); if ((await phase()) !== "you") { await at("wait"); await press("go"); } await at("yes");
    await shot("yes"); await press("go"); await at("wait"); ok("«дальше» ведёт на следующую ступень", await js(`["čaj", "čas", "včera"].includes(document.querySelector(".dr-goal span").textContent)`));
  await js(`document.querySelector(".dr-hands").click()`); await at("you", 4); ok("«без рук» включили — пошло само", true); await js(`document.querySelector(".dr-back").click()`);
    await until(`location.hash === "#sounds"`, 3, "назад"); await sleep(200); ok("назад — туда, откуда пришли; микрофон отпущен", await js(`D.open === 0`));
}
async function byEar() {
  await js(`Object.assign(D, { ear: [], mic: 0 })`); await go("#drill/" + encodeURIComponent("č") + "/~ear"); await at("ask"); await sleep(700); await shot("ear");
    ok("на слух: два ответа, микрофон не нужен", await js(`document.querySelectorAll(".dr-pair button").length === 2 && D.mic === 0`));
  for (let i = 0; i < 6; i++) { await at("ask"); await press(i === 1 ? "b" : "a"); await until(`["right", "wrong"].includes(document.querySelector(".dr-field").dataset.phase)`, 3, "ответ");
    if (i === 1) await shot("ear_answer"); await until(`["ask", "heard"].includes(document.querySelector(".dr-field").dataset.phase)`, 8, "следующий"); } await at("heard");
    ok("шесть раз — и к микрофону", await js(`D.ear.length === 6 && !!document.querySelector('[data-k="go"]')`), await js(`document.querySelector(".dr-line").textContent`)); await press("go"); await at("sample");
    ok("«теперь сказать» начинает тренировку", true);
}
async function empty() {     // новый человек: ни одного уровня
  await js(`D.empty = true`); for (const [w, t] of [[390, "light"], [390, "dark"], [1280, "light"], [1280, "dark"]]) {
    await size(w); await look(t); await go("#talk"); await go("#sounds"); await until(`document.querySelector(".dr-tile .none")`, 5, "пустая доска"); await shot(`empty_${w}_${t}`);
    ok(`пусто, ${w} ${t}: лишнего текста нет, языки ${w < 860 ? "сверху слева" : "в шапке сайта"}`,
      await js(`document.querySelector(".dr-all").innerText.startsWith("Ещё не звучали") && [...document.querySelectorAll(".pair")].filter(b => b.offsetParent).length === 1`)); }
  await js(`D.empty = false`); await size(390); await look("light");
}
async function silent() {     // ни образцов, ни ключей: слово на экране — и сразу слушаем
  await js(`Object.assign(D, { silent: true, said: [], posts: [], next: [{ level: 50, got: false }, { level: 88, got: true }, { level: 81, got: true }, { level: 84, got: true }] }); localStorage.removeItem("hands")`);
  await js(`window.LT_SEEN = []; new MutationObserver(() => { const f = document.querySelector(".dr-field"); if (f && LT_SEEN.at(-1) !== f.dataset.phase) LT_SEEN.push(f.dataset.phase); }).observe(document.querySelector("#drill"), { subtree: true, childList: true, attributes: true })`);
  await go("#drill/" + encodeURIComponent("č") + "/" + encodeURIComponent("černou")); await at("you");
    ok("без голоса: сразу «Скажи вслух», слово на месте, кнопок про образец нет",
    (await title()) === "Скажи вслух" && await js(`document.querySelector(".dr-goal span").textContent === "černou" && !document.querySelector('#drill [data-k="slow"], #drill [data-k="model"], .dr-goal svg')`));
  await at("almost"); await shot("silent_almost"); await at("done", 25);
    ok("дошли до конца, «Послушай» не обещали, окон с ошибкой нет", await js(`!LT_SEEN.includes("sample") && !LT_SEEN.includes("pause") && !document.querySelector("dialog[open]")`),
    await js(`LT_SEEN.filter(Boolean).join(" → ")`));
  ok("озвучку без ключей просили один раз", await js(`D.said.filter(x => x.endsWith("/say")).length === 1`)); await go("#sounds"); await go("#drill/" + encodeURIComponent("č") + "/~ear"); await at("mute");
    await shot("silent_ear"); ok("на слух: честно сказано, что слушать нечего, и кнопка «Сказать»", await js(`document.querySelector('#drill [data-k="go"]').textContent === "Сказать"`));
  await press("go"); await at("you"); ok("«Сказать» начинает тренировку", true); await js(`D.silent = false`);
}
async function themes() {     // снимки для просмотра глазами: 390 и 1280, светлая и тёмная
  await js(`localStorage.hands = "0"`); for (const [w, t] of [[390, "light"], [390, "dark"], [1280, "light"], [1280, "dark"]]) {
    await size(w); await look(t); await go("#sounds"); await until(`document.querySelector(".dr-tile")`, 5, "доска"); await shot(`sounds_${w}_${t}`);
    await js(`D.next = [{ level: 58, got: false }]`); await go("#drill/" + encodeURIComponent("č") + "/" + encodeURIComponent("černou")); await at("wait"); await press("go"); await at("almost");
      await shot(`almost_${w}_${t}`); }
  await go("#drill/" + encodeURIComponent("č") + "/~ear"); await at("ask"); await shot("ear_1280_dark"); await js(`localStorage.removeItem("hands")`); await size(390); await look("light"); ok("снимки сняты", true);
}
async function widths() {     // ничего вбок, касания от 44 px, крайние экраны
  const probe = `(() => { const box = document.querySelector("main:not([hidden])"), out = [];
    if (document.documentElement.scrollWidth > innerWidth) out.push("вбок " + (document.documentElement.scrollWidth - innerWidth));
    for (const e of box.querySelectorAll("a, button")) { const r = e.getBoundingClientRect(); if (r.width && (r.width < 43.5 || r.height < 43.5)) out.push("мало: " + e.className);
    if (r.right > innerWidth + 1 || r.left < -1) out.push("за краем: " + e.className); if (e.scrollWidth > e.clientWidth + 2) out.push("не влезло: " + e.className + " " + e.textContent);
    } const f = document.querySelector("#drill:not([hidden]) .dr-acts");
    if (f && innerWidth < 860 && f.getBoundingClientRect().bottom > innerHeight + 1) out.push("кнопки ниже экрана на " + Math.round(f.getBoundingClientRect().bottom - innerHeight)); return out.join("; "); })()`;
  await js(`localStorage.hands = "0"`); let n = 0; const bads = [];
  for (const [w, h] of [[320, 640], [360, 780], [390, 844], [768, 1024], [1280, 800]]) {
    await size(w, h); await look(w === 360 ? "dark" : "light", w === 768); await go("#sounds"); await until(`document.querySelector(".dr-tile")`, 5, "доска"); let r = await js(probe); n++;
    if (r) bads.push(`${w} звуки: ${r}`); if (await js("scrollY")) bads.push(w + " звуки: открылись прокрученными"); if (w === 360 || w === 1280) await shot("sounds_" + w);
    await js(`D.next = [{ level: 58, got: false }]`); await go("#drill/" + encodeURIComponent("č") + "/" + encodeURIComponent("černou")); await at("wait"); r = await js(probe); n++;
      if (r) bads.push(`${w} очередь: ${r}`); await press("go"); await at("almost"); r = await js(probe); n++; if (r) bads.push(`${w} почти: ${r}`); await shot("almost_" + w); }
  ok(`${n} экранов: ничего вбок, всё под палец, кнопки на экране`, !bads.length, bads.join("\n  ")); await js(`localStorage.removeItem("hands")`); await size(390); await look("light");
}
async function mic() {     // настоящий поиск речи: образец — пауза, потом та же дорожка снова живая
  await js(`D.next = [{ level: 50, got: false }, { level: 60, got: false }, { level: 88, got: true }]; localStorage.removeItem("hands"); D.long = .4`);
    await go("#drill/" + encodeURIComponent("č") + "/" + encodeURIComponent("černou")); let was = ""; const log = [];
  for (let i = 0; i < 400 && !(await js(`(window.LT_TRY = [...document.querySelectorAll(".dr-steps b")].length) >= 3 || document.querySelector(".dr-field")?.dataset.phase === "pause"`)); i++) {
    const t = `${await phase()}: ${await title()}`; if (t !== was) log.push(was = t); await sleep(100); }
  if (REAL) console.log("  " + log.join(" → ")); ok("дошли до двух попыток", await js(`LT_TRY >= 3`)); await shot("mic");
  ok("две фразы пойманы, микрофон открыт один раз", await js(`D.mic === 1`),
    REAL ? await js(`document.querySelector(".dr-steps").textContent`) : await js(`D.posts.map(p => p.text + " " + Math.round(p.size / 32000 * 10) / 10 + " с").join(", ")`));
  if (!REAL) ok("фраза уходит на паузе, попытка — уже без записи", await js(`D.posts.length > 1 && D.posts.every(p => p.early && p.size > 16000)`)); await go("#sounds"); await sleep(500);
    ok("ушли — дорожка закрыта", await js(`D.stream.getTracks().every(t => t.readyState === "ended")`));
}
try {
  for (let i = 0; i < 60 && !ws; i++) { await sleep(200); try {
    const t = (await (await fetch(`http://127.0.0.1:${port}/json`)).json()).find(x => x.type === "page"); ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r); } catch {} }
  ws.onmessage = m => { const d = JSON.parse(m.data); if (d.id) {
    const [y, n] = wait.get(d.id); wait.delete(d.id); d.error ? n(new Error(d.error.message)) : y(d.result);
    } else if (d.method === "Runtime.exceptionThrown") errs.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text); };
  await send("Runtime.enable"); await send("Page.enable"); await size(390); await look("light"); await send("Page.addScriptToEvaluateOnNewDocument", { source: stub });
    await send("Page.navigate", { url: PAGE + "#sounds" }); await until(`document.body?.dataset.ready`, 25, "страница готова");
  if (process.env.LT_JOIN) {
    await js(`api("api/join", { token: ${JSON.stringify(process.env.LT_JOIN.split("/").at(-1))}, name: "проверка-" + Date.now() % 1e6, password: crypto.randomUUID() })`); await send("Page.reload"); await sleep(1500);
      await until(`document.body?.dataset.ready && ME?.user`, 25, "вход");
  }
  for (const [n, f] of Object.entries(part === "mic" ? { mic } : { sounds, lesson, first, trouble, touch, byEar, offline, widths, empty, silent, ...(SHOTS && { themes }) })) if (!parts.length || parts.includes(n)) {
    try { await f(); } catch (e) { ok(n, false, e.message); } }
  ok("ошибок на странице нет", !errs.length, errs.join("\n"));
} catch (e) { ok("запуск", false, e.message); } finally { try { await send("Browser.close"); } catch {} ch.kill(); process.exit(bad); }
