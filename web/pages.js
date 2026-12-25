"use strict";
/* Вкладки «Как работает» и «Качество». Числа — из quality.json, его пишут сами проверки (lab/). */
const node = (h, place, model, io, note, q, cls = "") => {   // шаг: название, где считается, модель, вход → выход, пояснение, качество
  const n = el("div", "node " + cls), t = el("h3", "", h); t.append(el("span", "tag", place)); n.append(t); if (model) n.append(el("div", "model", model));
  if (io) n.append(el("p", "io", io)); if (note) n.append(el("p", "", note)); if (q) n.append(el("p", "q", q)); return n; };
const num = x => String(x).replace(".", ",");
function how(C, Q, code, last) {
  const q = Q[code] || {}, ex = q.exam?.total || {}, box = $("#how"), f = el("div", "flow"), A = el("div", "col"), B = el("div", "col"), t = k => last?.[k] ? `, ${num((last[k] / 1000).toFixed(1))} с` : "";
  const m = (Q.tutors?.models || []).find(x => x.model === modelId()) || {}, ear = q.ear?.["носители"], ms = "облако · " + C.route, or = "облако · OpenRouter", pc = "этот ПК";
  box.replaceChildren(el("p", "dim", "Одна запись идёт сразу по двум дорожкам: слева — что ты сказал, справа — как."));
  A.append(el("div", "lane", "Что сказано"), node("Слова", ms, "MAI Transcribe 2.5", "запись → текст", `Пишет дословно: и «${code === "ru" ? "Мишка бежит домой" : "Praga je krásná"}».`, q.stt && `Верно ${num(q.stt.words)}% слов`),
    node("Догадка", or, "DeepSeek V4.1 Flash", "текст → что ты имел в виду", `«${code === "ru" ? "Мишка» → «мышка" : "Praga» → «Praha"}». Замену проверяет словарь.`, q.intent && `Возвращает ${q.intent.back}% искажённых слов`, "side"),
    node("Собеседник", or, C.models[modelId()], "текст → ответ по смыслу", "Звука не получает и о произношении не говорит.", m[code] && `Оценка судей ${num(m[code])} из 10`, "grow"));
  B.append(el("div", "lane", "Как сказано"), node("Звуки", pc, "PhoneticXEUS + своя настройка", "запись → звуки, каждые 20 мс", "", ear && `Верно ${num((100 - ear[0]).toFixed(0))}% звуков у носителей`),
    node("Сравнение", pc, "Правила чтения" + (code === "ru" ? " + silero-stress" : ""), "текст и звуки → пометки", `Какие звуки${code === "ru" ? " и ударения" : " и долготы"} должны быть и какие прозвучали.`, ex.word && `Замечает ${ex.word}% ошибок в известной фразе`),
    node("Правила репетитора", pc, "Без нейросети", "пометки → одна поправка", "Выбирают самую важную ошибку и готовые слова к ней.", "", "grow"));
  f.append(node("Твой голос", "браузер", "Silero VAD", "микрофон → запись реплики", "Ловит начало и конец речи, поэтому можно перебивать.", "", "wide"), A, B,
    node("Голос репетитора", ms, "MAI Voice 2.1 Flash", "поправка и ответ → речь", "", last?.["первый звук"] ? `Первый звук в прошлой реплике — через ${num((last["первый звук"] / 1000).toFixed(1))} с` : "", "wide last"));
  box.append(f);
}
function table(head, rows) { const t = el("table"), r = el("tr"), w = el("div", "t"); head.forEach(x => r.append(el("th", "", x))); t.append(r); rows.forEach(z => { const r = el("tr"); z.forEach(x => r.append(el("td", "", x))); t.append(r); }); w.append(t); return w; }
const WEAK = {
  ru: ["Живых ошибок ещё не было: экзамен сделан синтезированными голосами. Отмечай пометки «верно» и «зря» — это и будет настоящая проверка.", "В разговоре фраза неизвестна заранее. «Дом» → «том» остаётся осмысленным, и ошибку не отличить от другого слова. Для точной проверки — вкладка «Фраза».", "Ударение в служебных словах (уже, меня, если) не судим: в живой речи они почти безударны.", "Картавое «р» отдельно не проверено."],
  cs: ["Живых ошибок ещё не было: экзамен сделан синтезированными голосами.", "Краткий гласный вместо долгого и ř — самые слабые места.", "Ударение не оцениваем: у самих чехов первый слог звучит сильнейшим лишь в 31% слов.", "На двух голосах Google много лишних пометок — возможно, у них самих акцент."] };
async function quality(C, Q, code) {
  const q = Q[code] || {}, ex = q.exam, tk = q.talk, box = $("#quality"), ear = q.ear?.["носители"], my = await fetch("/api/marks?lang=" + code).then(r => r.json()); if (code !== lang) return;   // пока ждали, язык переключили
  box.replaceChildren(); if (!ex) return box.append(el("p", "dim", "Проверок для этого языка ещё нет."));
  const T = el("div", "tiles"), tile = (b, s) => { const d = el("div", "tile"); d.append(el("b", "", b), el("span", "", s)); T.append(d); };
  tile(ex.total.word + "%", `ошибок замечено во «Фразе», из ${ex.total.n}`); if (tk) tile(tk.caught + "%", `ошибок замечено в разговоре, из ${tk.n}`); tile(ex.total.falsered + "%", "верных фраз получили лишнюю красную пометку"); if (ear) tile(num((100 - ear[0]).toFixed(1)) + "%", "звуков у носителей расслышано верно");
  tile(my.n ? `${my.ok} из ${my.n}` : "—", my.n ? "пометок ты подтвердил на своём голосе" : "твоих отметок «верно / зря» пока нет");
  const K = Object.entries(ex.kinds).sort((x, y) => y[1].word - x[1].word || (tk?.kinds[y[0]] ?? 0) - (tk?.kinds[x[0]] ?? 0)), lg = el("p", "legend");
  for (const [c, x] of [["", "во «Фразе»: текст известен"], ["b2", "в разговоре: текст угадывается"]].slice(0, tk ? 2 : 1)) { const z = el("span"); z.append(el("i", c), x); lg.append(z); }
  box.append(T, el("h2", "", "Сильные и слабые места"), el("p", "dim", "Доля замеченных ошибок по видам."), lg);
  const b = el("div", "bars"), bar = (v, c, tip) => { const r = el("div", "bar"), i = el("i", c), s = el("span", v < 70 ? "weak" : "", v + "%" + (v < 70 ? " слабо" : "")); i.style.width = v * .8 + "%"; r.title = tip; r.append(i, s); return r; };
  for (const [k, v] of K) { const d = el("div", "pair"), w = tk?.kinds[k]; d.append(bar(v.word, "", `${k}, «Фраза»: слово помечено в ${v.word}% из ${v.n}, причина названа верно в ${v.named}%`)); if (w != null) d.append(bar(w, "b2", `${k}, разговор: замечено ${w}%`)); b.append(el("span", "", k), d); } box.append(b);
  const u = el("ul", "plain"); WEAK[code].forEach(x => u.append(el("li", "", x))); box.append(el("h2", "", "О чём помнить"), u);
  const det = (h, ...x) => { const d = el("details"); d.append(el("summary", "", h), ...x); box.append(d); };
  det("Экзамен по голосам", table(["Голос", "Замечено", "Лишняя красная пометка"], Object.entries(ex.voices).map(([k, v]) => [k, v.word + "%", v.falsered + "% фраз"])));
  if (Q.tutors) det("Собеседники", table(["Модель", "По-русски", "По-чешски", "Первое предложение", "Цена 1000 реплик"], Q.tutors.models.map(m => [C.models[m.model] || m.model, num(m.ru), num(m.cs), num(m.first) + " с", "$" + num(m.usd1000.toFixed(2))])), el("p", "dim", "Оценка из 10: средняя двух судей из разных компаний, чей ответ — они не знали."));
  if (q.voices) det("Голоса репетитора: качество и цена", table(["Голос", "Ударение не там", "Невнятных звуков", "Начинает через", "1 млн знаков"], q.voices.map(v => [v.name, `${v.stress} из ${v.words} слов`, num(v.red) + "%", v.first ? num(v.first) + " с" : "—", v.usd1m ? "$" + num(v.usd1m) : "—"])), el("p", "dim", "Сейчас — MAI Voice 2.1 Flash. Кнопка «Образец» проверяет себя тем же разбором и при ошибке меняет голос."));
  if (q.round) det("Круговой тест: запись → звуки → чужой голос → Microsoft", table(["Что распознаём", "Слов верно", "Букв верно"], q.round));
  if (Q.date) box.append(el("p", "dim", "Проверено " + Q.date.split("-").reverse().join(".")));
}
