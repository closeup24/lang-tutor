"use strict";
const $ = s => document.querySelector(s), el = (t, c, x) => { const e = document.createElement(t); if (c) e.className = c; if (x != null) e.textContent = x; return e; };
let C, Q = {}, ctx, lang = "ru", last = null;
const L = p => C.langs[lang].letters[p] || p, modelId = () => $("#model").value || C.langs[lang].model;
const AC = () => { ctx ??= new AudioContext(); if (ctx.state === "suspended") ctx.resume(); return ctx; };

/* ---------- звук ---------- */
function wav(f32, sr = 16000) {
  const b = new DataView(new ArrayBuffer(44 + f32.length * 2)), s = (o, t) => [...t].forEach((c, i) => b.setUint8(o + i, c.charCodeAt(0)));
  s(0, "RIFF"); b.setUint32(4, 36 + f32.length * 2, true); s(8, "WAVEfmt "); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, 1, true);
  b.setUint32(24, sr, true); b.setUint32(28, sr * 2, true); b.setUint16(32, 2, true); b.setUint16(34, 16, true); s(36, "data"); b.setUint32(40, f32.length * 2, true);
  f32.forEach((v, i) => b.setInt16(44 + i * 2, Math.max(-1, Math.min(1, v)) * 32767, true)); return new Blob([b], { type: "audio/wav" });
}
let one;
async function play(url, from = 0, to) {
  const c = AC(), r = await fetch(url); if (!r.ok) throw new Error(await r.text());
  const buf = await c.decodeAudioData(await r.arrayBuffer()); one?.stop?.(); one = c.createBufferSource(); one.buffer = buf; one.connect(c.destination);
  one.start(0, Math.max(0, from), to ? to - from : undefined);
}
const vadOptions = extra => ({ model: "v6", baseAssetPath: "/vendor/", onnxWASMBasePath: "/vendor/", preSpeechPadMs: 300, minSpeechMs: 250, positiveSpeechThreshold: .5, negativeSpeechThreshold: .35, submitUserSpeechOnPause: true, getStream: micStream, ...extra });
// встроенный браузер может не ответить на запрос микрофона вовсе — тогда не молчим
const micStream = () => Promise.race([navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1, echoCancellation: true, autoGainControl: true, noiseSuppression: true } }), new Promise((_, no) => setTimeout(() => no(new Error("Permission: нет ответа")), 15000))]);
const micError = e => /denied|NotAllowed|Permission/i.test(e.name + e.message) ? "Нет доступа к микрофону: разреши его для этой страницы или открой http://127.0.0.1:8791 в Chrome." : "Микрофон не включился: " + e.message;

/* ---------- разбор произношения ---------- */
const hear = (r, w, pad = .05) => play("/api/wav/" + r.id, w.phones[0].start - pad, w.phones.at(-1).end + .08).catch(e => alert(e.message));
function words(r) {
  const box = el("div", "words");
  for (const w of r.words) {
    const b = el("button", "word " + w.verdict); b.title = "Послушать это слово в своей записи"; b.append(el("b", "", w.text)); const ph = el("span", "ph");
    for (const p of w.phones) { const s = el("span", p.verdict, L(p.want)); s.style.width = Math.max(16, (p.end - p.start) * 180) + "px"; ph.append(s); }
    b.append(ph); b.onclick = () => hear(r, w); box.append(b);
  }
  return box;
}
function inline(r, text) {   // реплика строкой: помеченные слова цветом, по нажатию — своя запись
  const p = el("p"); let i = 0, low = text.toLowerCase();
  for (const w of r.words) { const k = low.indexOf(w.text.toLowerCase(), i); if (k < 0) continue; p.append(text.slice(i, k)); const b = el("button", w.verdict, text.slice(k, k + w.text.length)); b.title = "Послушать это слово в своей записи"; b.onclick = () => hear(r, w); p.append(b); i = k + w.text.length; }
  p.append(text.slice(i)); return p;
}
function facts(r) {
  const u = el("ul", "facts");
  for (const q of r.issues) {
    const l = el("li"), t = el("span", "", q.text + (q.red ? "" : " — возможно")), m = el("div", "mk"); if (q.tip) t.append(el("small", "", q.tip));
    for (const [ok, x] of [[1, "верно"], [0, "зря"]]) { const b = el("button", "", x); b.title = ok ? "Да, я так и сказал" : "Нет, я сказал правильно"; b.setAttribute("aria-pressed", "false");
      b.onclick = async () => { const a = await fetch("/api/marks", { method: "POST", body: JSON.stringify({ id: r.id, word: q.word, kind: q.kind, text: q.text, red: q.red, ok: !!ok }) }); if (a.ok) for (const z of m.children) z.setAttribute("aria-pressed", z === b); }; m.append(b); }
    l.append(el("b", q.red ? "error" : "maybe", q.word), t, m); u.append(l);
  }
  for (const p of r.pauses || []) { const l = el("li"); l.append(el("b", "", "Пауза"), el("span", "", `${p.sec} с после «${p.after}»`)); u.append(l); }
  return u;
}
function result(r) {
  const s = $("#result"); s.hidden = false; s.replaceChildren();
  const h = el("p"); h.append(el("span", "score", r.score), `из 100 · темп ${r.rate} слога/с (носители ${C.langs[lang].rate})`); s.append(h, words(r), facts(r));
  const row = el("div", "row"), B = (t, f, tip) => { const b = el("button", "", t); b.title = tip; b.onclick = () => f(b).catch(e => alert(e.message)); row.append(b); };
  B("Моя запись", () => play("/api/wav/" + r.id), "Как это прозвучало"); if (lang === "cs") B("Мои звуки чужим голосом", () => play("/api/resynth/" + r.id), "Синтезатор повторяет услышанные звуки с твоими длительностями"); B("Образец", () => play(say_url(r.text)), "Как надо");
  if (C.azure.includes(lang)) B("Что скажет Azure", async b => { const a = await fetch("/api/azure/" + r.id); if (!a.ok) throw new Error(await a.text()); const d = await a.json(); b.disabled = true; s.append(el("p", "stat", `Azure: ${d.score} из 100. ` + d.words.map(w => `${w.text} ${w.score}`).join(" · "))); }, "Баллы Azure за ту же запись");
  s.append(row); if (r.transcript && r.transcript !== r.text) s.append(el("p", "stat", "Microsoft расслышала: " + r.transcript));
}
const say_url = t => `/api/say?lang=${lang}&voice=${$("#voice").value}&text=${encodeURIComponent(t)}`;
async function assess(blob) {
  const st = $("#pstat"); st.className = "stat"; st.textContent = "Разбираю…";
  try {
    const r = await fetch(`/api/assess?lang=${lang}&text=` + encodeURIComponent($("#text").value), { method: "POST", body: blob }); if (!r.ok) throw new Error(await r.text());
    const d = await r.json(); if (!d.words.length) throw new Error("В записи не слышно речи"); st.textContent = `Готово за ${(d.ms / 1000).toFixed(1)} с. Нажми на слово, чтобы услышать его в своей записи.`; result(d);
  } catch (e) { st.className = "stat bad"; st.textContent = e.message; }
}
let rv;
async function record() {
  const b = $("#rec"), st = $("#pstat"); if (rv) { rv.pause(); return; }
  AC(); b.textContent = "Стоп"; b.classList.add("live"); st.className = "stat"; st.textContent = "Включаю микрофон…"; let done;
  const end = () => { const v = rv; rv = null; b.textContent = "Записать"; b.classList.remove("live"); v?.destroy(); };
  try {
    rv = await vad.MicVAD.new(vadOptions({ redemptionMs: 1100, startOnLoad: true, onSpeechStart: () => st.textContent = "Слушаю…", onVADMisfire: () => { if (!done) st.textContent = "Слишком коротко, скажи ещё раз"; },
      onSpeechEnd: a => { if (done) return; done = true; end(); assess(wav(a)); } })); st.textContent = "Читай фразу вслух";
    const v = rv, p = v.pause.bind(v); v.pause = async () => { await p(); if (!done && rv === v) { end(); st.textContent = "Запись остановлена"; } };
  } catch (e) { end(); st.className = "stat bad"; st.textContent = micError(e); }
}

/* ---------- разговор ---------- */
const T = { vad: null, sid: crypto.randomUUID(), abort: null, srcs: [], at: 0, cur: -1, ends: [], cut: null, turn: 0, speaking: false };
const state = t => $("#state").textContent = t;
function hush() { T.srcs.forEach(s => { try { s.stop(); } catch {} }); T.srcs = []; T.speaking = false; }
function interrupt() {     // ученик заговорил: репетитор замолкает, в его память попадёт только прозвучавшее
  if (!T.abort && !T.speaking) return;
  T.cut = T.ends.filter(t => t && t <= AC().currentTime + .15).length; T.abort?.abort(); T.abort = null; hush(); $("#log").lastElementChild?.dataset && ($("#log").lastElementChild.dataset.cut = "1");
}
function chunk(e) {
  const c = AC(), b = Uint8Array.from(atob(e.pcm), x => x.charCodeAt(0)), i16 = new Int16Array(b.buffer), f = c.createBuffer(1, i16.length, e.sr), d = f.getChannelData(0); for (let i = 0; i < i16.length; i++) d[i] = i16[i] / 32768;
  const s = c.createBufferSource(); s.buffer = f; s.connect(c.destination); T.at = Math.max(T.at, c.currentTime + .06); s.start(T.at); T.at += f.duration; T.ends[e.i] = T.at; T.srcs.push(s); T.speaking = true; state("говорит — можно перебить");
  s.onended = () => { T.srcs = T.srcs.filter(x => x !== s); if (!T.srcs.length && !T.abort) { T.speaking = false; state(T.vad ? "слушаю" : "выключен"); } };
}
async function turn(blob) {
  const id = ++T.turn, log = $("#log"), me = el("div", "msg me"), bot = el("div", "msg bot"), bt = el("p"), hint = el("div", "hint"), ms = el("div", "ms"); let mt = el("p", "", "…"), shown = "", heard = "";
  me.append(mt); bot.append(bt, hint, ms); log.append(me); state("думаю"); T.at = 0; T.ends = []; T.abort = new AbortController(); me.scrollIntoView({ block: "nearest" });
  const q = new URLSearchParams({ lang, sid: T.sid, model: modelId(), voice: $("#voice").value, level: $("#level").value, strict: $("#strict").value }); if (T.cut != null) q.set("cut", T.cut); T.cut = null;
  try {
    const r = await fetch("/api/turn?" + q, { method: "POST", body: blob, signal: T.abort.signal }); if (!r.ok) throw new Error(await r.text());
    const rd = r.body.pipeThrough(new TextDecoderStream()).getReader(); let buf = "";
    for (;;) {
      const { value, done } = await rd.read(); if (done) break; buf += value; const ls = buf.split("\n"); buf = ls.pop();
      for (const l of ls) { const e = JSON.parse(l); if (id !== T.turn) return;
        if (e.t === "heard") { mt.textContent = heard = e.text; if (e.raw) me.append(el("div", "raw", `Распознано дословно: «${e.raw}»`)); }
        if (e.t === "assess") { const n = inline(e.data, heard); mt.replaceWith(n); mt = n; if (e.data.issues.length) me.append(facts(e.data)); }
        if (e.t === "audio") { if (!bot.isConnected) log.append(bot); if (e.text) bt.textContent = shown = (shown + " " + e.text).trim(); chunk(e); }
        if (e.t === "say") { if (!bot.isConnected) log.append(bot); bt.replaceChildren(el("span", "fix", e.text.slice(0, e.fix)), e.text.slice(e.fix)); }
        if (e.t === "notes") hint.textContent = e.text;
        if (e.t === "error") { if (!bot.isConnected) log.append(bot); hint.textContent = "Сбой: " + e.text; }
        if (e.t === "done") { if (e.empty) { me.remove(); state("слушаю"); } else if (e.ms) { last = e.ms; ms.textContent = `первый звук ${((e.ms["первый звук"] || 0) / 1000).toFixed(1)} с · $${(e.usd || 0).toFixed(4)}`; if (e.total) $("#spent").textContent = "$" + e.total.toFixed(3); } }
        log.lastElementChild?.scrollIntoView({ block: "nearest" }); } }
  } catch (e) { if (e.name !== "AbortError") { state("сбой"); mt.textContent += " — " + e.message; } }
  if (id === T.turn) { T.abort = null; if (!T.speaking) state(T.vad ? "слушаю" : "выключен"); }
}
async function call() {
  const b = $("#call"); if (T.vad) { const v = T.vad; T.vad = null; interrupt(); await v.destroy(); b.textContent = "Начать разговор"; b.classList.remove("live"); state("выключен"); $("#meter i").style.width = 0; return; }
  AC(); state("включаю микрофон…");
  try {
    T.vad = await vad.MicVAD.new(vadOptions({ redemptionMs: Math.max(400, $("#pause").value * 1000), startOnLoad: true, submitUserSpeechOnPause: false,
      onFrameProcessed: p => $("#meter i").style.width = Math.round(p.isSpeech * 100) + "%", onSpeechRealStart: () => { interrupt(); state("слышу тебя"); }, onVADMisfire: () => { if (!T.speaking) state("слушаю"); }, onSpeechEnd: a => { interrupt(); turn(wav(a)); } }));
    b.textContent = "Закончить"; b.classList.add("live"); state("слушаю — говори");
  } catch (e) { T.vad = null; state(micError(e)); }
}

/* ---------- страница ---------- */
const keep = (id, key = id) => { const s = $("#" + id), v = localStorage["lt." + key]; if (v != null && (s.tagName !== "SELECT" || [...s.options].some(o => o.value === v))) s.value = v; s.onchange = () => localStorage["lt." + key] = s.value; };
const fill = (id, list) => $("#" + id).replaceChildren(...list.map(([v, t]) => new Option(t, v)));
function tab(name) {
  document.querySelectorAll("nav button").forEach(x => x.setAttribute("aria-selected", x.dataset.tab === name)); document.querySelectorAll("main").forEach(m => m.hidden = m.id !== name);
  if (name === "how") how(C, Q, lang, last); if (name === "quality") quality(C, Q, lang);
}
function setLang(c) {
  if (T.vad) call(); lang = localStorage["lt.lang"] = c; const l = C.langs[c]; let i = 0;
  document.querySelectorAll("#langs button").forEach(b => b.setAttribute("aria-checked", b.dataset.c === c));
  fill("voice", Object.entries(l.voices)); fill("model", Object.entries(C.models)); $("#model").value = l.model; keep("voice", "voice." + c); keep("model", "model." + c); $("#lvl").hidden = c === "ru";
  $("#text").lang = c; $("#text").value = l.phrases[0]; $("#result").hidden = true; $("#pstat").textContent = ""; $("#log").replaceChildren(); last = null;
  $("#next").onclick = () => { $("#text").value = l.phrases[i = (i + 1) % l.phrases.length]; $("#result").hidden = true; $("#pstat").textContent = ""; };
  $("#demo").replaceChildren(new Option("Пример с ошибкой…", ""), ...l.demo.map(d => new Option(d.note, d.i)));
  tab(document.querySelector("nav [aria-selected=true]").dataset.tab);
}
(async () => {
  C = await (await fetch("/api/config")).json(); Q = await fetch("/quality.json").then(r => r.ok ? r.json() : {}).catch(() => ({}));
  for (const [c, l] of Object.entries(C.langs)) { const b = el("button", "", l.name[0].toUpperCase() + l.name.slice(1)); b.dataset.c = c; b.setAttribute("role", "radio"); b.onclick = () => setLang(c); $("#langs").append(b); }
  for (const id of ["level", "strict", "pause"]) keep(id);
  document.querySelectorAll("nav button").forEach(b => b.onclick = () => tab(b.dataset.tab));
  $("#rec").onclick = record; $("#call").onclick = call; $("#sample").onclick = () => play(say_url($("#text").value)).catch(e => alert(e.message)); $("#file").onchange = e => e.target.files[0] && assess(e.target.files[0]);
  $("#demo").onchange = async e => { const d = C.langs[lang].demo[e.target.value]; if (!d) return; $("#text").value = d.text; assess(await (await fetch(`/api/demo/${d.i}?lang=${lang}`)).blob()); e.target.value = ""; };
  setLang(C.langs[localStorage["lt.lang"]] ? localStorage["lt.lang"] : "ru");
})();
