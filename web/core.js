"use strict";
/* Основа: узлы, настройки человека и папки, окна, звук, разделы. */
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
function h(tag, a, ...kids) {     // h("button", {class: "x", onclick: f}, "текст", узел)
  const e = document.createElement(tag); if (typeof a === "string") a = { class: a };
  for (const [k, v] of Object.entries(a || {})) { if (k.startsWith("aria-") && typeof v === "boolean") { e.setAttribute(k, v); continue; } if (v == null || v === false) continue; if (k.startsWith("on")) e[k] = v; else if (k === "class") e.className = v; else if (k === "value") e.value = v; else e.setAttribute(k, v === true ? "" : v); }
  e.append(...kids.flat().filter(x => x != null && x !== false)); return e;
}
const fill = (e, ...kids) => e.replaceChildren(...kids.flat().filter(x => x != null && x !== false));     // заменить всё внутри; пустое пропускаем
const num = (x, n) => (n == null ? String(x) : (+x).toFixed(n)).replace(".", ","), usd = x => "$" + num(x, x && x < .01 ? 4 : 2), money = x => x == null ? "цены нет" : x && x < .1 ? "$" + num(x, 3) : "$" + num(x, 2);
const plural = (n, a, b, c) => n + " " + (n % 10 === 1 && n % 100 !== 11 ? a : n % 10 > 1 && n % 10 < 5 && (n % 100 < 10 || n % 100 > 20) ? b : c);
const when = at => { const d = new Date(at * 1000), days = Math.round((new Date().setHours(0, 0, 0, 0) - new Date(at * 1000).setHours(0, 0, 0, 0)) / 864e5), t = d.toLocaleTimeString("ru", { hour: "2-digit", minute: "2-digit" }); return days === 0 ? "сегодня в " + t : days === 1 ? "вчера в " + t : d.toLocaleDateString("ru", { day: "numeric", month: "short", ...(d.getFullYear() !== new Date().getFullYear() && { year: "numeric" }) }) + " в " + t; };
let C, Q = {}, ME, ctx;

/* ---------- сервер ---------- */
const at = (url, q = {}) => { const u = new URL(url, document.baseURI); if (S.pair && !u.searchParams.has("pair")) u.searchParams.set("pair", S.pair); for (const [k, v] of Object.entries(q)) if (v != null) u.searchParams.set(k, v); return u.href; };
async function api(url, body, method) {
  const raw = body instanceof Blob, r = await fetch(at(url), body === undefined && !method ? {} : { method: method || "POST", body: raw ? body : body === undefined ? undefined : JSON.stringify(body) }).catch(e => { throw e.name === "AbortError" ? e : new Error("Нет связи с сервером"); });
  if (r.status === 401 && ME?.user) { ME = { site: true, user: null }; route(); }
  if (!r.ok) throw new Error(await r.text() || `Сервер ответил ${r.status}`); return r.json();
}

/* ---------- настройки: у человека общие, у папки (пары языков) свои; живут на сервере и одинаковы на всех устройствах ---------- */
const USER = { stt: null, guess: null, talk: null, pause: .8, log: true, tr: true, sold: {} }, FOLDER = { mode: "fix", pick: 1, rate: 0, scene: "cafe", level: "A2", voice: null };
const S = { pair: "", ...USER, ...FOLDER }, native = () => S.pair.split("-")[0], target = () => S.pair.split("-")[1];
let dirty = {}, saving;
function set(ch) {
  Object.assign(S, ch); for (const [k, v] of Object.entries(ch)) (dirty[k in USER ? "user" : "folder"] ??= {})[k] = v;
  clearTimeout(saving); saving = setTimeout(flush, 300); draw();
}
async function flush() { clearTimeout(saving); const d = dirty; dirty = {}; if (Object.keys(d).length) await api("api/prefs", d).catch(oops); }
async function enter(pair) {     // открыть папку: свои слова, записи и настройки
  if (pair && pair !== S.pair) { await flush(); if (T.vad) await finish(); fresh(true); await api(at("api/prefs", { pair }), { user: { pair } }); }
  ME = await api(at("api/me", pair ? { pair } : {})); if (!ME.user) return;
  for (const k in S) if (k in USER) S[k] = ME.prefs[k] ?? USER[k]; else if (k in FOLDER) S[k] = ME.folder[k] ?? FOLDER[k];
  S.pair = ME.pair; if (!C.langs[target()]) return enter(native() + "-" + Object.keys(C.langs)[0]);
  document.documentElement.style.setProperty("--n", ""); draw();
}

/* ---------- окна: закрываются жестом вниз, «назад», Esc и нажатием мимо ---------- */
const sheets = [];
function sheet(title, ...body) {
  const d = h("dialog", { class: "sheet", "aria-label": title, tabindex: "-1" }), head = h("header", {}, h("i", { class: "grip", "aria-hidden": "true" }), h("h2", {}, title), h("button", { class: "x", "aria-label": "Закрыть", onclick: () => history.back() }, "×")), box = h("div", "body", ...body);
  d.append(head, box); document.body.append(d); d.showModal(); d.focus(); sheets.push(d); history.pushState({ sheet: sheets.length }, "");
  d.addEventListener("cancel", e => { e.preventDefault(); history.back(); }); d.addEventListener("click", e => { if (e.target === d) history.back(); });
  let y0 = null; head.onpointerdown = e => { if (e.target.closest("button")) return; y0 = e.clientY; head.setPointerCapture(e.pointerId); }; head.onpointermove = e => { if (y0 != null) d.style.transform = `translateY(${Math.max(0, e.clientY - y0)}px)`; };
  head.onpointerup = head.onpointercancel = e => { if (y0 == null) return; const far = e.clientY - y0 > 80; y0 = null; if (far) history.back(); else d.style.transform = ""; };
  return box;
}
addEventListener("popstate", () => { const d = sheets.pop(); if (d) { d.close(); d.remove(); d.dispatchEvent(new Event("gone")); } else route(); });
const closeAll = then => { const n = sheets.length; if (n) history.go(-n); if (then) setTimeout(then, n ? 120 : 0); }, jump = to => closeAll(() => location.hash === "#" + to ? route() : location.hash = to);
const oops = e => sheet("Не получилось", h("p", {}, e.message || String(e)));
function sure(title, text, verb, act) { sheet(title, h("p", {}, text), h("div", "row", h("button", { class: "main bad", onclick: async () => { try { await act(); } catch (e) { return oops(e); } closeAll(route); } }, verb), h("button", { onclick: () => history.back() }, "Оставить"))); }
async function busy(b, f) { b.disabled = true; b.classList.add("busy"); try { return await f(); } catch (e) { oops(e); } finally { b.disabled = false; b.classList.remove("busy"); } }

/* ---------- звук ---------- */
const AC = () => { ctx ??= new AudioContext(); if (ctx.state === "suspended") ctx.resume(); return ctx; };
function wav(f32, sr = 16000) {
  const b = new DataView(new ArrayBuffer(44 + f32.length * 2)), s = (o, t) => [...t].forEach((c, i) => b.setUint8(o + i, c.charCodeAt(0)));
  s(0, "RIFF"); b.setUint32(4, 36 + f32.length * 2, true); s(8, "WAVEfmt "); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, 1, true);
  b.setUint32(24, sr, true); b.setUint32(28, sr * 2, true); b.setUint16(32, 2, true); b.setUint16(34, 16, true); s(36, "data"); b.setUint32(40, f32.length * 2, true);
  f32.forEach((v, i) => b.setInt16(44 + i * 2, Math.max(-1, Math.min(1, v)) * 32767, true)); return new Blob([b], { type: "audio/wav" });
}
let one;
async function play(url, from = 0, to) {     // url — адрес или готовые байты; → ждёт конца
  const c = AC(); let b = url; if (typeof url === "string") { const r = await fetch(at(url)); if (!r.ok) throw new Error(await r.text()); b = await r.arrayBuffer(); }
  const buf = await c.decodeAudioData(b.slice(0)); try { one?.stop(); } catch {} const s = one = c.createBufferSource(); s.buffer = buf; s.connect(c.destination); s.start(0, Math.max(0, from), to ? to - from : undefined); return new Promise(r => s.onended = r);
}
const ear = (url, text = "", ...cut) => h("button", { class: "ear" + (text ? "" : " bare"), "aria-label": text || "Послушать", onclick: e => { e.stopPropagation(); const b = e.currentTarget; b.classList.add("on"); play(typeof url === "function" ? url() : url, ...cut).catch(oops).finally(() => b.classList.remove("on")); } }, h("i", { "aria-hidden": "true" }), text);     // кнопка «послушать»
const bytes = s => Uint8Array.from(atob(s), x => x.charCodeAt(0)).buffer;
const sayUrl = (text, o = {}) => at("api/say", { lang: target(), voice: voice(), text, ...o });
const VENDOR = new URL("vendor/", document.baseURI).href;
const vadOptions = extra => ({ model: "v6", baseAssetPath: VENDOR, onnxWASMBasePath: VENDOR, preSpeechPadMs: 300, minSpeechMs: 250, positiveSpeechThreshold: .5, negativeSpeechThreshold: .35, submitUserSpeechOnPause: true, getStream: micStream, ...extra });
// встроенный браузер может не ответить на запрос микрофона вовсе — тогда не молчим
const micStream = () => !navigator.mediaDevices ? Promise.reject(new Error("Permission: нет HTTPS")) : Promise.race([navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, autoGainControl: true, noiseSuppression: true } }), new Promise((_, no) => setTimeout(() => no(new Error("Permission: нет ответа")), 15000))]);
const micError = e => /denied|NotAllowed|Permission/i.test(e.name + e.message) ? "Нет доступа к микрофону: разреши его для этой страницы. Он работает только на 127.0.0.1 или по HTTPS." : "Микрофон не включился: " + e.message;
let rec;     // одна фраза с микрофона: Promise с записью; повторный вызов останавливает
async function listen(say, onlevel) {
  if (rec) { rec(); return null; }
  AC(); say("Включаю микрофон…"); let v;
  try {
    return await new Promise(async (ok, no) => {
      try { v = await vad.MicVAD.new(vadOptions({ redemptionMs: 1100, startOnLoad: true, onFrameProcessed: p => onlevel?.(p.isSpeech), onSpeechStart: () => say("Слушаю…"), onVADMisfire: () => say("Слишком коротко, скажи ещё раз"), onSpeechEnd: a => ok(wav(a)) })); rec = async () => { await v.pause(); ok(null); }; say("Говори"); } catch (e) { no(new Error(micError(e))); }
    });
  } finally { rec = null; v?.destroy(); }
}
function micButton(label, done, st) {     // кнопка «Сказать»: слушает до паузы и отдаёт запись
  const b = h("button", { class: "main mic", onclick: async () => { try { const a = await listen(t => { st.textContent = t; b.textContent = "Стоп"; b.classList.add("live"); }); st.textContent = ""; b.textContent = label; b.classList.remove("live"); if (a) await busy(b, () => done(a)); } catch (e) { b.textContent = label; b.classList.remove("live"); st.textContent = e.message; } } }, label); return b;
}

/* ---------- маленькие части ---------- */
function seg(label, opts, value, on, cls = "") {     // полоска вариантов на обычных radio: работает и стрелками
  const name = "r" + Math.random().toString(36).slice(2), f = h("fieldset", "seg " + cls, h("legend", "sr", label));
  for (const [v, t, tip] of opts) f.append(h("label", { title: tip }, h("input", { type: "radio", name, value: v, checked: String(v) === String(value), onchange: () => on(v) }), h("span", {}, t))); return f;
}
function picks(label, opts, value, on) {     // список крупных вариантов: [значение, название, пояснение, справа]
  const name = "p" + Math.random().toString(36).slice(2);
  return h("fieldset", "picks", h("legend", "sr", label), opts.map(([v, t, d, r]) => h("label", {}, h("input", { type: "radio", name, checked: String(v) === String(value), onchange: () => on(v) }), h("span", {}, h("b", {}, t), d && h("small", {}, d)), r && h("em", {}, r))));
}
const opt = (t, ...x) => h("div", "opt", h("div", {}, t), ...x);
const table = (head, rows) => h("div", "t", h("table", {}, h("tr", {}, head.map(x => h("th", {}, x))), rows.map(r => h("tr", {}, r.map(x => h("td", {}, x))))));
const grade = s => s >= 85 ? "good" : s >= 60 ? "mid" : "low", ball = s => s == null ? "" : h("span", { class: "ball " + grade(s), title: `Точность ${s} из 100` }, s);
const refocus = (box, label) => [...box.querySelectorAll("fieldset")].find(f => f.querySelector("legend").textContent === label)?.querySelector("input:checked")?.focus({ preventScroll: true });     // раздел рисуется заново — клавиатура остаётся на той же полоске
const tint = c => C.langs[c]?.name || C.native[c] || c;

/* ---------- разделы ---------- */
const PAGES = { talk: "talk", words: "words", progress: "progress", inside: "inside", me: "me-page", login: "gate", join: "gate" };
function draw() {
  if (!C || !S.pair) return;
  fill($("#pair"), ...(native() === target() ? [h("b", {}, tint(target())), h("small", {}, "свой язык")] : [h("small", {}, tint(native())), h("i", { "aria-hidden": "true" }, "→"), h("b", {}, tint(target()))])); drawTalk();
}
function pairSheet() {
  let [n, t] = [native(), target()]; const b = sheet("Языки"), go = () => { closeAll(async () => { try { await enter(n + "-" + t); route(); } catch (e) { oops(e); } }); };
  const paint = () => fill(b, h("p", {}, "Говорить можно на обоих языках. Поправляю только тот, который ты учишь. Выбери одинаковые, чтобы оттачивать родной."),
    opt("Родной язык", seg("Родной язык", Object.entries(C.native).map(([k, v]) => [k, v]), n, v => { n = v; paint(); refocus(b, "Родной язык"); }, "chips")), opt("Учу", seg("Учу", Object.entries(C.langs).map(([k, v]) => [k, v.name]), t, v => { t = v; paint(); refocus(b, "Учу"); }, "chips")),
    h("button", { class: "main", disabled: n + "-" + t === S.pair, onclick: go }, n + "-" + t === S.pair ? "Эта папка открыта" : "Открыть"),
    ME.folders.length > 1 && h("div", {}, h("h3", {}, "Твои папки"), h("p", "dim", "У каждой пары свои слова, карточки, записи и настройки."), h("ul", "folders", ME.folders.map(f => { const [a, c] = f.pair.split("-"); return h("li", {}, h("button", { "aria-pressed": f.pair === S.pair, disabled: !C.langs[c], onclick: () => { [n, t] = [a, c]; go(); } }, h("b", {}, a === c ? tint(c) : `${tint(a)} → ${tint(c)}`), h("small", {}, `${plural(f.words, "слово", "слова", "слов")}, ${plural(f.said, "запись", "записи", "записей")}`))); }))));
  paint();
}
function route() {
  let [n, sub] = location.hash.slice(1).split("/"); if (!(n in PAGES)) n = "talk"; if (ME && !ME.user && n !== "join") n = "login"; if (ME?.user && PAGES[n] === "gate") n = "talk"; if (n !== "talk" && T.vad) finish();
  $$("main").forEach(m => m.hidden = m.id !== PAGES[n]); $("#dock").hidden = n !== "talk"; $("#top").hidden = PAGES[n] === "gate"; $$("#tabs a, #me").forEach(a => a.hash === "#" + n ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")); scrollTo(0, 0);
  ({ words: wordsPage, progress: progressPage, inside: insidePage, me: mePage, login: gatePage, join: gatePage })[n]?.(sub);
}
async function start() {
  try {
    ME = await api("api/me"); if (!ME.user) { route(); document.body.dataset.ready = 1; return; }
    [C, Q] = await Promise.all([api("api/config"), fetch("quality.json").then(r => r.ok ? r.json() : {}).catch(() => ({}))]); await enter();
  } catch (e) {
    $("#dock").hidden = $("#top").hidden = true; addEventListener("online", () => location.reload()); document.body.dataset.ready = 1;
    fill($("#hero"), h("h1", {}, "Нет связи"), h("p", {}, "Репетитор слушает и думает на сервере, поэтому без сети не разговаривает. Появится связь — откроюсь сам."), e.message !== "Нет связи с сервером" && h("p", "dim", e.message), h("button", { class: "main", onclick: () => location.reload() }, "Попробовать снова")); return;
  }
  $("#call").onclick = call; $("#fixes").onclick = summary; $("#pair").onclick = pairSheet; $("#addword").onclick = () => addSheet(); state("off"); route(); document.body.dataset.ready = 1;
}
addEventListener("pagehide", () => { if (Object.keys(dirty).length) navigator.sendBeacon(at("api/prefs"), JSON.stringify(dirty)); });
addEventListener("DOMContentLoaded", start);
if ("serviceWorker" in navigator && location.protocol === "https:") navigator.serviceWorker.register("sw.js").catch(() => {});
