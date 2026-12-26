"use strict";
/* Основа страницы и разговор. Остальные разделы — pages.js. */
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
function h(tag, a, ...kids) {     // h("button", {class: "x", onclick: f}, "текст", узел)
  const e = document.createElement(tag); if (typeof a === "string") a = { class: a };
  for (const [k, v] of Object.entries(a || {})) { if (v == null || v === false) continue; if (k.startsWith("on")) e[k] = v; else if (k === "class") e.className = v; else e.setAttribute(k, v === true ? "" : v); }
  e.append(...kids.flat().filter(x => x != null && x !== false)); return e;
}
let C, Q = {}, ctx;
const num = (x, n) => (n == null ? String(x) : (+x).toFixed(n)).replace(".", ","), usd = x => "$" + num(x, x < .01 && x ? 4 : x < 1 ? 2 : 2), plural = (n, a, b, c) => n + " " + (n % 10 === 1 && n % 100 !== 11 ? a : n % 10 > 1 && n % 10 < 5 && (n % 100 < 10 || n % 100 > 20) ? b : c);

/* ---------- выбор пользователя: живёт в этом браузере ---------- */
const S = Object.assign({ lang: "ru", mode: "fix", pick: 1, rate: 0, scene: "cafe", level: "A2", pause: .8, log: true, tr: true, voice: {}, stt: null, guess: null, talk: null }, JSON.parse(localStorage.lt || "{}"));
const save = () => localStorage.lt = JSON.stringify(S);
function set(ch) { Object.assign(S, ch); save(); draw(); }
const model = s => C.stages[s].find(m => m.id === S[s] && !m.need) || C.stages[s].find(m => m.best) || C.stages[s][0];
const voices = c => Object.entries(C.voices[c]).filter(([, v]) => !C.stages.voice.find(m => m.id === v.model).need), voice = (c = S.lang) => (voices(c).find(([k]) => k === S.voice[c]) || voices(c)[0])[0];
const RATE = { "-3": "совсем медленно", "-2": "медленно", "-1": "чуть медленнее", 0: "обычный", 1: "чуть быстрее", 2: "быстро" };

/* ---------- окна: закрываются жестом вниз, «назад», Esc и нажатием мимо ---------- */
const sheets = [];
function sheet(title, ...body) {
  const d = h("dialog", { class: "sheet", "aria-label": title }), head = h("header", {}, h("i", { class: "grip", "aria-hidden": "true" }), h("h2", {}, title), h("button", { class: "x", "aria-label": "Закрыть", onclick: () => history.back() }, "×"));
  d.append(head, h("div", "body", ...body)); document.body.append(d); d.showModal(); sheets.push(d); history.pushState({ sheet: sheets.length }, "");
  d.addEventListener("cancel", e => { e.preventDefault(); history.back(); }); d.addEventListener("click", e => { if (e.target === d) history.back(); });
  let y0 = null; head.onpointerdown = e => { if (e.target.closest("button")) return; y0 = e.clientY; head.setPointerCapture(e.pointerId); }; head.onpointermove = e => { if (y0 != null) d.style.transform = `translateY(${Math.max(0, e.clientY - y0)}px)`; };
  head.onpointerup = head.onpointercancel = e => { if (y0 == null) return; const far = e.clientY - y0 > 80; y0 = null; if (far) history.back(); else d.style.transform = ""; };
  return d.querySelector(".body");
}
addEventListener("popstate", () => { const d = sheets.pop(); if (d) { d.close(); d.remove(); } else route(); });
const oops = e => sheet("Не получилось", h("p", {}, e.message || String(e)));
async function api(url, opt) { const r = await fetch(url, opt); if (!r.ok) throw new Error(await r.text() || `Сервер ответил ${r.status}`); return r.json(); }

/* ---------- звук ---------- */
const AC = () => { ctx ??= new AudioContext(); if (ctx.state === "suspended") ctx.resume(); return ctx; };
function wav(f32, sr = 16000) {
  const b = new DataView(new ArrayBuffer(44 + f32.length * 2)), s = (o, t) => [...t].forEach((c, i) => b.setUint8(o + i, c.charCodeAt(0)));
  s(0, "RIFF"); b.setUint32(4, 36 + f32.length * 2, true); s(8, "WAVEfmt "); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, 1, true);
  b.setUint32(24, sr, true); b.setUint32(28, sr * 2, true); b.setUint16(32, 2, true); b.setUint16(34, 16, true); s(36, "data"); b.setUint32(40, f32.length * 2, true);
  f32.forEach((v, i) => b.setInt16(44 + i * 2, Math.max(-1, Math.min(1, v)) * 32767, true)); return new Blob([b], { type: "audio/wav" });
}
let one;
async function play(url, from = 0, to) {     // url — адрес или готовые байты
  const c = AC(); let b = url; if (typeof url === "string") { const r = await fetch(url); if (!r.ok) throw new Error(await r.text()); b = await r.arrayBuffer(); }
  const buf = await c.decodeAudioData(b.slice(0)); try { one?.stop(); } catch {} one = c.createBufferSource(); one.buffer = buf; one.connect(c.destination); one.start(0, Math.max(0, from), to ? to - from : undefined);
}
const bytes = s => Uint8Array.from(atob(s), x => x.charCodeAt(0)).buffer;
const sayUrl = (t, c = S.lang) => `api/say?lang=${c}&voice=${voice(c)}&text=${encodeURIComponent(t)}`;
const VENDOR = new URL("vendor/", document.baseURI).href;
const vadOptions = extra => ({ model: "v6", baseAssetPath: VENDOR, onnxWASMBasePath: VENDOR, preSpeechPadMs: 300, minSpeechMs: 250, positiveSpeechThreshold: .5, negativeSpeechThreshold: .35, submitUserSpeechOnPause: true, getStream: micStream, ...extra });
// встроенный браузер может не ответить на запрос микрофона вовсе — тогда не молчим
const micStream = () => !navigator.mediaDevices ? Promise.reject(new Error("Permission: нет HTTPS")) : Promise.race([navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, autoGainControl: true, noiseSuppression: true } }), new Promise((_, no) => setTimeout(() => no(new Error("Permission: нет ответа")), 15000))]);
const micError = e => /denied|NotAllowed|Permission/i.test(e.name + e.message) ? "Нет доступа к микрофону: разреши его для этой страницы. Он работает только на 127.0.0.1 или по HTTPS." : "Микрофон не включился: " + e.message;
let rec;     // одна фраза с микрофона: Promise с записью; повторный вызов останавливает
async function listen(say) {
  if (rec) { rec(); return null; }
  AC(); say("Включаю микрофон…"); let v;
  try {
    return await new Promise(async (ok, no) => {
      try { v = await vad.MicVAD.new(vadOptions({ redemptionMs: 1100, startOnLoad: true, onSpeechStart: () => say("Слушаю…"), onVADMisfire: () => say("Слишком коротко, скажи ещё раз"), onSpeechEnd: a => ok(wav(a)) })); rec = async () => { await v.pause(); ok(null); }; say("Говори"); } catch (e) { no(new Error(micError(e))); }
    });
  } finally { rec = null; v?.destroy(); }
}

/* ---------- разбор произношения ---------- */
const L = (p, c) => C.langs[c].letters[p] || p, noticed = (r, max = S.pick) => r.issues.filter(q => q.level <= max);
const hear = (r, w, src) => play(src || "api/wav/" + r.id, w.phones[0].start - .05, w.phones.at(-1).end + .08).catch(oops);
const phones = (w, c) => h("span", "ph", w.phones.map(p => h("span", { class: p.verdict, style: `flex-grow:${Math.max(1, Math.round((p.end - p.start) * 20))}` }, L(p.want, c), p.verdict !== "ok" && h("small", {}, p.heard === "∅" ? "нет" : L(p.heard, c)))));
function marked(r, text, max, src) {     // реплика строкой: помеченные слова подчёркнуты, по нажатию — подробности
  const p = h("p", { lang: r.lang }), bad = new Map(noticed(r, max).map(q => [q.i, q])); let i = 0; const low = text.toLowerCase();
  r.words.forEach((w, n) => { const k = low.indexOf(w.text.toLowerCase(), i); if (k < 0) return; p.append(text.slice(i, k)); const t = text.slice(k, k + w.text.length), q = bad.get(n); p.append(q ? h("button", { class: q.red ? "error" : "maybe", onclick: () => wordSheet(r, n, max, src) }, t) : t); i = k + w.text.length; });
  p.append(text.slice(i)); return p;
}
function wordSheet(r, n, max = S.pick, src) {
  const w = r.words[n], qs = r.issues.filter(q => q.i === n && q.level <= max);
  sheet(w.text, phones(w, r.lang), h("p", "dim", "Сверху — какой звук нужен, под ним — что прозвучало."), h("div", "row", h("button", { onclick: () => hear(r, w, src) }, "▶ Как сказал я"), h("button", { onclick: () => play(sayUrl(w.text, r.lang)).catch(oops) }, "▶ Как надо")), qs.map(q => fact(r, q, !src)));
}
function fact(r, q, vote = true) {
  const m = h("div", "row small", h("span", "dim", "Согласен?"));
  for (const [ok, x, tip] of [[1, "верно", "Да, я так и сказал"], [0, "зря", "Нет, я сказал правильно"]]) m.append(h("button", { title: tip, "aria-pressed": "false", onclick: async e => { try { await api("api/marks", { method: "POST", body: JSON.stringify({ id: r.id, word: q.word, kind: q.kind, text: q.text, red: q.red, ok: !!ok }) }); for (const b of m.querySelectorAll("button")) b.setAttribute("aria-pressed", b === e.target); } catch (x) { oops(x); } } }, x));
  return h("div", "fact " + (q.red ? "error" : "maybe"), h("p", {}, h("b", {}, q.word), " — ", q.text, q.red ? "" : " (возможно)"), q.tip && h("p", "dim", q.tip), vote && m);
}

/* ---------- разговор ---------- */
const T = { vad: null, sid: crypto.randomUUID(), abort: null, srcs: [], at: 0, ends: [], cut: null, turn: 0, speaking: false, bye: false, rows: [], usd: 0, start: 0 };
const WORDS = { off: "Начать разговор", mic: "Включаю микрофон…", listen: "Слушаю — говори", hear: "Слышу тебя", think: "Думаю", speak: "Говорю — можно перебить" };
function state(s, text) { document.body.dataset.state = s; $("#state").textContent = text || (s === "off" && T.rows.length ? "Продолжить разговор" : WORDS[s]); $("#call .sr").textContent = T.vad ? "Закончить разговор" : "Начать разговор"; }
const rest = () => state(T.vad ? "listen" : "off");
function hush() { T.srcs.forEach(s => { try { s.stop(); } catch {} }); T.srcs = []; T.speaking = false; }
function interrupt() {     // ученик заговорил: репетитор замолкает, в его память попадёт только прозвучавшее
  if (!T.abort && !T.speaking) return;
  T.cut = T.ends.filter(t => t && t <= AC().currentTime + .15).length; T.abort?.abort(); T.abort = null; hush(); $("#log").lastElementChild?.classList.add("cut");
}
let meter;
function chunk(e) {
  const c = AC(), i16 = new Int16Array(bytes(e.pcm)), f = c.createBuffer(1, i16.length, e.sr), d = f.getChannelData(0); for (let i = 0; i < i16.length; i++) d[i] = i16[i] / 32768;
  if (!meter) { meter = c.createAnalyser(); meter.fftSize = 512; meter.connect(c.destination); }
  const s = c.createBufferSource(); s.buffer = f; s.connect(meter); T.at = Math.max(T.at, c.currentTime + .06); s.start(T.at); T.at += f.duration; T.ends[e.i] = T.at; T.srcs.push(s); T.speaking = true; state("speak");
  s.onended = () => { T.srcs = T.srcs.filter(x => x !== s); if (!T.srcs.length && !T.abort) { T.speaking = false; if (T.bye) finish(); else rest(); } };
}
const level = x => document.body.style.setProperty("--lvl", x.toFixed(2));
(function pulse() { if (T.speaking && meter) { const a = new Uint8Array(meter.fftSize); meter.getByteTimeDomainData(a); level(Math.min(1, Math.max(...a.map(x => Math.abs(x - 128))) / 60)); } requestAnimationFrame(pulse); })();
function scroll() { scrollTo({ top: document.documentElement.scrollHeight, behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" }); }
async function turn(blob, hello) {
  const id = ++T.turn, log = $("#log"), row = { mode: S.mode, r: null }, me = h("article", "me"), bot = h("article", "bot"), bt = h("p", {}), tr = h("p", "tr"), end = h("div", "end"); let mt = h("p", "wait", "…"), heard = "", shown = "";
  me.append(mt); bot.append(bt, tr, end); if (!hello) { log.append(me); T.rows.push(row); } state("think"); T.at = 0; T.ends = []; T.abort = new AbortController(); $("#hero").hidden = true; scroll();
  const q = new URLSearchParams({ lang: S.lang, sid: T.sid, mode: S.mode, pick: S.pick, rate: S.rate, scene: S.scene, level: S.level, log: +S.log, stt: model("stt").id, guess: model("guess").id, talk: model("talk").id }); for (const c in C.langs) q.set("voice." + c, voice(c));
  if (hello) q.set("hello", 1); if (T.cut != null) q.set("cut", T.cut); T.cut = null; const put = () => { if (!bot.isConnected) log.append(bot); };
  try {
    const r = await fetch("api/turn?" + q, { method: "POST", body: blob, signal: T.abort.signal }); if (!r.ok) throw new Error(await r.text());
    const rd = r.body.pipeThrough(new TextDecoderStream()).getReader(); let buf = "";
    for (;;) {
      const { value, done } = await rd.read(); if (done) break; buf += value; const ls = buf.split("\n"); buf = ls.pop();
      for (const l of ls) { const e = JSON.parse(l); if (id !== T.turn) return;
        if (e.t === "heard") { mt.className = ""; mt.textContent = heard = e.text; row.raw = e.raw; if (e.raw) me.append(h("p", "raw", `Распознано дословно: «${e.raw}»`)); }
        if (e.t === "assess") { row.r = e.data; row.text = heard; const n = marked(e.data, heard); mt.replaceWith(n); mt = n; const z = noticed(e.data); if (z.length) mt.after(h("button", { class: "note", onclick: () => wordSheet(e.data, z[0].i) }, h("b", {}, z[0].word), " " + z[0].text, z.length > 1 && h("small", {}, ` и ещё ${z.length - 1}`))); count(); }
        if (e.t === "set") heed(e.set);
        if (e.t === "audio") { put(); if (e.text) bt.textContent = shown = (shown + " " + e.text).trim(); chunk(e); }
        if (e.t === "say") { put(); bt.lang = S.lang; bt.replaceChildren(e.fix ? h("strong", {}, e.text.slice(0, e.fix)) : "", e.text.slice(e.fix)); }
        if (e.t === "notes" && e.text) { tr.textContent = e.text; tr.hidden = !S.tr; bt.after(h("button", { class: "link", onclick: () => { S.tr = !S.tr; save(); $$(".tr").forEach(x => x.hidden = !S.tr); } }, "перевод")); }
        if (e.t === "error") { put(); bot.append(h("p", "trouble", ...e.text.split(/(openrouter\.ai\/\S+)/).map(x => x.startsWith("openrouter.ai/") ? h("a", { href: "https://" + x, target: "_blank", rel: "noopener" }, x) : x))); }
        if (e.t === "done") { if (e.empty) { me.remove(); T.rows.pop(); } else if (e.ms) { Object.assign(row, e); T.usd += e.usd || 0; put(); end.replaceChildren(...tools(row, me, hello).filter(Boolean)); } }
        scroll(); } }
  } catch (e) { if (e.name !== "AbortError") { state("off", "Сбой: " + e.message); mt.textContent = heard || "Не дошло до сервера"; } }
  if (id === T.turn) { T.abort = null; if (!T.speaking) T.bye ? finish() : rest(); }
}
function tools(row, me, hello) {     // под ответом: сколько ждали и сколько стоило, «не то»; под своей репликой — «пропустил ошибку»
  const flag = (mark, n, word) => api("api/journal/" + row.talk, { method: "POST", body: JSON.stringify({ mark, n, word }) });
  const bad = row.n && h("button", { class: "link", "aria-pressed": "false", title: "Ответ не о том или скучный: отметить в журнале", onclick: async e => { const b = e.target; try { await flag("не то", row.n); b.setAttribute("aria-pressed", "true"); b.textContent = "отмечено: не то"; } catch (x) { oops(x); } } }, "не то");
  if (row.n && !hello && row.r) { const b = h("button", { class: "link", onclick: () => { const box = sheet("Где я ошибся?", h("p", "dim", "Нажми на слово, которое ты произнёс неверно, а репетитор этого не заметил.")); box.append(h("div", "row", [...row.r.words.map(w => w.text), "вся фраза"].map(w => h("button", { onclick: async () => { try { await flag("пропустил ошибку", row.n, w); b.textContent = `отмечено: ${w}`; b.disabled = true; history.back(); } catch (x) { oops(x); } } }, w)))); } }, "пропустил ошибку"); me.append(h("div", "end", b)); }
  return [row.ms["первый звук"] && h("button", { class: "link", onclick: () => costSheet(row) }, `${num((row.ms["первый звук"] || 0) / 1000, 1)} с · ${usd(row.usd)}`), bad];
}
const STEP = { "распознавание": "распознать слова", "догадка": "понять, что имелось в виду", "разбор": "разобрать звуки", "собеседник": "начать придумывать ответ", "первый звук": "заговорить", "всё": "договорить и записать" };
function costSheet(row) { sheet("Куда ушло время", h("p", "dim", "Через сколько секунд после твоей реплики был готов каждый шаг. Шаги идут одновременно, поэтому не складываются."), h("dl", "facts", Object.entries(row.ms).filter(([k]) => STEP[k]).sort((a, b) => a[1] - b[1]).flatMap(([k, v]) => [h("dt", {}, STEP[k]), h("dd", {}, num(v / 1000, 1) + " с")]), h("dt", {}, "цена реплики"), h("dd", {}, usd(row.usd)), h("dt", {}, "весь разговор"), h("dd", {}, usd(T.usd)))); }
function heed(d) {     // репетитор выполнил просьбу, сказанную вслух
  if (d.voice) S.voice[d.lang || S.lang] = d.voice; if (d.end) T.bye = true; const { voice: _, end: __, ...x } = d; set(x); $("#dock").classList.remove("blink"); void $("#dock").offsetWidth; $("#dock").classList.add("blink");
}
/* ошибки разговора, собранные по словам: частые и важные сверху */
function mistakes(rows = T.rows, max = S.pick) {
  const m = new Map(); for (const t of rows) if (t.r) for (const q of noticed(t.r, max)) { const k = q.word.toLowerCase() + q.kind, x = m.get(k) || { q, r: t.r, n: 0, src: t.src }; x.n++; m.set(k, x); }
  return [...m.values()].sort((a, b) => b.n * 100 + b.q.rank - a.n * 100 - a.q.rank);
}
function count() { const n = mistakes().length, b = $("#fixes"); b.hidden = !n; b.querySelector("b").textContent = n; b.setAttribute("aria-label", `Показать ошибки: ${n}`); }
function mistakeList(z) { return h("ol", "mistakes", z.map(({ q, r, n, src }) => { const w = r.words[q.i]; return h("li", q.red ? "error" : "maybe", h("p", {}, h("b", { lang: r.lang }, q.word), n > 1 && h("small", {}, ` ×${n}`), " — ", q.text), q.tip && h("p", "dim", q.tip), h("div", "row small", h("button", { onclick: () => hear(r, w, src) }, "▶ я"), h("button", { onclick: () => play(sayUrl(q.word, r.lang)).catch(oops) }, "▶ надо"), h("button", { onclick: () => wordSheet(r, q.i, S.pick, src) }, "звуки"))); })); }
function summary() {
  const z = mistakes(), n = T.rows.length, min = Math.max(1, Math.round((Date.now() - T.start) / 60000));
  sheet(z.length ? "Что поправить" : "Ошибок не заметил", h("p", "dim", `${plural(n, "реплика", "реплики", "реплик")}, ${plural(min, "минута", "минуты", "минут")}, ${usd(T.usd)}. Придирчивость: ${C.picks[S.pick]}.`), z.length ? mistakeList(z.slice(0, 12)) : h("p", {}, S.pick < 3 ? "На этой ступени придирчивости всё чисто. Хочешь строже — подними её и поговори ещё." : "Всё чисто, даже на самой строгой ступени."));
}
async function finish() { T.bye = false; const v = T.vad; T.vad = null; interrupt(); T.cut = null; if (v) await v.destroy(); level(0); document.body.classList.remove("on"); draw(); state("off"); if (T.rows.some(t => t.r)) summary(); }
async function call() {
  if (T.vad) return finish();
  if (document.body.dataset.state === "mic") return;
  AC(); state("mic");
  try {
    T.vad = await vad.MicVAD.new(vadOptions({ redemptionMs: Math.max(400, S.pause * 1000), startOnLoad: true, submitUserSpeechOnPause: false,
      onFrameProcessed: p => { if (!T.speaking) level(p.isSpeech); }, onSpeechRealStart: () => { interrupt(); state("hear"); }, onVADMisfire: () => { if (!T.speaking && !T.abort) rest(); }, onSpeechEnd: a => { interrupt(); turn(wav(a)); } }));
    document.body.classList.add("on"); T.start ||= Date.now(); draw(); if (T.rows.length || $("#log").children.length) rest(); else turn(null, true);
  } catch (e) { T.vad = null; state("off", micError(e)); }
}
function fresh() { api("api/reset?sid=" + T.sid, { method: "POST" }).catch(() => {}); T.sid = crypto.randomUUID(); T.rows = []; T.usd = 0; T.start = 0; T.cut = null; $("#log").replaceChildren(); $("#hero").hidden = false; count(); state("off"); draw(); }

/* ---------- управление разговором: всё видно и меняется в одно касание ---------- */
function seg(label, opts, value, on, cls = "") {     // полоска вариантов на обычных radio: работает и стрелками
  const name = "r" + Math.random().toString(36).slice(2), f = h("fieldset", "seg " + cls, h("legend", "sr", label));
  for (const [v, t, tip] of opts) f.append(h("label", { title: tip }, h("input", { type: "radio", name, value: v, checked: String(v) === String(value), onchange: () => on(v) }), h("span", {}, t))); return f;
}
function draw() {
  if (!C) return; const M = C.modes, focus = document.activeElement?.closest?.("fieldset")?.querySelector("legend")?.textContent;
  $("#modes").replaceChildren(seg("Режим", Object.entries(M).map(([k, [n, d]]) => [k, n, d]), S.mode, v => set({ mode: v }), "wide"));
  const cell = (t, ...x) => h("div", "cell", ...x, h("small", {}, t));
  $("#tune").replaceChildren(cell("язык", seg("Язык", [["ru", "Рус", "русский"], ["cs", "Čes", "чешский"]], S.lang, v => set({ lang: v }))), cell(C.picks[S.pick], seg("Придирчивость", C.picks.map((t, i) => [i, h("i", {}, h("span", "sr", t)), "Замечать: " + t]), S.pick, v => { set({ pick: v }); count(); }, "bars")),
    cell("темп: " + RATE[S.rate], h("div", "step", h("button", { "aria-label": "Говорить медленнее", disabled: S.rate <= -3, onclick: () => set({ rate: S.rate - 1 }) }, "−"), h("button", { "aria-label": "Говорить быстрее", disabled: S.rate >= 2, onclick: () => set({ rate: S.rate + 1 }) }, "+"))),
    cell("голос", h("button", { class: "voice", "aria-label": `Голос: ${C.voices[S.lang][voice()].name}. Сменить`, onclick: () => { const v = voices(S.lang).map(([k]) => k); set({ voice: { ...S.voice, [S.lang]: v[(v.indexOf(voice()) + 1) % v.length] } }); } }, C.voices[S.lang][voice()].name)));
  $$("#tune .bars label").forEach((x, i) => x.classList.toggle("on", i <= S.pick)); if (focus) [...$$("#dock fieldset")].find(f => f.querySelector("legend").textContent === focus)?.querySelector("input:checked")?.focus();
  const a = $("#about"), sc = C.scenes[S.scene], hour = Object.keys(C.stages).reduce((s, k) => s + ((k === "voice" ? C.stages.voice.find(m => m.id === C.voices[S.lang][voice()].model) : model(k)).hour || 0), 0);
  a.replaceChildren(h("p", {}, h("b", {}, M[S.mode][0]), " — ", M[S.mode][1] + "."), ...(S.mode === "scene" ? [seg("Сценка", Object.entries(C.scenes).map(([k, v]) => [k, v.name]), S.scene, v => set({ scene: v }), "chips"), h("p", {}, "Твоя задача: ", h("b", {}, sc.task + "."))] : []),
    h("p", "dim", `Менять всё это можно и голосом: «не придирайся», «говори медленнее», «давай по-чешски». Час разговора — около ${usd(hour)}.`));
  document.body.dataset.quiet = T.vad && (S.mode === "chat" || S.mode === "scene") ? "1" : "";
  $("#log .again")?.remove(); if (!T.vad && $("#log").children.length) $("#log").append(h("div", "again row", h("button", { onclick: summary }, "Что поправить"), h("button", { onclick: fresh }, "С чистого листа")));
}
function more() {
  const opt = (t, ...x) => h("div", "opt", h("div", {}, t), ...x), vs = voices(S.lang), b = sheet("Ещё о разговоре");
  b.append(opt("Голос", h("div", "row", vs.map(([k, v]) => h("button", { "aria-pressed": k === voice(), onclick: e => { set({ voice: { ...S.voice, [S.lang]: k } }); for (const x of e.target.parentNode.children) x.setAttribute("aria-pressed", x === e.target); play(sayUrl(S.lang === "cs" ? "Dobrý den, tohle je můj hlas." : "Привет, вот так я звучу.")).catch(oops); } }, v.name)))),
    opt("Уровень чешского", seg("Уровень", ["A1", "A2", "B1", "B2"].map(x => [x, x]), S.level, v => set({ level: v }))),
    opt("Ждать после твоей фразы", seg("Пауза", [[.6, "0,6 с"], [.8, "0,8 с"], [1.2, "1,2 с"], [2, "2 с"]], S.pause, v => set({ pause: v }))),
    opt("Записывать в журнал", seg("Журнал", [[1, "да"], [0, "нет"]], +S.log, v => set({ log: !!v }))),
    h("p", "dim", "Голос сменится со следующей реплики, пауза — когда начнёшь разговор заново. Журнал лежит только на этом компьютере."), h("p", {}, h("a", { href: "#how", onclick: e => { e.preventDefault(); history.back(); setTimeout(() => location.hash = "how", 60); } }, "Выбрать модели и сравнить цены")));
}

/* ---------- разделы ---------- */
function route() {
  const n = ["talk", "try", "how", "journal"].includes(location.hash.slice(1).split("/")[0]) ? location.hash.slice(1).split("/")[0] : "talk"; if (n !== "talk" && T.vad) finish();
  $$("main").forEach(m => m.hidden = m.id !== n); $("#dock").hidden = n !== "talk"; $$("#tabs a").forEach(a => a.hash === "#" + n ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current")); scrollTo(0, 0);
  if (n === "how") how(); if (n === "try") tryIt(location.hash.split("/")[1]); if (n === "journal") journal();
}
(async () => {
  try { [C, Q] = await Promise.all([api("api/config"), fetch("quality.json").then(r => r.ok ? r.json() : {}).catch(() => ({}))]); } catch (e) { state("off", "Сервер не отвечает: " + e.message); return; }
  $("#call").onclick = call; $("#fixes").onclick = summary; $("#more").onclick = more; draw(); state("off"); route(); document.body.dataset.ready = 1;
})();
