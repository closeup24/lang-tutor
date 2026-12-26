"use strict";
/* Разделы «Как работает», «Проверь сам» и «Журнал». Числа — из quality.json: его пишут сами проверки (lab/). */
const PC = "этот компьютер";
// Станции схемы: line — по какой линии идёт (say — что сказано, how — как сказано, both — общая), stage — где можно выбрать модель, test — где проверить самому
const STOPS = [
  { id: "ear", name: "Твой голос", line: "both", local: "Silero VAD, в браузере", io: "микрофон → запись реплики", about: "Маленькая модель прямо на странице ловит, когда ты начал и закончил говорить. Поэтому репетитора можно перебивать." },
  { id: "stt", name: "Слова", line: "say", stage: "stt", test: "stt", io: "запись → текст", about: "Пишет услышанное дословно: и «Мишка бежит домой», и «Praga je krásná». Ударение исправляет молча, поэтому звуки слушает другая модель." },
  { id: "guess", name: "Догадка", line: "say", stage: "guess", test: "guess", io: "текст → что ты имел в виду", about: "Модель предлагает нужное слово, а правила пускают замену, только если слово есть в словаре и отличается на один-два звука. Не успела за 2,2 с — остаётся дословный текст." },
  { id: "sounds", name: "Звуки", line: "how", test: "sounds", local: "PhoneticXEUS + своя настройка на каждый язык", io: "запись → звуки, каждые 20 мс", about: "Слышит звуки, а не слова: не знает, что ты хотел сказать, и поэтому ничего за тебя не исправляет." },
  { id: "rules", name: "Сравнение", line: "how", test: "sounds", local: "правила чтения, для русского ещё silero-stress", io: "догадка и звуки → пометки", about: "По тексту вычисляет, какие звуки, ударения и долготы должны быть, и сравнивает с услышанным. Где законны два чтения (за́мок и замо́к), не придирается." },
  { id: "coach", name: "Правила репетитора", line: "how", local: "код, без нейросети", io: "пометки → одна поправка", about: "Выбирают самую важную ошибку по твоей придирчивости и готовые слова к ней. Нейросеть здесь не участвует: она выдумывала бы ошибки." },
  { id: "talk", name: "Собеседник", line: "say", stage: "talk", test: "talk", io: "догадка и память беседы → ответ", about: "Звука не слышит и о произношении не говорит, только поддерживает беседу. Каким будет ход — вопрос, спор, шутка, история, — решает код, чтобы не было допроса." },
  { id: "voice", name: "Голос репетитора", line: "both", stage: "voice", test: "voice", io: "поправка и ответ → речь", about: "Читает по предложениям, не дожидаясь конца ответа." }];
const S1 = { stt: "верно распознано слов", guess: "возвращает искажённых слов", talk: "оценка двух судей из 10", voice: "слов с верным ударением" }, SETS = { cheap: "Дешевле", middle: "Баланс", best: "Лучшее" };
const voiceModel = () => C.stages.voice.find(m => m.id === C.voices[S.lang][voice()].model), chosen = s => s === "voice" ? voiceModel() : model(s);
const rub = x => x == null ? "не мерили" : "$" + num(x, x < .1 ? 3 : 2), hourly = () => Object.keys(C.stages).reduce((s, k) => s + (chosen(k).hour || 0), 0);
function choose(stage, id) {     // выбрать модель; у голоса — первый голос этой модели в каждом языке
  if (stage !== "voice") return set({ [stage]: id }); const v = { ...S.voice }; for (const c in C.voices) { const k = Object.entries(C.voices[c]).find(([, x]) => x.model === id); if (k && C.voices[c][v[c]]?.model !== id) v[c] = k[0]; } set({ voice: v });
}

/* ---------- как работает ---------- */
const refocus = (box, label) => [...box.querySelectorAll("fieldset")].find(f => f.querySelector("legend").textContent === label)?.querySelector("input:checked")?.focus({ preventScroll: true });     // раздел рисуется заново — клавиатура остаётся на той же полоске
let view = "do";
function how() {
  const box = $("#how"), ex = Q[S.lang]?.example, max = Math.max(...Object.keys(C.stages).map(k => chosen(k).hour || 0));
  const inside = s => {
    const m = s.stage && chosen(s.stage);
    if (view === "do") return [h("p", {}, h("b", {}, s.io)), h("p", {}, m ? `${m.name} · облако, ${m.by}` : `${s.local} · ${s.id === "ear" ? "бесплатно" : PC}`)];
    if (view === "cost") return m ? [h("p", {}, h("b", {}, rub(m.hour)), ` за час · ${m.name}`), h("span", "share", h("i", { style: `width:${100 * (m.hour || 0) / max}%` }))] : [h("p", {}, h("b", {}, "$0"), " · " + (s.id === "ear" ? "браузер" : PC))];
    return !ex ? [h("p", {}, "Примера для этого языка ещё нет.")] : sample(s.id, ex);
  };
  const same = k => Object.entries(C.sets[k]).every(([s, id]) => chosen(s).id === id), cur = Object.keys(SETS).find(same);
  box.replaceChildren(h("h1", {}, "Как работает"), seg("Что показать", [["do", "Что происходит"], ["cost", "Цена"], ["case", "На примере"]], view, v => { view = v; how(); refocus(box, "Что показать"); }, "wide"),
    view === "cost" ? h("div", {}, h("p", "sum", "≈ " + usd(hourly())), h("p", "dim", `за час разговора: примерно ${C.hour.turns} твоих реплик и столько же ответов.`), seg("Готовый набор", Object.entries(SETS).map(([k, t]) => [k, t]), cur, k => { for (const [s, id] of Object.entries(C.sets[k])) choose(s, id); how(); refocus(box, "Готовый набор"); }, "wide"), h("p", "dim", cur ? C.why[cur] : "Свой набор: ты выбрал модели сам.")) :
      h("p", { style: "margin-top:12px" }, view === "do" ? "Одна запись едет сразу по двум линиям. Нажми на станцию, чтобы узнать подробности и выбрать модель." : ex ? `Ученик сказал «${ex.say.replace(".", "")}» вместо «${ex.text.replace(".", "")}». Вот что получилось на каждой станции.` : ""),
    h("p", "lines", h("span", {}, "что сказано"), h("span", {}, "как сказано")),
    h("ol", "line", STOPS.map((s, i) => h("li", `stop ${s.line}${i ? "" : " first"}${i === STOPS.length - 1 ? " end" : ""}`, h("i"), h("button", { onclick: () => stopSheet(s) }, h("h3", {}, s.name), ...inside(s))))),
    h("h2", {}, "Чему здесь не верить"), h("ul", {}, WEAK[S.lang].map(x => h("li", {}, x))));
}
function sample(id, x) {
  const got = (...k) => h("p", "got", ...k);
  if (id === "ear") return [got("запись ", num(x.sec, 1), " с")];
  if (id === "stt") return [got(x.heard)];
  if (id === "guess") return [got(x.text), h("p", {}, x.why)];
  if (id === "sounds") return [got("[ " + x.sounds + " ]")];
  if (id === "rules") return [h("p", {}, h("b", {}, x.issue.word), " — " + x.issue.text)];
  if (id === "coach") return [got(x.fix)];
  if (id === "talk") return [got(x.answer), x.notes && h("p", {}, x.notes)];
  return [got(x.fix, " ", x.answer), h("p", {}, `первый звук через ${num(x.first, 1)} с после конца фразы`)];
}
function stopSheet(s) {
  const q = Q[S.lang] || {}, b = sheet(s.name, h("p", {}, h("b", {}, s.io)), h("p", {}, s.about));
  if (s.id === "sounds" && q.ear) b.append(h("p", {}, `У носителей верно расслышано ${num(100 - q.ear["носители"][0], 1)}% звуков.`));
  if (s.id === "rules" && q.exam) b.append(h("p", {}, `На экзамене замечает ${q.exam.total.word}% ошибок, когда фраза известна заранее, и ${q.talk?.caught ?? "—"}% в разговоре.`));
  if (s.id === "coach" && q.exam?.picks) b.append(h("h2", {}, "Что даёт придирчивость"), picksTable(q.exam.picks));
  if (s.test) b.append(h("p", {}, h("a", { href: "#try/" + s.test, onclick: e => { e.preventDefault(); history.back(); setTimeout(() => location.hash = "try/" + s.test, 60); } }, "Проверить этот шаг самому")));
  if (s.stage) b.append(h("h2", {}, "Кто это делает"), models(s.stage)); else b.append(h("p", "dim", `${s.local}. Работает бесплатно: ${s.id === "ear" ? "в браузере" : "на компьютере с репетитором"}.`));
}
const picksTable = p => table(["Придирчивость", "Ловит ошибок", "Зря, фраз"], C.picks.map((t, i) => [t, p[i][0] + "%", p[i][1] + "%"]));
function models(stage) {
  const ms = C.stages[stage], top = Math.max(...ms.map(m => m.hour || 0)), slow = Math.max(...ms.map(m => m.sec || 0)), k10 = stage === "talk" ? 10 : 1, name = "m" + stage, my = R[stage] || {};
  const bar = (v, c) => h("span", "share", h("i", { style: `width:${Math.max(2, 100 * v)}%` }));
  return h("div", {}, h("p", "dim", `Сила — ${S1[stage]}, язык: ${C.langs[S.lang].name}. Скорость — сколько ждать ${stage === "voice" ? "первого звука" : stage === "talk" ? "первого предложения" : "ответа"}.`), h("fieldset", "models", h("legend", "sr", "Модель"), ms.map(m => {
    const p = m.score[S.lang];
    return h("label", "model" + (m.need ? " off" : ""), h("input", { type: "radio", name, checked: chosen(stage).id === m.id, disabled: !!m.need, onchange: () => { choose(stage, m.id); if (location.hash === "#how") how(); } }), h("b", {}, m.name), m.best && h("em", {}, "советуем"), h("p", {}, m.note + (my[m.id] ? `. Ты вслепую выбрал её ${my[m.id][0]} из ${my[m.id][1]}` : "") + "."), m.need && h("p", "need", "Выключена: " + m.need + "."),
      h("div", "power", h("div", {}, h("small", {}, "сила"), p == null ? "не мерили" : [num(p) + (k10 === 1 ? "%" : ""), bar(k10 === 10 ? p / 10 : p / 100)]), h("div", {}, h("small", {}, "цена часа"), m.hour == null ? "не мерили" : [rub(m.hour), bar(m.hour / top)]), h("div", {}, h("small", {}, "ждать"), m.sec == null ? "не мерили" : [num(m.sec, 1) + " с", bar(m.sec / slow)])));
  })));
}
function table(head, rows) { return h("div", "t", h("table", {}, h("tr", {}, head.map(x => h("th", {}, x))), rows.map(r => h("tr", {}, r.map(x => h("td", {}, x)))))); }
const WEAK = {
  ru: ["Живых ошибок в больших проверках ещё не было: экзамен сделан синтезированными голосами. Отмечай пометки «верно» и «зря» — это и будет настоящая проверка.", "В разговоре фраза неизвестна заранее. «Дом» → «том» остаётся осмысленным, и ошибку не отличить от другого слова. Для точной проверки есть «Проверь сам» → «Звуки».", "Ударение в служебных словах (уже, меня, если) не судим: в живой речи они почти безударны.", "Картавое «р» отдельно не проверено."],
  cs: ["Живых ошибок в больших проверках ещё не было: экзамен сделан синтезированными голосами.", "Долгота гласных — самое слабое место: на строгой ступени почти в каждой третьей верной фразе появляется лишняя пометка. Поэтому обычная ступень часть ошибок пропускает нарочно.", "Ударение не оцениваем: у самих чехов первый слог звучит сильнейшим лишь в 31% слов.", "Грамматику репетитор не разбирает: может лишь повторить твою мысль уже верно. И сам изредка ошибается в падежах: при чтении 96 его ответов нашлось около пяти ошибок."] };

/* ---------- проверь сам ---------- */
let R = {}, at = "stt"; const TESTS = { stt: "Слова", guess: "Догадка", sounds: "Звуки", talk: "Ответ", voice: "Голос" };
const than = (ms, sec) => !sec ? "" : ms / 1000 < sec * .75 ? " — быстрее обычного" : ms / 1000 > sec * 1.4 ? " — медленнее обычного" : " — как обычно";
const verdict = (ms, cost, sec) => h("p", "verdict", h("b", {}, num(ms / 1000, 1) + " с"), than(ms, sec), " · ", h("b", {}, cost < .00005 ? "меньше $0,0001" : "$" + num(cost, 4)));
async function tryIt(to) {
  if (TESTS[to]) at = to; const box = $("#try"), page = h("div"); try { R = await api("api/rating"); } catch {}
  box.replaceChildren(h("h1", {}, "Проверь сам"), seg("Этап", Object.entries(TESTS), at, v => { at = v; history.replaceState(null, "", "#try/" + v); tryIt(v).then(() => refocus(box, "Этап")); }, "wide"), page); page.style.marginTop = "18px"; TRY[at](page);
}
const post = (stage, q, body) => api(`api/try/${stage}?` + new URLSearchParams({ lang: S.lang, level: S.level, ...q }), { method: "POST", body });
const field = (label, v) => h("textarea", { class: "big", "aria-label": label, rows: Math.ceil(v.length / 34), lang: S.lang, spellcheck: "false" }, v);
const wait = (box, t = "Жду ответа…") => box.replaceChildren(h("p", "status wait", t)), fail = (box, e) => box.replaceChildren(h("p", "status", "Не получилось: " + e.message));
const big = (...x) => h("section", {}, h("h2", {}, "Что показали большие проверки"), ...x);
function pair(stage, all) {     // две разные модели наугад; порядок тоже случайный
  const a = all.sort(() => Math.random() - .5); return [a[0], a.find(x => (x.model || x.id) !== (a[0].model || a[0].id)) || a[1]];
}
function vote(stage, box, a, b, show) {     // «этот лучше» → личный рейтинг, имена открываются только после выбора
  const id = x => x.model || x.id, end = async w => { if (w) try { R = await api("api/rating", { method: "POST", body: JSON.stringify({ stage, win: id(w), lose: id(w === a ? b : a) }) }); } catch (e) { oops(e); } show(); box.replaceChildren(rating(stage)); };
  box.replaceChildren(h("div", "row", h("button", { onclick: () => end(a) }, "Первый лучше"), h("button", { onclick: () => end(b) }, "Второй лучше"), h("button", { onclick: () => end() }, "Одинаково")));
}
const rating = stage => { const z = Object.entries(R[stage] || {}).sort((x, y) => y[1][0] / y[1][1] - x[1][0] / x[1][1]); return h("div", {}, h("h2", {}, "Твой рейтинг"), z.length ? table(["Модель", "Выбрал", "Сравнений"], z.map(([k, [w, n]]) => [C.stages[stage].find(m => m.id === k)?.name || k, w, n])) : h("p", "dim", "Пока пусто: выбирай, какой ответ лучше, и он сложится сам.")); };
const TRY = {
  stt(p) {
    const ms = C.stages.stt.filter(m => !m.need), on = new Set([model("stt").id, ...ms.map(m => m.id)].slice(0, 4)), st = h("p", { class: "status", role: "status" }), out = h("div"), b = h("button", "main", "Сказать фразу");
    b.onclick = async () => {
      try {
        const a = await listen(t => { st.textContent = t; b.textContent = "Стоп"; b.classList.add("live"); }); b.textContent = "Сказать фразу"; b.classList.remove("live"); if (!a) { st.textContent = ""; return; } st.textContent = "Одну и ту же запись слушают несколько моделей."; const { id } = await api("api/keep", { method: "POST", body: a });
        const rows = await Promise.all(ms.filter(m => on.has(m.id)).map(async m => { const box = h("div", "res", h("h3", {}, m.name)); out.append(box); try { const r = await post("stt", { id, model: m.id }); box.append(h("p", "said", r.text || "ничего не расслышала"), verdict(r.ms, r.usd, m.sec)); return [box, r.text]; } catch (e) { box.append(h("p", "status", "Не получилось: " + e.message)); } }));
        const ok = rows.filter(Boolean), W = t => t.toLowerCase().match(/[\p{L}\d-]+/gu) || [], common = ok.map(([, t]) => W(t));     // подчёркиваем слова, в которых модели разошлись
        for (const [box, t] of ok) { const s = box.querySelector(".said"); s.replaceChildren(...t.split(/([\p{L}\d-]+)/gu).map(x => /[\p{L}\d]/u.test(x) && !common.every(c => c.includes(x.toLowerCase())) ? h("mark", {}, x) : x)); }
        out.prepend(h("p", {}, ok.length < 2 ? "" : new Set(common.map(c => c.join(" "))).size === 1 ? "Все услышали одно и то же." : "Точками подчёркнуто то, что расслышали по-разному.")); out.prepend(h("button", { onclick: () => play("api/wav/" + id).catch(oops) }, "▶ Моя запись"));
      } catch (e) { b.textContent = "Сказать фразу"; b.classList.remove("live"); st.textContent = e.message; }
    }; b.addEventListener("click", () => out.replaceChildren(), true);
    p.append(h("p", {}, "Скажи фразу, можно с нарочной ошибкой («Мишка бежит домой»). Хорошая модель запишет то, что ты сказал, а не то, что хотел."), h("div", "row", b), st, out, big(models("stt")));
  },
  guess(p) {
    const F = { ru: ["Сопака громко лает", "Мишка бежит в норку от кота", "Он бил по мячу", "Дай мне сапку, на улице холодно"], cs: ["Praga je krásná", "Mám rád cerveny jablko", "Piju kávu s mléko", "Jdu do skoly"] }[S.lang], i = field("Фраза с ошибкой", F[0]), out = h("div"), b = h("button", "main", "Проверить");
    b.onclick = async () => { wait(out); try { const r = await post("guess", { text: i.value, model: model("guess").id }); out.replaceChildren(h("div", "res", h("p", "said", r.got), h("p", {}, r.got === i.value ? "Осталось как было." : "Так поймёт репетитор."), ...r.why.map(([x, y, ok, w]) => h("p", ok ? "yes" : "no", `«${x}» → «${y}»: ${w}`)), r.why.length ? "" : h("p", "dim", "Модель ничего менять не предложила."), verdict(r.ms, r.usd, model("guess").sec), r.late && h("p", "dim", "В разговоре мы ждём не дольше 2,2 с, поэтому этот ответ опоздал бы."))); } catch (e) { fail(out, e); } };
    p.append(h("p", {}, "Напиши фразу с перепутанным звуком. Модель предложит нужное слово, а правила решат, верить ли ей."), i, h("div", "row small", F.map(t => h("button", { onclick: () => { i.value = t; b.click(); } }, t))), h("div", "row", b), out, big(guessFacts(), models("guess")));
  },
  sounds(p) {
    const l = C.langs[S.lang]; let k = 0; const i = field("Фраза для чтения", l.phrases[0]), st = h("p", { class: "status", role: "status" }), out = h("div"), b = h("button", "main", "Прочитать вслух");
    const check = async blob => { st.textContent = "Разбираю…"; try { const r = await api(`api/assess?${new URLSearchParams({ lang: S.lang, text: i.value })}`, { method: "POST", body: blob }); if (!r.words.length) throw new Error("В записи не слышно речи"); st.textContent = `Готово за ${num(r.ms / 1000, 1)} с. Нажми на слово, чтобы услышать себя.`; out.replaceChildren(result(r)); } catch (e) { st.textContent = e.message; } };
    b.onclick = async () => { try { const a = await listen(t => { st.textContent = t; b.textContent = "Стоп"; b.classList.add("live"); }); if (a) await check(a); else if (a === null) st.textContent = ""; } catch (e) { st.textContent = e.message; } b.textContent = "Прочитать вслух"; b.classList.remove("live"); };
    const demo = h("select", { "aria-label": "Готовый пример с ошибкой", id: "demo", onchange: async e => { const d = l.demo[e.target.value]; e.target.value = ""; if (!d) return; i.value = d.text; check(await (await fetch(`api/demo/${d.i}?lang=${S.lang}`)).blob()); } }, h("option", { value: "" }, "Пример…"), l.demo.map(d => h("option", { value: d.i }, d.note)));
    p.append(h("p", {}, "Фраза известна заранее, поэтому проверка здесь самая точная. Прочитай её или впиши свою."), i, h("div", "row", b, h("button", { onclick: () => play(sayUrl(i.value)).catch(oops) }, "▶ Как надо"), h("button", { onclick: () => { i.value = l.phrases[k = (k + 1) % l.phrases.length]; out.replaceChildren(); st.textContent = ""; } }, "Другая фраза"), demo, h("label", { class: "file" }, h("input", { type: "file", accept: "audio/*", class: "sr", onchange: e => e.target.files[0] && check(e.target.files[0]) }), h("span", {}, "Файл"))), st, out); quality(p);
  },
  talk(p) {
    const F = { ru: "Вчера весь день чинил старый велосипед, и он всё равно скрипит.", cs: "Včera jsem celý den opravoval staré kolo a pořád vrže." }[S.lang], i = field("Твоя реплика", F), out = h("div"), ask = h("div", {}, rating("talk")), b = h("button", "main", "Спросить двоих");
    b.onclick = async () => { const two = pair("talk", C.stages.talk.filter(m => !m.need)), cols = two.map((m, n) => h("div", {}, h("h3", {}, n ? "Второй" : "Первый"), h("p", "status wait", "думает…"))); out.replaceChildren(h("div", "duel", cols)); ask.replaceChildren();
      const r = await Promise.all(two.map(async (m, n) => { try { const x = await post("talk", { text: i.value, model: m.id }); cols[n].replaceChildren(cols[n].firstChild, h("p", {}, x.text), x.notes && h("p", "dim", x.notes)); return x; } catch (e) { cols[n].append(h("p", "status", e.message)); } }));
      if (r[0] && r[1]) vote("talk", ask, ...two, () => two.forEach((m, n) => { cols[n].firstChild.textContent = m.name; cols[n].append(verdict(r[n].first, r[n].usd, m.sec)); })); };
    p.append(h("p", {}, "Одна реплика — два ответа. Чьи они, узнаешь после выбора."), i, h("div", "row", b), out, ask, big(dialogFacts(), models("talk")));
  },
  voice(p) {
    const i = field("Фраза", C.langs[S.lang].phrases[1]), out = h("div"), ask = h("div", {}, rating("voice")), b = h("button", "main", "Озвучить двумя голосами");
    b.onclick = async () => { const all = voices(S.lang).map(([k, v]) => ({ k, ...v })), a = all[Math.random() * all.length | 0], z = all.filter(v => v.sex === a.sex && v.model !== a.model), two = [a, z[Math.random() * z.length | 0] || all.find(v => v.k !== a.k)], cols = two.map((m, n) => h("div", {}, h("h3", {}, n ? "Второй" : "Первый"), h("p", "status wait", "читает…"))); out.replaceChildren(h("div", "duel", cols)); ask.replaceChildren();
      const r = await Promise.all(two.map(async (v, n) => { try { const x = await post("voice", { text: i.value, voice: v.k }); cols[n].replaceChildren(cols[n].firstChild, h("button", { onclick: () => play(bytes(x.wav)).catch(oops) }, "▶ Слушать")); return x; } catch (e) { cols[n].append(h("p", "status", e.message)); } }));
      if (r[0] && r[1]) vote("voice", ask, ...two, () => two.forEach((v, n) => { const m = C.stages.voice.find(m => m.id === v.model); cols[n].firstChild.textContent = `${v.name}, ${m.name}`; cols[n].append(verdict(r[n].first, r[n].usd, m.sec)); })); };
    p.append(h("p", {}, "Одна фраза, два голоса. Послушай оба и выбери, с кем приятнее говорить."), i, h("div", "row", b), out, ask, big(models("voice")));
  }
};
const guessFacts = () => { const g = Q[S.lang]?.intent; return g ? h("p", {}, `Возвращает ${g.back}% искажённых слов. Верных фраз испортила ${g.spoiled} из ${g.clean}.`) : h("p", "dim", "Для этого языка ещё не мерили."); };
const dialogFacts = () => { const d = Q.dialog; return d ? h("p", {}, `Восемь разных учеников, которых играет чужая модель, поговорили с репетитором. Двое судей вслепую поставили ${num(d.after[S.lang])} из 10, прежнему репетитору — ${num(d.before[S.lang])}. Вопросом теперь кончаются ${d.after.asks}% ответов, раньше — ${d.before.asks}%.`) : ""; };
function result(r) {
  const s = h("section"), w = h("div", "words", r.words.map((w, n) => h("button", { class: "word " + w.verdict, title: "Послушать это слово", onclick: () => hear(r, w) }, h("b", { lang: r.lang }, w.text), phones(w, r.lang))));
  const row = h("div", "row", h("button", { onclick: () => play("api/wav/" + r.id).catch(oops) }, "▶ Вся запись"), r.lang === "cs" && h("button", { title: "Синтезатор повторяет услышанные звуки с твоими длительностями", onclick: () => play("api/resynth/" + r.id).catch(oops) }, "▶ Мои звуки чужим голосом"), C.azure.includes(r.lang) && h("button", { onclick: async e => { const b = e.target; b.disabled = true; try { const d = await api("api/azure/" + r.id); s.append(h("p", "dim", `Azure ставит ${num(d.score)} из 100: ` + d.words.map(w => `${w.text} ${num(w.score)}`).join(", ") + ". Ударений он не слышит.")); } catch (x) { oops(x); } } }, "Что скажет Azure"));
  s.append(h("div", "tiles", h("div", {}, h("b", {}, r.score), h("span", {}, "из 100")), h("div", {}, h("b", {}, num(r.rate ?? 0)), h("span", {}, `слога в секунду, у носителей ${num(C.langs[r.lang].rate)}`))), w, h("p", "dim", "Полоска над звуком: ровная — верно, двойная — ошибка, точки — возможно. Под звуком — что прозвучало."), ...r.issues.map(q => fact(r, q)), ...(r.pauses || []).map(p => h("p", "dim", `Пауза ${num(p.sec)} с после «${p.after}»`)), row, r.transcript && r.transcript !== r.text ? h("p", "dim", "Распознавание слов услышало: " + r.transcript) : ""); return s;
}
async function quality(p) {     // большие проверки звуков: экзамен, слабые места, голоса
  const c = S.lang, q = Q[c] || {}, ex = q.exam, tk = q.talk; if (!ex) return p.append(big(h("p", "dim", "Для этого языка ещё не мерили.")));
  const my = await api("api/marks?lang=" + c).catch(() => ({ n: 0 })), tile = (b, s) => h("div", {}, h("b", {}, b), h("span", {}, s)); if (c !== S.lang || !p.isConnected) return;
  const bar = (v, cls) => h("div", "bar " + cls, h("i", { style: `width:${v * .72}%` }), h("span", v < 70 ? "weak" : "", v + "%" + (v < 70 ? " слабо" : ""))), K = Object.entries(ex.kinds).sort((x, y) => y[1].word - x[1].word || (tk?.kinds[y[0]] ?? 0) - (tk?.kinds[x[0]] ?? 0));
  p.append(big(h("div", "tiles", tile(ex.total.word + "%", `ошибок замечено, когда фраза известна (из ${ex.total.n})`), tk && tile(tk.caught + "%", `ошибок замечено в разговоре (из ${tk.n})`), tile(ex.total.falsered + "%", "верных фраз получили лишнюю красную пометку"), tile(my.n ? `${my.ok} из ${my.n}` : "—", my.n ? "пометок ты подтвердил на своём голосе" : "твоих отметок «верно» и «зря» пока нет")),
    h("p", "dim", "Замечено по видам ошибок. Сплошная полоса — фраза известна, прерывистая — в разговоре."), h("div", "bars2", K.flatMap(([k, v]) => [h("span", {}, k), h("div", {}, bar(v.word, ""), tk?.kinds[k] != null && bar(tk.kinds[k], "b2"))])),
    ex.picks && h("details", {}, h("summary", {}, "Что меняет придирчивость"), picksTable(ex.picks)), h("details", {}, h("summary", {}, "Экзамен по голосам"), table(["Голос", "Замечено", "Лишняя красная"], Object.entries(ex.voices).map(([k, v]) => [k, v.word + "%", v.falsered + "% фраз"]))),
    q.round && h("details", {}, h("summary", {}, "Круговой тест: звуки → чужой голос → распознавание"), table(["Что распознаём", "Слов верно", "Букв верно"], q.round)), Q.date && h("p", "dim", "Проверено " + Q.date.split("-").reverse().join(".") + ".")));
}

/* ---------- журнал ---------- */
const day = t => { const [d, m] = t.split(" "); return d.split("-").reverse().slice(0, 2).join(".") + " в " + m; };
async function journal() {
  const box = $("#journal"); let z; try { z = await api("api/journal"); } catch (e) { box.replaceChildren(h("h1", {}, "Журнал"), h("p", {}, e.message)); return; }
  box.replaceChildren(h("h1", {}, "Журнал"), h("p", {}, "Прошлые беседы: запись, текст, пометки и ответы. Лежат только на компьютере с репетитором."), h("div", "opt", h("div", {}, "Записывать новые разговоры"), seg("Записывать", [[1, "да"], [0, "нет"]], +S.log, v => set({ log: !!v }))),
    z.length ? h("ol", "talks", z.map(t => h("li", {}, h("button", { onclick: () => diary(t) }, h("b", {}, t.first ? `«${t.first}»` : "Только приветствие"), h("small", {}, `${day(t.at)} · ${plural(t.n, "реплика", "реплики", "реплик")} · ${t.modes.map(m => C.modes[m]?.[0] || m).join(", ")} · ${t.langs.map(c => C.langs[c].name).join(", ")} · ${usd(t.usd)}${t.marks ? ` · отметок: ${t.marks}` : ""}`))))) : h("p", "dim", S.log ? "Пока пусто. Поговори — и беседа появится здесь." : "Запись выключена."),
    z.length ? h("div", {}, h("p", "dim", "Отдать все беседы агенту на разбор: ", h("code", {}, "uv run python -m tutor.journal export"), " — соберёт их в один файл out/journal.md."), h("button", { onclick: () => sure("Удалить весь журнал?", `Бесед: ${z.length}. Вернуть их будет нельзя.`, () => api("api/journal", { method: "DELETE" })) }, "Удалить весь журнал")) : "");
}
function sure(title, text, act) { sheet(title, h("p", {}, text), h("div", "row", h("button", { class: "main live", onclick: async () => { try { await act(); } catch (e) { return oops(e); } const n = sheets.length; history.go(-n); setTimeout(journal, 80 * n); } }, "Удалить"), h("button", { onclick: () => history.back() }, "Оставить"))); }
async function diary(t) {
  let z; try { z = await api("api/journal/" + t.id); } catch (e) { return oops(e); } const flag = (n, mark, b, word) => { const on = b.getAttribute("aria-pressed") !== "true"; api("api/journal/" + t.id, { method: "POST", body: JSON.stringify({ n, mark, on, word }) }).then(() => b.setAttribute("aria-pressed", on), oops); };
  const rows = z.filter(x => x.result?.words).map(x => ({ r: x.result, src: `api/journal/${t.id}/${x.wav}` })), wrong = mistakes(rows, 1);
  const b = sheet(day(t.at), wrong.length ? h("details", {}, h("summary", {}, `Что поправить: ${wrong.length}`), mistakeList(wrong)) : h("p", "dim", "Уверенных ошибок не было."), h("div", "diary", z.flatMap(x => {
    const src = `api/journal/${t.id}/${x.wav}`, m = k => x.marks.find(q => q.mark === k), btn = (k, w) => h("button", { class: "link", "aria-pressed": String(!!m(k)), onclick: e => flag(x.n, k, e.target) }, k + (m(k)?.word ? `: ${m(k).word}` : ""));
    return [x.heard && h("article", "me", x.result?.words ? marked(x.result, x.text, 1, src) : h("p", {}, x.text), x.text !== x.heard && h("p", "raw", `Дословно: «${x.heard}»`), h("div", "end", h("button", { class: "link", onclick: () => play(src).catch(oops) }, "▶ запись"), btn("пропустил ошибку"))),
      h("article", "bot", h("p", { lang: x.lang }, x.fix ? h("strong", {}, x.said.slice(0, x.fix)) : "", x.said.slice(x.fix || 0)), x.notes && h("p", "tr", x.notes), h("div", "end", h("button", { class: "link", onclick: () => turnSheet(x) }, `${num((x.ms["первый звук"] || 0) / 1000, 1)} с · ${usd(x.usd)}`), btn("не то")))];
  })), h("div", "row", h("button", { onclick: () => sure("Удалить беседу?", "Записи и текст исчезнут с диска.", () => api("api/journal/" + t.id, { method: "DELETE" })) }, "Удалить эту беседу")));
}
const nameOf = (s, id) => C.stages[s].find(m => m.id === id)?.name || id;
function turnSheet(x) { sheet("Об этой реплике", h("dl", "facts", h("dt", {}, "режим"), h("dd", {}, `${C.modes[x.mode][0]}, ${C.picks[x.pick]}`), ...Object.entries(x.models).flatMap(([s, id]) => [h("dt", {}, { stt: "слова", guess: "догадка", talk: "собеседник", voice: "голос" }[s]), h("dd", {}, nameOf(s, id))]), ...Object.entries(x.ms).filter(([k]) => STEP[k]).flatMap(([k, v]) => [h("dt", {}, STEP[k]), h("dd", {}, num(v / 1000, 1) + " с")]), h("dt", {}, "цена"), h("dd", {}, usd(x.usd)))); }
