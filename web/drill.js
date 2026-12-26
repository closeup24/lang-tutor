"use strict";
/* Звуки и тренировка. Тренировка идёт сама, без касаний: образец → «теперь ты» → сравнение → «почти» или «вот оно» → снова.
   Микрофон открываем один раз на всю тренировку: пока говорит образец, он на паузе. Любое касание начинает новый круг, прежний тихо кончается (off). */
(() => {
const svg = html => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; }, STOP = {};
const EAR = "~ear", enc = encodeURIComponent, hold = ms => new Promise(r => setTimeout(r, ms));
let coins = 0, dr = null, cameFrom = "#sounds";
const HUES = { mint: "#7ad6ba", sun: "#ffce51", sky: "#8fccea" };
const soundLink = (id, word) => "#drill/" + enc(id) + (word ? "/" + enc(word) : "");
function letter(ch, level = null, { size = 64, color } = {}) {     // литера: жетон со звуком, налитый до уровня 0–100; пунктир — «получилось»
  const id = "coin" + ++coins, n = ch.normalize("NFC").replace(/\p{M}/gu, "").length,
    e = svg(`<svg class="dr-coin" viewBox="0 0 100 108" width="${size}" height="${Math.round(size * 1.08)}" aria-hidden="true" stroke="#162641" stroke-width="4">
    <clipPath id="${id}"><circle cx="50" cy="50" r="46"/></clipPath><circle class="edge" cx="50" cy="58" r="46" fill="#dfc38a"/><circle class="face" cx="50" cy="50" r="46" fill="#fff9e5"/>
    <g clip-path="url(#${id})" stroke="none"><g class="fill"><path class="wave" d="M-60 0q14-6 28 0t28 0 28 0 28 0 28 0 28 0 28 0V120H-60Z"/></g>
      <path class="aim" d="M9 27H91" stroke="#162641" stroke-width="3" stroke-dasharray=".1 7" stroke-linecap="round"/></g>
    <circle class="rim" cx="50" cy="50" r="46" fill="none"/><path class="shine" d="M15 38Q20 22 34 15" fill="none" stroke="#fff" stroke-width="5" stroke-linecap="round"/>
    <text x="50" y="${n > 2 ? 61 : n > 1 ? 65 : 69}" text-anchor="middle" font-size="${n > 3 ? 27 : n > 2 ? 32 : n > 1 ? 43 : 58}" font-weight="800" fill="#162641" stroke="none"></text></svg>`);
  e.querySelector("text").textContent = ch;
  e.level = v => { e.classList.toggle("none", v == null); e.style.setProperty("--y", 96 - .92 * (v ?? 0) + "px"); e.style.setProperty("--in", HUES[color] || color || ((v ?? 0) >= 75 ? "#7ad6ba" : "#ffce51")); };
  e.level(level); return e;
}
// нужный звук подчёркнут
const marked = (text, hit) => { const e = h("span", { lang: target() }); hit ? e.append(text.slice(0, hit[0]), h("em", {}, text.slice(...hit)), text.slice(hit[1])) : e.append(text); return e; };
const cap = s => s && s[0].toUpperCase() + s.slice(1);

/* ---------- раздел «Звуки» ---------- */
async function soundsPage() {
  const box = $("#sounds"), pair = S.pair, here = () => S.pair === pair && document.body.dataset.page === "sounds"; if (box.dataset.pair !== pair) fill(box, h("p", "wait dr-wait", "Открываю звуки…"));
  let d, t; try { [d, t] = await Promise.all([api("api/drill"), api("api/today").catch(() => ({}))]); } catch (e) {
    return here() && fill(box, h("p", "dr-wait", e.message), h("div", "row center", h("button", { class: "main", onclick: soundsPage }, "Ещё раз"))); }
  if (!here()) return; box.dataset.pair = pair;
  const all = d.sounds, x = t.sound || all.find(s => s.due) || all.find(s => (s.level ?? 0) < d.clean) || all[0]; if (!x) return fill(box, h("p", "dr-wait", "Для этого языка звуков пока нет."));
  const tile = s => h("a", { class: "dr-tile", href: soundLink(s.id), "aria-label": `${s.letter}, ${s.word}: ${s.level == null ? "ещё не звучал" : s.level + " из 100"}` }, letter(s.letter, s.level, { size: 76 }),
    h("span", { lang: target() }, s.word));
  const part = (name, list) => list.length > 0 && [h("h2", {}, name), h("div", "dr-board", list.map(tile))];
  fill(box, h("section", "sky dr-today", h("div", "dr-in", h("div", "dr-lang", pairButton()),
      h("h1", {}, "Начни с этого"), h("div", "dr-first", letter(x.letter, x.level, { size: 128 }),
        h("div", "stack", h("strong", { lang: target() }, x.word), x.tr && h("span", {}, x.tr), h("small", {}, x.why ? cap(x.why) : x.as && cap(x.as)))),
      h("div", "dr-two", h("a", { class: "primary", href: soundLink(x.id, t.sound && x.word) }, icon("mic", 22), "Потренировать"),
        x.ear !== false && h("a", { class: "outline", href: soundLink(x.id, EAR) }, icon("ear", 22), "На слух")))),
    h("section", "dr-in dr-all", part("Подтянуть", all.filter(s => s.level != null && s.level < d.clean)), part("Получаются", all.filter(s => s.level >= d.clean)),
      part("Ещё не звучали", all.filter(s => s.level == null)))); scrollTo(0, 0);
}

/* ---------- тренировка: экран ---------- */
const PHASES = { ready: ["sky", "Послушай и повтори"], sample: ["mint", "Послушай"], wait: ["neutral", "Твоя очередь"], you: ["sun", "Теперь ты"], hush: ["sky", "Скажи вслух"], think: ["lilac", "Сравниваю"],
  allow: ["neutral", "Нужен микрофон"], lost: ["neutral", "Нет связи"], unsure: ["sky", "Не расслышал"], almost: ["sky", "Почти"], yes: ["mint", "Вот оно!"],
  pause: ["neutral", "Пауза"], done: ["mint", "Получилось"], later: ["neutral", "Оставим на завтра"], ask: ["lilac", "Что прозвучало?"], right: ["mint", "Верно"], wrong: ["sky", "Нет, другое"],
    heard: ["mint", "На слух готово"], mute: ["neutral", "Пока без голоса"] };
const step = d => d.steps[d.i], other = () => jump("#sounds"), talkNow = () => jump("#talk");
const bars = () => h("span", { class: "dr-bars", "aria-hidden": "true" }, [1, 2, 3, 4, 5].map(i => h("i", { style: "--i:" + i })));
async function drillPage(id, word) {
  stopDrill(); const box = $("#drill"), hash = location.hash; if (!id) return jump("#sounds"); fill(box, h("p", "wait dr-wait", "Готовлю звук…"));
  let data; try { data = await api("api/drill/" + enc(id) + (word && word !== EAR ? "?word=" + enc(word) : "")); }
  catch (e) { return location.hash === hash && fill(box, h("p", "dr-wait", e.message),
    h("div", "row center", h("button", { class: "main", onclick: () => drillPage(id, word) }, "Ещё раз"), h("button", { class: "link", onclick: other }, "К звукам"))); }
  if (location.hash !== hash) return;
  const last = data.takes?.at(-1), d = dr = { id, word, data, steps: route3(data, word, last?.level), i: 0, t: 0, v: 0, fails: 0, quiet: 0, tries: last ? [{ level: last.level, turn: last.turn, old: true }] : [],
    hands: localStorage.hands !== "0", q: Promise.resolve(), ear: word === EAR && data.ear?.length > 0, clips: {} };
  let lost; d.mute = !(await clip(d, d.ear ? data.ear[0].a : step(d).text).catch(() => lost = true)); if (dr !== d) return;     // образца нет — сразу знаем и не обещаем «Послушай»
  d.coin = letter(d.ear ? "?" : data.letter, d.ear ? null : last?.level ?? null, { size: 200 }); d.coin.classList.add("hero"); d.coin.classList.toggle("quiz", d.ear);
  d.title = h("h1", { "aria-live": "polite" }); d.goal = h("button", { class: "dr-goal", onclick: () => replay(d) }); d.tr = h("p", "dr-tr"); d.help = h("div", "dr-help"); d.acts = h("div", "dr-acts");
  d.toggle = h("button", { class: "dr-hands", role: "switch", "aria-checked": d.hands,
    onclick: () => { d.hands = !d.hands; localStorage.hands = d.hands ? 1 : 0; d.toggle.setAttribute("aria-checked", d.hands);
    if (d.hands && ["wait", "almost", "yes", "unsure", "hush"].includes(d.phase)) run(d, "you"); else paint(d); } }, "Без рук", h("i", "dr-switch"));
  d.field = h("section", "dr-field", h("div", "dr-top", h("button", { class: "dr-back", onclick: () => jump(cameFrom) }, icon("back"), cameFrom.startsWith("#talk") ? "Разговор" : "Звуки"),
    !d.ear && (d.dots = h("span", { class: "dr-dots", role: "img" })), d.ear ? d.count = h("span", "dr-count") : d.toggle),
    h("div", "dr-stage", bars(), h("div", "dr-hero", d.coin,
      h("span", { class: "dr-stars", "aria-hidden": "true" }, [1, 2, 3,
      4].map(i => svg(`<svg viewBox="0 0 30 30" class="s${i}" fill="#ffce51" stroke="#162641" stroke-width="2.4" stroke-linejoin="round"><path d="M15 2Q17 13 28 15 17 17 15 28 13 17 2 15 13 13 15 2Z"/></svg>`)))),
      bars()), d.title, d.goal, d.tr);
  fill(box, d.field, h("section", "dr-body", d.help, d.acts));
  // зашли прямо по адресу: звук браузер даёт только после касания
  if (lost) paint(d, "lost"); else if (d.ear && d.mute) paint(d, "mute"); else if (navigator.userActivation && !navigator.userActivation.hasBeenActive) paint(d, "ready"); else d.ear ? ask(d) : run(d);
}
function stopDrill() {     // ушли со страницы: микрофон закрыт, звук остановлен
  const d = dr; if (!d) return; dr = null; quit(d); d.lock?.then(l => l?.release()).catch(() => {}); d.stream?.getTracks().forEach(t => t.stop());
    d.mic?.catch(() => {}).then(() => { d.stream?.getTracks().forEach(t => t.stop()); d.vad?.destroy(); });
}
function quit(d) { d.t++; d.line = ""; try { one?.stop(); } catch {} d.heard?.(null); d.help?.removeAttribute("data-on"); }
addEventListener("hashchange", e => { const was = new URL(e.oldURL).hash; if (!location.hash.startsWith("#drill")) stopDrill(); else if (!was.startsWith("#drill")) cameFrom = was || "#talk"; });
document.addEventListener("visibilitychange", () => { if (document.hidden && dr && !["ready", "allow", "lost", "done", "later", "heard"].includes(dr.phase)) pause(dr); });
const pause = d => { quit(d); paint(d, "pause"); };
// Кнопку под пальцем не подменяем: часть экрана рисуется заново, только когда меняется её содержание.
function keep(box, key, make) {
  if (box.dataset.key === key) return; box.dataset.key = key; const k = box.contains(document.activeElement) && document.activeElement.dataset.k; fill(box, make());
    if (k != null && k !== false) (box.querySelector(`[data-k="${k}"]`) || box.querySelector("button"))?.focus({ preventScroll: true });
}
function paint(d, phase = d.phase, title) {
  const [color, name] = PHASES[d.phase = phase], s = step(d), r = d.r, P = d.ear && d.pair;
  d.field.className = "dr-field " + color; d.field.dataset.phase = phase; title ||= d.ear && phase === "ready" ? "На слух" : name; if (d.title.textContent !== title) d.title.textContent = title;
  const goal = d.ear ? (["right", "wrong"].includes(phase) ? P[d.right] : "") : s.text; d.goal.classList.toggle("empty", !goal); d.goal.classList.toggle("long", goal.length > 12);
  const key = goal + !!d.mute; if (d.goal.dataset.key !== key) {
    d.goal.dataset.key = key; fill(d.goal, marked(goal, d.ear ? null : s.hit), !d.mute && icon("audio", 25)); d.goal.setAttribute("aria-label", (d.mute ? "Повторить: " : "Послушать образец: ") + goal); }
  if (d.dots) { const at = phase === "done" ? d.steps.length : d.i + (phase === "yes"); d.dots.setAttribute("aria-label", `Ступень ${d.i + 1} из ${d.steps.length}`);
    fill(d.dots, d.steps.map((_, i) => h("i", i < at ? "on" : ""))); }
  d.tr.textContent = d.ear ? (goal ? sense(P, d.right) : "") : s.tr || (s.kind === "part" ? "слог" : ""); help(d, phase, s, r); acts(d, phase, s);
}
// «быть, а не „квартира“» — смысл каждого из двух слов
const sense = (P, k) => { const m = (P.tr || "").match(/^(.+?), а не «(.+)»$/); return m ? m[k === "a" ? 1 : 2] : k === "a" ? P.tr || "как надо" : "с ошибкой"; };
function picture(D, was) {     // чем звук отличается: положение языка; у долготы и ударения — длина слогов
  if (D.kind !== "length" && D.kind !== "stress") return mouth(D.mouth, { was, voice: D.voice });
  const long = D.kind === "stress" || /[\u0301\u030a]/.test(D.letter.normalize("NFD")),
    bar = (x, w, h, on) => `<rect x="${x}" y="${84 - h / 2}" width="${w}" height="${h}" rx="13" fill="${on ? "#7ad6ba" : "#fff9e5"}" stroke="#162641" stroke-width="4"/>`;
  const about = D.kind === "stress" ? "Один слог длиннее и громче остальных" : long ? "Долгая гласная вдвое длиннее краткой" : "Краткая гласная вдвое короче долгой";
  return svg(`<svg viewBox="0 0 200 168" class="mouth" role="img" aria-label="${about}">${D.kind === "stress" ? bar(22, 34, 34) + bar(68, 66, 84, 1) + bar(146, 34, 34) : bar(22, 46, 50, !long) + bar(82, 96, 50,
    long)}</svg>`);
}
function help(d, phase, s, r) {
  const D = d.data, end = ["done", "later"].includes(phase), miss = r && !r.got && !r.unsure && !end && r.mouth, tip = r && !r.got && !end && r.tip || D.tip || "",
    [first, rest] = tip.match(/^(.+?[.!?])\s+(.+)$/s)?.slice(1) || [tip, ""];
  if (d.ear) { d.count.textContent = d.pair && phase !== "heard" ? `${Math.min(6, d.n + (phase === "ask" ? 1 : 0))} из 6` : ""; reveal(d, phase); }
  const line = phase === "allow" ? "Сейчас спросят разрешение — нажми «Разрешить»." : phase === "lost" ? "Проверь интернет и нажми «Ещё раз»." : ["unsure", "pause"].includes(phase) && d.line;
  if (line) return keep(d.help, phase + line, () => h("p", "dr-line", line));
  if (phase === "mute") return keep(d.help, phase, () => h("p", "dr-line", "Слушать пока нечего: образцы голоса ещё не записаны. Сказать самому уже можно."));
  if (d.ear) return keep(d.help, "ear" + d.n + phase, () => phase === "heard" ? h("p", "dr-line",
    `Верно ${d.ok} из ${d.n}. ${d.ok === d.n ? "Разницу слышишь — теперь скажи сам." : "Разницу ловишь ухом — рту будет проще."}`) :
    d.pair && phase !== "pause" && h("div", "dr-pair", ["a", "b"].map(k => h("button",
      { "data-k": k, class: phase === "ask" ? "" : k === d.right ? "correct" : k === d.said ? "error" : "", onclick: () => phase === "ask" ? answer(d, k) : again(d, k) },
      h("strong", { lang: target() }, d.pair[k]), h("small", {}, sense(d.pair, k))))));
  const mine = d.tries.filter(x => !x.old), now = mine.at(-1), was = d.tries.find(x => x !== now),
    pairOf = end && was && now ? [["was", "Сначала", was], ["mine", "Сейчас", now]] : r && !r.unsure && now ? [["mine", "Как вышло", now], ...(d.mute ? [] : [["model", "Образец"]])] : null;
  const fails = end || phase === "yes" ? null : h("button", { class: "dr-tip", "data-k": "tip", "aria-label": "Как сказать. " + tip, onclick: () => tipSheet(d, miss, tip) }, picture(D, miss),
    h("span", "stack", h("strong", {}, first.replace(/\.$/, "")), rest && h("small", {}, rest)), icon("next", 20));
  keep(d.help, [end ? phase : phase === "yes", tip, d.tries.length, d.i, !!d.mute].join("|"), () => [fails,
    phase === "later" && h("p", "dr-line", now && was && now.level > was.level + 4 ? `Было ${was.level}, стало ${now.level}. Завтра начнём отсюда.` : "Этот звук ставится не за один день. Завтра начнём отсюда.", deaf(d) && " А пока поймай разницу на слух — рту станет проще."),
    pairOf && h("div", "dr-two", pairOf.map(([k, name, x]) => h("button",
      { class: "dr-hear " + k, "data-k": k, onclick: () => { if (!end && (d.hands || ["sample", "you", "think"].includes(d.phase))) pause(d); else quit(d); voiceOf(d, k, x).catch(oops); } }, icon("play", 20), name))),
    d.tries.length > 0 && h("ol", { class: "dr-steps", "aria-label": "Попытки" },
      (end && d.tries.length > 4 ? [d.tries[0], ...d.tries.slice(-3)] : d.tries.slice(end ? -4 : -3)).map(x => h("li", {}, letter(D.letter, x.level, { size: 38 }), h("b", {}, x.level))),
      !end && h("li", {}, letter(D.letter, null, { size: 38 }))),
    end && r?.others?.length > 0 && h("p", "dim", "Ещё подтянуть здесь: " + r.others.map(x => x.letter).join(", "))]);
}
function reveal(d, phase) {     // ответ дан — на литере буква, которая прозвучала
  const P = d.pair, said = P && ["right", "wrong"].includes(phase) ? P[d.right] : "", sign = s => s.normalize("NFC").match(/\P{M}\p{M}*/gu) || [], i = said && sign(P.a).findIndex((c, k) => c !== sign(P.b)[k]);
  d.coin.querySelector("text").textContent = said ? d.data.kind === "stress" ? said.match(/\P{M}\u0301/u)?.[0] || d.data.letter : sign(said)[Math.max(0, i)] || "∅" : phase === "heard" ? d.data.letter : "?"; d.coin.level(said ? 100 : phase === "heard" ? d.ok / d.n * 100 : null);
}
function acts(d, phase, s) {
  const b = (k, cls, ic, text, f, more) => h("button", { "data-k": k, class: cls, onclick: f, ...more }, ic && icon(ic, 22), text),
    go = (text, from, ic = "mic") => b("go", "primary", ic, text, () => d.ear ? ask(d) : run(d, from));
  const slow = () => b("slow", "soft", "clock", "Медленнее", () => { d.slow = !d.slow; run(d); }, { "aria-pressed": !!d.slow }), pace = (...x) => d.mute ? x : [slow(), ...x],
    stop = () => b("stop", "soft", "pause", "Пауза", () => pause(d));
  const next = d.next != null && d.steps[d.next], paid = !!ME.keys?.OPENROUTER_API_KEY, ear = (cls, text = "На слух") => b("ear", cls, "ear", text, () => jump(soundLink(d.id, EAR))),
    kind = ["allow", "lost"].includes(phase) ? phase : d.ear ? "ear" : phase === "done" || phase === "later" || phase === "pause" ||
    phase === "ready" ? phase : d.hands ? "auto" : phase === "yes" ? "yes" : ["almost", "unsure", "hush"].includes(phase) ? "again" : phase === "wait" ? "wait" : "busy";
  const row = { allow: () => [], lost: () => [go("Ещё раз", "", "repeat")], ready: () => [go("Начать", "", "play")], pause: () => pace(go("Дальше", "", "play")), auto: () => pace(stop()), busy: () => pace(stop()), wait: () => pace(go("Моя очередь", "you")),
    again: () => pace(go("Ещё раз", "you")), yes: () => [go(next ? next.kind === "phrase" ? "Теперь фраза" : "Дальше" : "Готово", "next", "next")],
    done: () => paid ? [b("other", "outline", "", "Другой звук", other), b("talk", "primary", "talk", "В разговор", talkNow)] : [!d.mute && d.data.ear?.length > 0 && ear("outline"), b("other", "primary", "", "Другой звук", other)],     // без ключа разговора нет — туда и не зовём
      later: () => [paid ? b("talk", "outline", "", "В разговор", talkNow) : deaf(d) && b("other", "outline", "", "Другой звук", other), deaf(d) ? ear("primary") : b("other", "primary", "", "Другой звук", other)],
    ear: () => phase === "heard" || phase === "mute" ? [go2(d, b)] : phase === "pause" ||
      phase === "ready" ? [go("Слушать", "", "play")] : [b("again", "soft", "repeat", "Ещё раз", () => ask(d, true)), b("skip", "soft", "mic", "Сказать", () => speak(d))] }[kind];
  keep(d.acts, kind + (d.ear ? ["heard", "mute"].includes(phase) ? 1 : phase === "pause" || phase === "ready" ? 2 : 3 : "") + !!d.slow + !!d.mute + (kind === "yes" ? next?.kind : ""), row);
}
const deaf = d => !d.mute && d.data.ear?.length > 0 && !(d.data.hearing?.n >= 6 && d.data.hearing.rate >= 80);     // разницу ещё не слышит — говорить рано
const go2 = (d, b) => b("go", "primary", "mic", d.mute ? "Сказать" : "Теперь сказать", () => speak(d)), speak = d => { const to = soundLink(d.id); location.hash === to ? route() : jump(to); };
function tipSheet(d, miss, tip) {     // разрез рта крупно; тренировка ждёт
  if (!["ready", "wait"].includes(d.phase)) pause(d);
  sheet("Как сказать " + d.data.letter, h("div", "mouth-diagram dr-mouth", picture(d.data, miss)), h("p", {}, tip), d.data.as && h("p", {}, cap(d.data.as) + "."),
    miss && miss !== d.data.mouth && !["length", "stress"].includes(d.data.kind) && h("p", "dim", "Пунктир — где язык был, жёлтая точка — где нужен."),
    !d.mute && h("button", { class: "outline full", onclick: () => model(d).catch(oops) }, icon("audio", 24), "Послушать"));
}

/* ---------- звук: образец, своя запись, сигналы ---------- */
const clip = (d, text, { v = 0, slow } = {}) => d.clips[[text, v, !!slow]] ??= (async () => {     // запись образца; нет её — озвучит синтез, нет и ключей — null: тренируемся без голоса
  const get = async url => { const r = await fetch(at(url)).catch(() => { delete d.clips[[text, v, !!slow]]; throw new Error(LOST); }); return r.status === 200 ? r.arrayBuffer() : null; };     // обрыв сети — не «образца нет»: спросим снова
  const b = await get(sampleUrl(text, { v, slow })) || !d.noSay && await get(sayUrl(text, slow ? { rate: -2 } : {})) || (v || slow) && await get(sampleUrl(text)); if (!b) d.noSay = true; return b || null;
})();
async function spoken(d, text, o) { const t = d.t, b = await clip(d, text, o); if (dr !== d || d.t !== t) return; d.mute = !b; if (b) await play(b); }
const manner = d => ({ v: d.v, slow: d.slow }), model = d => spoken(d, step(d).text, manner(d));
async function voiceOf(d, k, x) {     // «Как вышло», «Сначала», «Образец»: кнопка обведена, пока звучит
  d.help.dataset.on = k; try { if (k === "model") await model(d);
    else if (x.blob) { const long = x.kind === "phrase" && x.to; await play(await x.blob.arrayBuffer(), long ? x.from - .4 : 0, long ? x.to + .5 : undefined); } else await play("api/voice/" + x.turn); } finally {
    if (d.help.dataset.on === k) delete d.help.dataset.on; }
}
function beep(...tones) {     // тихие сигналы: [частота, начало, длина]
  const c = AC(); for (const [f, at, len] of tones) { const o = c.createOscillator(), g = c.createGain(), t = c.currentTime + at; o.type = "sine"; o.frequency.value = f; g.gain.setValueAtTime(0, t);
    g.gain.linearRampToValueAtTime(.09, t + .012); g.gain.exponentialRampToValueAtTime(.0008, t + len); o.connect(g).connect(c.destination); o.start(t); o.stop(t + len); }
}

/* ---------- микрофон ---------- */
const openMic = d => d.mic ??= (async () => {
  d.vad = await vad.MicVAD.new(eager({ startOnLoad: false, redemptionMs: 850, submitUserSpeechOnPause: false, getStream: async () => d.stream = d.stream?.active ? d.stream : await micStream(), pauseStream: async () => {},
    resumeStream: async s => s,
    onFrameProcessed: (p, f) => { if (d.heard && f) d.field.style.setProperty("--lvl", Math.min(1, Math.sqrt(f.reduce((a, x) => a + x * x, 0) / f.length) * 9).toFixed(2)); },
    onSpeechStart: () => d.heard && limit(d, 12), onVADMisfire: () => d.heard && limit(d, 8), onSpeechEnd: (a, early) => d.heard?.(Object.assign(wav(a), { early })) }, () => d.heard ? {} : null));
  await d.vad.start(); if (!d.heard) await d.vad.pause();
})();
const unasked = async () => { try { return (await navigator.permissions.query({ name: "microphone" })).state === "prompt"; } catch { return false; } };
const permit = d => d.asking ??= micStream().then(s => dr === d ? d.stream = s : s.getTracks().forEach(t => t.stop())).finally(() => d.asking = null);     // ушли, не ответив, — микрофон не оставляем
const noMic = (d, e) => { if (e === STOP || dr !== d) return; if (!navigator.onLine) return paint(d, "lost"); paint(d, "pause", "Нет микрофона"); micSheet(e, () => dr === d && run(d)); };
const limit = (d, s) => { clearTimeout(d.timer); d.timer = setTimeout(() => d.heard?.(null), s * 1000); }, sw = (d, on) => d.q = d.q.then(() => dr === d && (on ? d.vad.start() : d.vad.pause())).catch(() => {});
// одна фраза; тишина — null
const phrase = d => new Promise(ok => { d.heard = a => { clearTimeout(d.timer); d.heard = null; d.field.style.setProperty("--lvl", 0); sw(d, false); ok(a); }; limit(d, 8); d.vad.setOptions({ redemptionMs: step(d).kind === "phrase" ? 850 : 600 }); sw(d, true); });     // в слове пауз не бывает — ждём меньше

/* ---------- круг тренировки ---------- */
const circle = d => { quit(d); const t = d.t; return async p => { const x = await p; if (dr !== d || d.t !== t) throw STOP; return x; }; };     // ждём шаг; за это время ушли или нажали другое — круг кончен
const broke = (d, e, title) => { if (e === STOP || dr !== d) return; if (e.message === LOST) return paint(d, "lost"); paint(d, "pause", title); oops(e); };
function replay(d) { if (d.ear) return again(d, d.right); if (["done", "later", "ready"].includes(d.phase)) return d.mute ? null : model(d).catch(oops); run(d); }
async function run(d, from = "") {     // from: "" — с образца, "you" — сразу моя очередь, "next" — следующая ступень
  const on = circle(d); if (from === "next") { if (d.next == null) return paint(d, "done"); forward(d); from = ""; }
  try {
    if (!d.stream?.active && await on(unasked())) { paint(d, "allow"); try { await on(permit(d)); } catch (e) { return noMic(d, e); } }     // впервые: сначала разрешение, иначе образец звучит под окном запроса
    openMic(d).catch(() => {}); d.lock ??= navigator.wakeLock?.request("screen").catch(() => null);
    for (;;) {
      const s = step(d); if (from !== "you") {
        if (!d.mute) paint(d, "sample", d.say); d.mute = !(await on(clip(d, s.text, manner(d)))); if (!d.mute) { paint(d, "sample", d.say); d.say = ""; await on(model(d)); d.v ^= 1; }
        if (!d.hands) return paint(d, "wait", d.mute && d.say);
      }
      from = ""; try { await on(openMic(d)); } catch (e) { if (e !== STOP) d.mic = null; return noMic(d, e); }
      paint(d, "you", d.mute && (d.say || "Скажи вслух")); d.say = ""; beep([880, 0, .07]); await on(hold(120)); const a = await on(phrase(d));
      if (!a) { if (++d.quiet > 1) return paint(d, "pause"); paint(d, "hush"); if (!d.hands) return; await on(hold(1100)); continue; }
      paint(d, "think"); const r = await on(api(`api/drill/${enc(d.id)}?text=${enc(s.text)}`, a)); d.quiet = 0;
      if (r.unsure) {     // не засчитываем и говорим, что исправить; второй раз подряд — снова образец, третий — пауза
        const other = r.why === "other", what = s.kind === "phrase" ? "эту фразу" : `«${s.text}»`; d.vague = (d.vague || 0) + 1;
        if (d.vague > 2) { d.vague = 0; d.line = other ? `Скажи только ${what} и нажми «Дальше».` : "Поднеси телефон ближе и нажми «Дальше»."; return paint(d, "pause", other ? "Другое слово?" : "Плохо слышно"); }
        d.line = other ? `Скажи только ${what}.` : "Скажи громче, телефон ближе."; paint(d, "unsure", other ? "Другое слово?" : ""); if (!d.hands) return;
        await on(hold(1900)); d.line = ""; from = d.vague === 1 ? "you" : ""; continue;
      }
      d.r = r; d.vague = 0; d.tries.push({ level: r.level, turn: r.turn, blob: a, from: r.from, to: r.to, kind: s.kind }); d.coin.level(r.level);
      if (r.got) {
        d.fails = 0; d.next = d.i + 1 < d.steps.length ? d.i + 1 : null; paint(d, "yes"); beep([660, .25, .16], [990, .4, .34]); if (!d.hands) return;
        await on(hold(1900)); if (d.next == null) return paint(d, "done"); forward(d); continue;
      }
      const again = ++d.fails < 3; paint(d, "almost", r.level < 45 ? "Ещё разок" : ""); beep([440, .25, .12], [440 + r.level * 2.2, .38, .2]);
      if (!again && !easier(d)) { await on(hold(1500)); return paint(d, "later"); }
      if (!d.hands) return; await on(hold(1000)); if (!again) continue;
      await on(voiceOf(d, "mine", d.tries.at(-1))); await on(hold(250)); if (!d.mute) await on(voiceOf(d, "model")); d.v ^= 1; await on(hold(200)); from = "you";
    }
  } catch (e) { broke(d, e, "Не получилось"); }
}
function route3(data, word, level) {     // маршрут на минуту: слово из поправки (или слог, если звук ещё слабый) → слова → фраза; берём то, чего давно не было
  const S = [...data.steps], used = Object.fromEntries((data.takes || []).map(x => [x.text, x.at])),
    take = kind => { const z = S.filter(s => s.kind === kind).sort((a, b) => (used[a.text] || 0) - (used[b.text] || 0) || Math.random() - .5)[0]; if (z) S.splice(S.indexOf(z), 1); return z; };
  const own = word && S[0]?.text.toLowerCase() === word.toLowerCase() && S.shift(), first = !own && S.find(s => s.kind === "word"); if (first) S.splice(S.indexOf(first), 1);     // первым словом — то, что на плитке
  const z = [own || (level ?? 0) < 60 && take("part"), first, take("word"), take("phrase")].filter(Boolean);
    return z.length ? z : data.steps;
}
function forward(d) { d.i = d.next; d.next = null; d.fails = 0; d.r = null; d.slow = false; d.say = step(d).kind === "phrase" ? "Теперь фраза" : ""; }
function easier(d) {     // третья неудача: не то же самое в четвёртый раз, а проще; один раз уже упрощали — на завтра
  if (d.eased) return false; d.eased = true; d.fails = 0; d.slow = true; const p = d.data.steps.find(s => s.kind === "part");
    if (p && step(d).kind !== "part") { d.steps.splice(d.i, 0, p); d.say = "Давай проще"; } else d.say = "Давай медленнее"; return true;
}

/* ---------- на слух: какое из двух прозвучало ---------- */
async function ask(d, same) {
  const on = circle(d); d.n ??= 0; d.ok ??= 0; if (d.n >= 6) return paint(d, "heard");
  if (!same || !d.pair || d.said) { d.pair = d.data.ear[d.n % d.data.ear.length]; d.right = Math.random() < .5 ? "a" : "b"; d.v = Math.floor(Math.random() * 4); d.said = null; }
  try { if (!(await on(clip(d, d.pair[d.right], { v: d.v })))) { d.mute = true; return paint(d, "mute"); } paint(d, "ask"); await on(hold(350)); await on(aloud(d)); } catch (e) { broke(d, e); }
}
async function aloud(d, k) {     // звучит вариант k; без k — загаданный, кнопку не выдаём
  if (k) d.help.dataset.on = k; d.field.dataset.sound = 1; try { await spoken(d, d.pair[k || d.right], { v: d.v }); } finally { delete d.help.dataset.on; delete d.field.dataset.sound; }
}
async function answer(d, k) {
  const on = circle(d), right = k === d.right; d.said = k; d.n++; if (right) d.ok++; api(`api/drill/${enc(d.id)}/ear`, { right, text: d.pair.a }).catch(() => {});
  paint(d, right ? "right" : "wrong"); beep(...(right ? [[660, 0, .14], [990, .13, .28]] : [[330, 0, .22]]));
  try { await on(hold(right ? 1100 : 700)); if (!right) for (const x of [d.right, k]) { await on(aloud(d, x)); await on(hold(400)); } ask(d); } catch (e) { broke(d, e); }
}
async function again(d, k) { const on = circle(d); try { await on(aloud(d, k)); await on(hold(700)); ask(d); } catch (e) { broke(d, e); } }
Object.assign(window, { letter, soundLink, soundsPage, drillPage });
})();
