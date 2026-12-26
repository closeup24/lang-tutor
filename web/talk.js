"use strict";
/* Разговор: реплики, разбор произношения и всё, что меняется на ходу. */

/* ---------- разбор произношения ---------- */
const L = (p, c) => C.langs[c]?.letters[p] || p, noticed = (r, max = S.pick) => r.issues.filter(q => q.level <= max);
const hear = (r, w, src) => play(src || "api/wav/" + r.id, w.phones[0].start - .05, w.phones.at(-1).end + .08);
const phones = (w, c) => h("span", "ph", w.phones.map(p => h("span", { class: w.stress && p.want.startsWith("ˈ") ? w.stress.verdict : p.verdict, style: `flex-grow:${Math.max(1, Math.round((p.end - p.start) * 20))}` }, L(p.want, c), p.verdict !== "ok" && h("small", {}, p.heard === "∅" ? "нет" : L(p.heard, c)))));
const lit = t => t.split(/([\p{L}\u0301][\p{L}\p{M}'’-]*)/u).map(x => /^\p{L}/u.test(x) ? h("span", "w", x) : x);     // каждое слово можно нажать
function marked(r, text, max, src) {     // реплика строкой: помеченные слова подчёркнуты, по нажатию — подробности
  const p = h("p", { class: "text", lang: r.lang }), bad = new Map(noticed(r, max).map(q => [q.i, q])); let i = 0; const low = text.toLowerCase();
  r.words.forEach((w, n) => { const k = low.indexOf(w.text.toLowerCase(), i); if (k < 0) return; p.append(...lit(text.slice(i, k))); const t = text.slice(k, k + w.text.length), q = bad.get(n); p.append(...(q ? [h("button", { class: q.red ? "error" : "maybe", onclick: () => wordSheet(r, n, max, src) }, t)] : lit(t))); i = k + w.text.length; });
  p.append(...lit(text.slice(i))); return p;
}
function wave(f32, r, src) {     // голос ученика: чем дольше говорил, тем длиннее волна; слова с ошибкой закрашены
  const step = Math.max(1100, Math.ceil(f32.length / 84)), n = Math.ceil(f32.length / step), z = Array.from({ length: n }, (_, i) => { let m = 0; for (let k = i * step; k < Math.min(f32.length, (i + 1) * step); k += 4) m = Math.max(m, Math.abs(f32[k])); return m; }), top = Math.max(.02, ...z), bad = r ? new Map(noticed(r).map(q => [q.i, q.red ? "error" : "maybe"])) : new Map();
  const of = i => { const t = (i + .5) * step / 16000; for (const [k, v] of bad) { const p = r.words[k].phones; if (t >= p[0].start && t <= p.at(-1).end) return v; } return ""; };
  const s = document.createElementNS("http://www.w3.org/2000/svg", "svg"); s.setAttribute("viewBox", `0 0 ${n * 4} 40`); s.style.width = n * 4 + "px"; s.setAttribute("aria-hidden", "true");
  z.forEach((v, i) => { const y = Math.max(1.5, 19 * Math.sqrt(v / top)), p = document.createElementNS(s.namespaceURI, "path"); p.setAttribute("d", `M${i * 4 + 2} ${20 - y}V${20 + y}`); p.setAttribute("class", of(i)); s.append(p); });
  return h("button", { class: "wave", "aria-label": "Послушать себя", onclick: () => play(src || (r ? "api/wav/" + r.id : URL.createObjectURL(wav(f32)))).catch(oops) }, s);
}
const stepName = bad => { const k = C.picks.findIndex(p => bad >= p.at); return k < 0 ? "ни на какой ступени" : k ? `на ступени «${C.picks[k].name}» и строже` : "на любой ступени"; };
const gauge = q => h("div", "gauge", h("span", {}, "Серьёзность ", h("b", {}, q.bad), " из 100"), h("div", { class: "scale " + (q.red ? "error" : "maybe") }, h("i", { style: `width:${q.bad}%` }), C.picks.map(p => h("u", { style: `left:${p.at}%` }))), h("small", {}, `Замечаю ${stepName(q.bad)}.` + (q.habit > 0 ? " Прибавил: это твоя частая ошибка." : q.habit < 0 ? " Убавил: обычно этот звук у тебя верный." : "")));
function wordSheet(r, n, max = S.pick, src) {
  const w = r.words[n], qs = r.issues.filter(q => q.i === n && q.level <= max);
  sheet(w.text, h("div", "row between", phones(w, r.lang), ball(w.score)), h("p", "dim", "Сверху — какой звук нужен, под ним — что прозвучало."), h("div", "row", h("button", { class: "ear", onclick: () => hear(r, w, src).catch(oops) }, h("i"), "Как сказал я"), ear(() => sayUrl(w.text, { lang: r.lang }), "Как надо"), h("button", { onclick: () => addSheet(w.text, r.text) }, "В словарик"), h("button", { onclick: e => second(e.currentTarget, r, w) }, "Второе мнение")), h("p", { class: "second", hidden: true }), qs.map(q => fact(r, q, !src)));
}
async function second(b, r, w) {     // та же запись на слух другой модели
  const p = b.closest("dialog").querySelector(".second"), [caught, nag] = Q.models?.listen?.[C.second]?.[r.lang] || [], same = x => x.replace(/[^\p{L}]/gu, "").toLowerCase();
  b.disabled = true; p.hidden = false; p.textContent = "Слушает другая модель…";
  try {
    const d = await api(`api/second?${new URLSearchParams({ lang: r.lang, text: r.text, ...(r.turn ? { turn: r.turn } : { id: r.id }) })}`, {}), hit = d.word && same(d.word.normalize("NFD").replace(/\u0301/g, "").normalize("NFC")) === same(w.text);
    fill(p, h("b", {}, d.name), hit ? ` тоже слышит здесь ошибку: «${d.heard || d.word}».` : d.word ? ` здесь ошибки не слышит, зато нашла её в слове «${d.word}».` : " ошибки во фразе не слышит.", caught && h("small", {}, ` На экзамене она находит ${caught}% ошибок и зря ругает ${nag}% верных фраз.`));
  } catch (e) { p.textContent = e.message; b.disabled = false; }
}
const fact = (r, q) => h("div", "fact " + (q.red ? "error" : "maybe"), h("p", {}, h("b", {}, q.word), " — ", q.text, q.red ? "" : " (возможно)"), q.tip && h("p", "dim", q.tip), gauge(q));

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
let out;
function chunk(e, keep) {
  const c = AC(), i16 = new Int16Array(bytes(e.pcm)), f = c.createBuffer(1, i16.length, e.sr), d = f.getChannelData(0); for (let i = 0; i < i16.length; i++) d[i] = i16[i] / 32768;
  if (!out) { out = c.createAnalyser(); out.fftSize = 512; out.connect(c.destination); }
  const s = c.createBufferSource(); s.buffer = f; s.connect(out); T.at = Math.max(T.at, c.currentTime + .06); s.start(T.at); T.at += f.duration; T.ends[e.i] = T.at; T.srcs.push(s); T.speaking = true; keep.push(f); state("speak");
  s.onended = () => { T.srcs = T.srcs.filter(x => x !== s); if (!T.srcs.length && !T.abort) { T.speaking = false; if (T.bye) finish(); else rest(); } };
}
function again(bufs) { const c = AC(); let t = c.currentTime + .05; try { one?.stop(); } catch {} for (const f of bufs) { const s = one = c.createBufferSource(); s.buffer = f; s.connect(c.destination); s.start(t); t += f.duration; } }
const loud = x => document.body.style.setProperty("--lvl", x.toFixed(2));
(function pulse() { if (T.speaking && out) { const a = new Uint8Array(out.fftSize); out.getByteTimeDomainData(a); loud(Math.min(1, Math.max(...a.map(x => Math.abs(x - 128))) / 60)); } requestAnimationFrame(pulse); })();
function scroll() { scrollTo({ top: document.documentElement.scrollHeight, behavior: matchMedia("(prefers-reduced-motion:reduce)").matches ? "auto" : "smooth" }); }
async function turn(f32, hello) {
  const id = ++T.turn, log = $("#log"), row = { mode: S.mode, r: null, sec: f32 ? f32.length / 16000 : 0 }, me = h("article", "me"), bot = h("article", "bot"), bt = h("p", "text"), tr = h("p", "tr"), end = h("div", "end"), bufs = []; let mt = h("p", "wait", "…"), wv = f32 && wave(f32), heard = "", shown = "";
  if (wv) me.append(wv); me.append(mt); bot.append(bt, tr, end); if (!hello) { log.append(me); T.rows.push(row); } state("think"); T.at = 0; T.ends = []; T.abort = new AbortController(); $("#hero").hidden = true; scroll();
  const lang = target(), q = { pair: S.pair, sid: T.sid, mode: S.mode, pick: S.pick, rate: S.rate, scene: S.scene, level: S.level, log: +S.log, stt: chosen("stt").id, guess: S.guess, talk: S.talk, ["voice." + lang]: voice(), hello: hello ? 1 : null, cut: T.cut }; T.cut = null; const put = () => { if (!bot.isConnected) log.append(bot); };
  try {
    const r = await fetch(at("api/turn", q), { method: "POST", body: f32 ? wav(f32) : new Blob([]), signal: T.abort.signal }); if (!r.ok) throw new Error(await r.text());
    const rd = r.body.pipeThrough(new TextDecoderStream()).getReader(); let buf = "";
    for (;;) {
      const { value, done } = await rd.read(); if (done) break; buf += value; const ls = buf.split("\n"); buf = ls.pop();
      for (const l of ls) { const e = JSON.parse(l); if (id !== T.turn) return;
        if (e.t === "heard") { mt.className = "text"; fill(mt, ...lit(e.text)); heard = e.text; row.raw = e.raw; if (e.raw) me.append(h("p", "raw", `Распознано дословно: «${e.raw}»`)); }
        if (e.t === "assess") { row.r = e.data; row.text = heard; const n = marked(e.data, heard); mt.replaceWith(n); mt = n; const w = wave(f32, e.data); wv.replaceWith(w); wv = w; const z = noticed(e.data).sort((a, b) => b.bad - a.bad); if (z.length) mt.after(h("button", { class: "note " + (z[0].red ? "error" : "maybe"), onclick: () => wordSheet(e.data, z[0].i) }, h("i", { title: "Серьёзность из 100" }, z[0].bad), h("span", {}, h("b", {}, z[0].word), " — " + z[0].text, z.length > 1 && h("small", {}, ` и ещё ${z.length - 1}`)))); count(); }
        if (e.t === "set") heed(e.set);
        if (e.t === "audio") { put(); if (e.text) { bt.lang = lang; bt.textContent = shown = (shown + " " + e.text).trim(); } chunk(e, bufs); }
        if (e.t === "say") { put(); bt.lang = target(); fill(bt, e.fix ? h("strong", {}, ...lit(e.text.slice(0, e.fix))) : "", ...lit(e.text.slice(e.fix))); }
        if (e.t === "notes" && e.text) { tr.textContent = e.text; tr.hidden = !S.tr; row.tr = true; }
        if (e.t === "error") { put(); bot.append(h("p", "trouble", ...e.text.split(/(openrouter\.ai\/\S+)/).map(x => x.startsWith("openrouter.ai/") ? h("a", { href: "https://" + x, target: "_blank", rel: "noopener" }, x) : x))); }
        if (e.t === "done") { if (e.empty) { me.remove(); T.rows.pop(); } else if (e.ms) { Object.assign(row, e); T.usd += e.usd || 0; T.last = row; put(); fill(end, ...tools(row, me, bufs, hello).filter(Boolean)); } }
        scroll(); } }
  } catch (e) { if (e.name !== "AbortError") { state("off", "Сбой: " + e.message); if (!heard) mt.textContent = "Не дошло до сервера"; } }
  if (id === T.turn) { T.abort = null; if (!T.speaking) T.bye ? finish() : rest(); }
}
function tools(row, me, bufs, hello) {     // под ответом: повторить, перевод, время и цена, «не то»; под своей репликой — «пропустил ошибку»
  const flag = (mark, word) => api(`api/mark/${row.turn}`, { mark, word }), link = (t, f, a = {}) => h("button", { class: "link", onclick: f, ...a }, t);
  if (row.turn && !hello && row.r) { const b = link("пропустил ошибку", () => { const box = sheet("Где я ошибся?", h("p", "dim", "Нажми на слово, которое ты произнёс неверно, а репетитор этого не заметил.")); box.append(h("div", "row", [...row.r.words.map(w => w.text), "вся фраза"].map(w => h("button", { onclick: async () => { try { await flag("пропустил ошибку", w); b.textContent = `отмечено: ${w}`; b.disabled = true; history.back(); } catch (x) { oops(x); } } }, w)))); }), z = noticed(row.r).length ? link("придираешься", async () => { try { await flag("зря"); z.textContent = "отмечено: зря"; z.disabled = true; } catch (x) { oops(x); } }, { title: "Я сказал правильно, поправка лишняя" }) : ""; me.append(h("div", "end", h("span", "dim", `точность ${row.r.score}`), b, z)); }
  return [bufs.length && link("▶ ещё раз", () => again(bufs)), row.tr && link("перевод", () => { set({ tr: !S.tr }); $$(".tr").forEach(x => x.hidden = !S.tr); }, { "aria-pressed": S.tr }), row.ms["первый звук"] && link(`${num(row.ms["первый звук"] / 1000, 1)} с · ${usd(row.usd)}`, () => costSheet(row), { title: "Куда ушло время" }), row.turn && link("не то", async e => { const b = e.target; try { await flag("не то"); b.textContent = "отмечено: не то"; b.disabled = true; } catch (x) { oops(x); } }, { title: "Ответ не о том или скучный: отметить в журнале" })];
}
function costSheet(row) { sheet("Куда ушло время", timeline(row, null), h("p", "dim", `Ноль — миг, когда ты замолчал. Реплика стоила ${usd(row.usd)}` + (T.usd ? `, весь разговор — ${usd(T.usd)}.` : "."))); }
function heed(d) {     // репетитор выполнил просьбу, сказанную вслух
  const { voice: v, end, lang, ...x } = d; if (end) T.bye = true;
  if (lang) { S.pair = native() + "-" + lang; api(at("api/prefs", { pair: S.pair }), { user: { pair: S.pair } }).then(async () => { ME = await api("api/me"); for (const k in FOLDER) if (!(k in x)) S[k] = ME.folder[k] ?? FOLDER[k]; if (v) S.voice = v; draw(); }).catch(oops); }
  set({ ...x, ...(v && { voice: v }) }); $("#chips").classList.remove("blink"); void $("#chips").offsetWidth; $("#chips").classList.add("blink");
}
/* ошибки разговора, собранные по словам: частые и важные сверху */
function mistakes(rows = T.rows, max = S.pick) {
  const m = new Map(); for (const t of rows) if (t.r) for (const q of noticed(t.r, max)) { const k = q.word.toLowerCase() + q.kind, x = m.get(k) || { q, r: t.r, n: 0, src: t.src }; x.n++; if (q.bad > x.q.bad) Object.assign(x, { q, r: t.r, src: t.src }); m.set(k, x); }
  return [...m.values()].sort((a, b) => b.n * 30 + b.q.bad - a.n * 30 - a.q.bad);
}
function count() { const n = mistakes().length, b = $("#fixes"); b.hidden = !n; b.querySelector("b").textContent = n; b.setAttribute("aria-label", `Показать ошибки: ${n}`); }
function mistakeList(z) { return h("ol", "mistakes", z.map(({ q, r, n, src }) => { const w = r.words[q.i]; return h("li", q.red ? "error" : "maybe", h("p", {}, h("i", { class: "bad", title: "Серьёзность из 100" }, q.bad), h("b", { lang: r.lang }, q.word), n > 1 && h("small", {}, ` ×${n}`), " — ", q.text), q.tip && h("p", "dim", q.tip), h("div", "row small", h("button", { class: "ear", onclick: () => hear(r, w, src).catch(oops) }, h("i"), "я"), ear(() => sayUrl(q.word, { lang: r.lang }), "надо"), h("button", { onclick: () => wordSheet(r, q.i, S.pick, src) }, "звуки"), h("button", { onclick: () => addSheet(q.word, r.text) }, "в словарик"))); })); }
function summary() {
  const z = mistakes(), n = T.rows.length, min = Math.max(1, Math.round((Date.now() - T.start) / 60000)), s = T.rows.filter(t => t.r).map(t => t.r.score);
  sheet(z.length ? "Что поправить" : "Ошибок не заметил", h("p", "dim", `${plural(n, "реплика", "реплики", "реплик")}, ${plural(min, "минута", "минуты", "минут")}, ${usd(T.usd)}.` + (s.length ? ` Средняя точность — ${Math.round(s.reduce((a, b) => a + b) / s.length)} из 100.` : "") + ` Придирчивость: ${C.picks[S.pick].name}.`), z.length ? mistakeList(z.slice(0, 12)) : h("p", {}, S.pick < 3 ? "На этой ступени придирчивости всё чисто. Хочешь строже — подними её и поговори ещё." : "Всё чисто, даже на самой строгой ступени."));
}
async function finish() { T.bye = false; const v = T.vad; T.vad = null; interrupt(); T.cut = null; if (v) await v.destroy(); loud(0); document.body.classList.remove("on"); draw(); state("off"); if (T.rows.some(t => t.r)) summary(); }
async function call() {
  if (T.vad) return finish();
  if (document.body.dataset.state === "mic") return;
  if (!ME.keys.OPENROUTER_API_KEY) return needKey();
  AC(); state("mic");
  try {
    T.vad = await vad.MicVAD.new(vadOptions({ redemptionMs: Math.max(400, S.pause * 1000), startOnLoad: true, submitUserSpeechOnPause: false,
      onFrameProcessed: p => { if (!T.speaking) loud(p.isSpeech); }, onSpeechRealStart: () => { interrupt(); state("hear"); }, onVADMisfire: () => { if (!T.speaking && !T.abort) rest(); }, onSpeechEnd: a => { interrupt(); turn(a); } }));
    document.body.classList.add("on"); T.start ||= Date.now(); draw(); if (T.rows.length || $("#log").children.length) rest(); else turn(null, true);
  } catch (e) { T.vad = null; state("off", micError(e)); }
}
function fresh(quiet) { api("api/reset?sid=" + T.sid, {}).catch(() => {}); T.sid = crypto.randomUUID(); T.rows = []; T.usd = 0; T.start = 0; T.cut = null; fill($("#log"), ); $("#hero").hidden = false; count(); if (!quiet) { state("off"); draw(); } }
$("#log").addEventListener("click", e => { if (e.target.matches(".w")) { $$(".w.on").forEach(x => x.classList.remove("on")); e.target.classList.add("on"); addSheet(e.target.textContent, e.target.closest("p").textContent, e.target.closest("p").lang); } });

/* ---------- всё, что меняется на ходу: полоска под рукой, подробности в окне ---------- */
const RATE = { "-3": "совсем медленно", "-2": "медленно", "-1": "чуть медленнее", 0: "обычный", 1: "чуть быстрее", 2: "быстро" };
function drawTalk() {
  const M = C.modes, chip = (label, value, open, cls = "") => h("button", { class: "chip " + cls, onclick: open }, h("small", {}, label), h("b", {}, value));
  const x = $("#chips").scrollLeft; fill($("#chips"), chip("режим", S.mode === "scene" ? "Сценка: " + C.scenes[S.scene].name : M[S.mode][0], modeSheet), chip("придирчивость", C.picks[S.pick].name, pickSheet), chip("голос", C.voices[target()][voice()].name, voiceSheet), chip("собеседник", chosen("talk").name, brainSheet), chip("темп", RATE[S.rate], paceSheet), chip("ещё", "уровень, паузы", moreSheet)); $("#chips").scrollLeft = x;
  const sc = C.scenes[S.scene], G = HELLO[target()];
  if (!ME.keys.OPENROUTER_API_KEY) fill($("#hero"), h("h1", { lang: target() }, G), h("p", {}, "Осталось одно: ключ OpenRouter. Через него работают собеседник, распознавание и голос, и платишь ты сам — около " + usd(hourly()) + " за час разговора."), h("ol", "steps", h("li", {}, "Заведи ключ на ", h("a", { href: KEYS[0][3], target: "_blank", rel: "noopener" }, "openrouter.ai/keys"), " и сразу поставь ему предел расходов, например $5."), h("li", {}, "Скопируй его и вставь сюда. Сервер хранит ключ зашифрованным.")), h("button", { class: "main", onclick: needKey }, "Вставить ключ"));
  else fill($("#hero"), h("h1", { lang: target() }, G), h("p", {}, native() === target() ? "Нажми на кнопку и говори. Отвечу голосом и подскажу, где звук или ударение ушли в сторону." : `Нажми на кнопку и говори: ${C.langs[target()].by}, а не хватит слов — ${tint(native()).toLowerCase()} я тоже понимаю.`),
    h("div", "now", h("p", {}, h("b", {}, M[S.mode][0]), " — ", M[S.mode][1] + "."), S.mode === "scene" && h("p", {}, `${sc.name}. Твоя задача: `, h("b", {}, sc.task + "."))),
    h("p", "dim", `Менять всё это можно и голосом: «не придирайся», «говори медленнее», «давай сыграем сценку». Час разговора — около ${usd(hourly())}.`));
  document.body.dataset.quiet = T.vad && (S.mode === "chat" || S.mode === "scene") ? "1" : "";
  $("#log .again")?.remove(); if (!T.vad && $("#log").children.length) $("#log").append(h("div", "again row", h("button", { onclick: summary }, "Что поправить"), h("button", { onclick: () => fresh() }, "С чистого листа")));
}
const HELLO = { ru: "Поговорим?", uk: "Поговоримо?", cs: "Popovídáme si?", en: "Shall we talk?", es: "¿Hablamos?" };
const soon = () => T.vad && h("p", "dim", "Подействует со следующей реплики.");
function modeSheet() { const b = sheet("Режим"), paint = () => fill(b, picks("Режим", Object.entries(C.modes).map(([k, [n, d]]) => [k, n, d]), S.mode, v => { set({ mode: v }); paint(); refocus(b, "Режим"); }), ...(S.mode === "scene" ? [h("h3", {}, "Сценка"), picks("Сценка", Object.entries(C.scenes).map(([k, v]) => [k, v.name, v.task]), S.scene, v => { set({ scene: v }); })] : []), soon() || ""); paint(); }
function pickSheet() {
  const ex = Q[target()]?.exam?.picks, D = ["Только то, из-за чего могут не понять", "Заметные ошибки, не чаще раза в две реплики", "Всё, что ясно слышно", "И сомнительное тоже: будут ложные пометки"];
  const b = sheet("Придирчивость", picks("Придирчивость", C.picks.map((p, i) => [i, p.name[0].toUpperCase() + p.name.slice(1), D[i] + (ex ? `. На экзамене ловит ${ex[i][0]}% ошибок, зря — в ${ex[i][1]}% верных фраз` : ""), `от ${p.at}`]), S.pick, v => { set({ pick: +v }); count(); }),
    h("p", "dim", "Число справа — с какой серьёзности (0–100) ошибка считается. Репетитор помнит твои привычки: постоянную ошибку замечает раньше, случайную — позже."), soon());
}
function voiceSheet() { sheet("Голос", soon(), voiceList()); }
function brainSheet() { sheet("Собеседник", soon(), h("p", {}, "Кто придумывает ответы. На поправки это не влияет: их решают правила, а не нейросеть."), modelList("talk")); }
function paceSheet() { sheet("Темп речи", soon(), picks("Темп", Object.entries(RATE).sort((a, b) => a[0] - b[0]).map(([k, v]) => [k, v[0].toUpperCase() + v.slice(1)]), S.rate, v => set({ rate: +v }))); }
function moreSheet() {
  sheet("Ещё о разговоре", native() !== target() && opt("Твой уровень", seg("Уровень", ["A1", "A2", "B1", "B2"].map(x => [x, x]), S.level, v => set({ level: v }))),
    opt("Ждать после твоей фразы", seg("Пауза", [[.6, "0,6 с"], [.8, "0,8 с"], [1.2, "1,2 с"], [2, "2 с"]], S.pause, v => set({ pause: +v }))), opt("Сохранять беседы и записи", seg("Журнал", [[1, "да"], [0, "нет"]], +S.log, v => set({ log: !!+v }))),
    h("p", "dim", "Пауза сменится, когда начнёшь разговор заново. Без записей не будет истории слов и статистики."), h("h3", {}, "Другие модели"), h("div", "row", [["stt", "Кто слушает слова"], ["guess", "Кто угадывает смысл"]].map(([s, t]) => h("button", { onclick: () => sheet(t, soon(), modelList(s)) }, `${t}: ${chosen(s).name}`))), h("p", {}, h("button", { class: "link", onclick: () => jump("inside") }, "Посмотреть, как всё устроено"), " ", h("button", { class: "link", onclick: () => jump("inside/agents") }, "Какие указания у моделей")));
}
function needKey() { sheet("Нужен ключ", h("p", {}, "Разговор оплачивается твоим ключом OpenRouter. Его создают на openrouter.ai → Keys; там же ставят предел расходов."), h("div", "row", h("button", { class: "main", onclick: () => jump("me") }, "Добавить ключ"))); }
