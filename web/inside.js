"use strict";
/* Устройство: путь одной фразы, модели и цены, указания моделям и «Проверь сам». Числа из quality.json. */
const HERE = () => ME.site ? "сервер сайта" : "этот компьютер";
const TRACKS = [
  { id: "ear", name: "Твой голос", local: "Silero VAD, в браузере", io: "микрофон → запись реплики", about: "Маленькая модель прямо на странице ловит, когда ты начал и закончил говорить. Поэтому репетитора можно перебивать." },
  { id: "stt", name: "Слова", from: 0, to: "распознавание", stage: "stt", test: "stt", io: "запись → текст", about: "Пишет услышанное дословно: и «Мишка бежит домой», и «Praga je krásná». Ударение исправляет молча, поэтому звуки слушает другая модель." },
  { id: "guess", name: "Догадка", from: "распознавание", to: "догадка", stage: "guess", test: "guess", io: "текст → что ты имел в виду", about: "Модель предлагает нужное слово, а правила пускают замену, только если слово есть в словаре и отличается на один-два звука. Не успела за 2,2 с — остаётся дословный текст." },
  { id: "sounds", name: "Звуки", from: 0, to: "слух", test: "sounds", local: "PhoneticXEUS + своя настройка на каждый язык", io: "запись → звуки, каждые 20 мс", about: "Слышит звуки, а не слова: не знает, что ты хотел сказать, и поэтому ничего за тебя не исправляет." },
  { id: "rules", name: "Сравнение и поправка", from: ["слух", "догадка"], to: "разбор", test: "sounds", local: "правила чтения, словарь ударений, код", io: "догадка и звуки → одна поправка", about: "По тексту вычисляет ожидаемые звуки, ударения и долготы, сравнивает с услышанным и ставит каждой ошибке серьёзность 0–100. Выбирает одну самую важную." },
  { id: "talk", name: "Собеседник", from: "распознавание", to: "собеседник", stage: "talk", test: "talk", io: "реплика и беседа → ответ", about: "Начинает думать сразу, не дожидаясь разбора. О произношении не знает ничего и говорит только по делу." },
  { id: "voice", name: "Голос", from: ["разбор", "собеседник"], to: "первый звук", stage: "voice", test: "voice", io: "поправка и ответ → звук", about: "Озвучивает по предложению: первое звучит, пока второе ещё придумывается." }
];

function timeline(row, open = trackSheet) {
  const ms = row.ms || {}, sec = Math.min(4, row.sec || 2), val = k => k === 0 ? 0 : ms[k];
  const end = Math.max(1, ...TRACKS.map(t => val(t.to) || 0)) / 1000, from = -sec, span = end * 1.04 - from;
  const pct = s => 100 * (s - from) / span, tick = [1, 2, 3, 4, 5, 6, 8, 10].filter(x => x < end && (end < 6 || x % 2 === 0));
  return h("div", { class: "tl", style: `--zero:${pct(0)}%` },
    h("div", "tl-axis", h("span", { style: `left:${pct(0)}%` }, "0"), tick.map(t => h("span", { style: `left:${pct(t)}%` }, t + (t === tick.at(-1) ? " с" : "")))),
    TRACKS.map(t => {
      const a = t.id === "ear" ? from : Math.max(0, ...[t.from].flat().map(val).filter(x => x <= val(t.to))) / 1000;
      const b = t.id === "ear" ? 0 : (val(t.to) ?? NaN) / 1000;
      const kind = t.id === "ear" ? "mine" : t.stage ? "cloud" : "here";
      return h(open ? "button" : "div", { class: "track " + kind, onclick: open && (() => open(t)) },
        h("span", "tn", t.name, h("small", {}, t.stage ? chosen(t.stage).name : t.id === "ear" ? "браузер" : HERE())),
        h("span", "lane",
          b >= a ? h("i", { style: `left:${pct(a)}%;width:${Math.max(1.5, pct(b) - pct(a))}%` }) : h("small", {}, "не понадобилось"),
          b >= a && t.id !== "ear" && h("em", { style: pct(b) > 88 ? `right:${100 - pct(a) + 1}%` : `left:${pct(b) + 1}%` }, num(b, 1))));
    }),
    h("p", "keys-legend", h("span", "k mine", "ты говоришь"), h("span", "k cloud", "облако, за деньги"), h("span", "k here", "здесь, бесплатно")));
}

let view = "time";
async function insidePage(sub) {
  const box = $("#inside"); box.className = "other";
  if (sub === "models") return modelsPage(box);
  if (sub === "agents") return agentsPage(box);
  if (sub === "try" || TESTS[sub]) return tryPage(box, sub);

  const ex = Q[target()]?.example, mine = T.last, max = Math.max(...Object.keys(C.stages).map(k => chosen(k).hour || 0), .001);
  const cost = () => {
    const cur = currentSet();
    return h("div", {},
      h("p", "sum", "≈ " + usd(hourly())),
      h("p", "dim", `за час разговора: примерно ${C.hour.turns} твоих реплик и столько же ответов.`),
      presetsBlock(() => insidePage()),
      h("p", "dim", cur ? C.why[cur] : "Свой набор: ты выбрал модели сам."),
      h("div", "tl", TRACKS.filter(t => t.stage).map(t => {
        const m = chosen(t.stage);
        return h("button", { class: "track cloud", onclick: () => trackSheet(t) },
          h("span", "tn", t.name, h("small", {}, m.name + (m.seller ? " · " + m.seller : ""))),
          h("span", "lane", h("i", { style: `left:0;width:${Math.max(2, 78 * (m.hour || 0) / max)}%` }), h("em", { style: `left:${78 * (m.hour || 0) / max + 2}%` }, money(m.hour))));
      })),
      h("p", "dim", `Звуки, сравнение и поправка считаются бесплатно: ${HERE()}.`));
  };

  const viewBody = view === "time"
    ? h("div", {}, h("p", "dim", mine ? "Твоя последняя реплика: кто и сколько работал." : ex?.ms ? "Одна фраза из проверки: дорожки идут одновременно. Поговори — и здесь будет твоя." : "Поговори — и здесь появятся секунды твоей реплики."), mine || ex?.ms ? timeline(mine || ex) : "")
    : view === "cost" ? cost()
    : !ex ? h("p", "dim", "Примера для этого языка ещё нет.")
    : h("div", {}, h("p", "dim", `Ученик сказал «${ex.say.replace(/\.$/, "")}» вместо «${ex.text.replace(/\.$/, "")}». Что получилось на каждом шаге:`),
        h("ol", "case", TRACKS.map(t => h("li", {}, h("button", { onclick: () => trackSheet(t) }, h("small", {}, t.name), sample(t.id, ex))))));

  const body = h("div", "page-wrap page-content",
    seg("Что показать", [["time", "Время"], ["cost", "Деньги"], ["case", "Пример"]], view, v => { view = v; insidePage(); refocus(box, "Что показать"); }),
    viewBody,
    h("p", "dim", "Нажми на любую дорожку: как устроен шаг, какие есть модели и кто их отдаёт."),
    h("h2", {}, "Проверить и настроить"),
    rowLink("coins", "Модели и цены", `${currentSet() ? SETS[currentSet()] : "Свой набор"} · ≈ ${usd(hourly())}/ч`, "#inside/models", "lilac"),
    rowLink("layers", "Указания моделям", "Что велено собеседнику и остальным — дословно", "#inside/agents", "sky"),
    rowLink("voice", "Проверь сам", "Каждый шаг отдельно, на твоём голосе", "#inside/" + firstTry(), "mint"),
    h("h2", {}, "Чему здесь не верить"),
    h("ul", { style: "padding-left:20px;display:grid;gap:8px" }, [...(WEAK[target()] || NEW), ...COMMON].map(x => h("li", {}, x))));

  fill(box, pageHead("Устройство", "sky", "gears", "", "", "#more"), body);
}

function modelsPage(box) {
  const cur = currentSet();
  const stageRows = TRACKS.filter(t => t.stage).map((t, i) => {
    const m = chosen(t.stage);
    return h("button", { class: "process", onclick: () => trackSheet(t) },
      h("b", {}, String(i + 1)),
      h("span", "stack", h("strong", {}, t.name), h("small", {}, m.name + (m.seller ? " · " + m.seller : ""))),
      h("span", {}, money(m.hour) + "/ч"),
      ico("next", 16));
  });

  const body = h("div", "page-wrap page-content",
    h("p", "dim", `За час разговора — примерно ${C.hour.turns} реплик. Звуки и правила работают бесплатно (${HERE()}).`),
    presetsBlock(() => modelsPage(box)),
    h("p", "dim", cur ? C.why[cur] : "Свой набор: ты выбрал отдельные модели ниже."),
    h("h2", {}, "Каждый шаг отдельно"),
    h("div", {}, stageRows),
    h("div", "meter-label", h("span", {}, "Всего за час"), h("b", {}, `≈ ${usd(hourly())}`)),
    h("p", "dim", "Поставщик выбирается по скорости не дороже обычной цены. Ускоренный тариф отключён."),
    rowLink("layers", "Путь одной фразы", "Время, деньги и пример разбора", "#inside", "sky"));

  fill(box, pageHead("Модели и цены", "lilac", "gears", h("div", "more-price", h("strong", {}, `≈ ${usd(hourly())} / час`), h("span", "dim", cur ? SETS[cur] : "Свой набор")), "", "#more"), body);
}

function sample(id, x) {
  const got = (...k) => h("p", "got", ...k);
  if (id === "ear") return got("запись ", num(x.sec, 1), " с");
  if (id === "stt") return got(x.heard);
  if (id === "guess") return h("div", {}, got(x.text), h("p", "dim", x.why));
  if (id === "sounds") return got("[ " + x.sounds + " ]");
  if (id === "rules") return h("div", {}, got(x.fix), x.issue && h("p", "dim", x.issue.text + (x.issue.bad ? `; серьёзность ${x.issue.bad}` : "")));
  if (id === "talk") return h("div", {}, got(x.answer), x.notes && h("p", "dim", x.notes));
  return h("p", {}, `первый звук через ${num(x.first, 1)} с после конца фразы`);
}

function trackSheet(t) {
  const q = Q[target()] || {}, b = sheet(t.name, h("p", {}, h("b", {}, t.io)), h("p", {}, t.about));
  if (t.id === "sounds" && q.ear) b.append(h("p", {}, `У носителей верно расслышано ${num(100 - q.ear["носители"][0], 1)}% звуков.`));
  if (t.id === "rules" && q.exam) b.append(h("p", {}, `На экзамене замечает ${q.exam.total.word}% ошибок, когда фраза известна заранее${q.talk ? `, и ${q.talk.caught}% в разговоре` : ""}.`), q.exam.picks ? h("div", {}, h("h3", {}, "Что даёт придирчивость"), picksTable(q.exam.picks)) : "");
  b.append(h("div", "row", t.test && h("button", { class: "outline", onclick: () => jump("inside/" + t.test) }, "Проверить самому"), ["guess", "talk"].includes(t.id) && h("button", { class: "chip-btn", onclick: () => jump("inside/agents") }, "Что ей велено")));
  const refresh = () => { if (location.hash.startsWith("#inside")) insidePage(location.hash.split("/")[1]); };
  if (t.stage) b.append(h("h3", {}, "Кто это делает"), t.stage === "voice" ? voiceList(refresh) : modelList(t.stage, refresh));
  else b.append(h("p", "dim", `${t.local}. Работает бесплатно: ${t.id === "ear" ? "в браузере" : HERE()}.`));
}

const picksTable = p => table(["Придирчивость", "Ловит ошибок", "Зря, фраз"], C.picks.map((t, i) => [t.name, p[i][0] + "%", p[i][1] + "%"]));
const COMMON = ["Экзамен по видам ошибок сделан синтезированными голосами, а живые люди ошибаются мягче. Отмечай «зря» и «пропустил ошибку»: так видно, где репетитор неправ."];
const NEW = ["Этот язык новый, экзамен короткий. Поправкам верь осторожнее, чем по-русски и по-чешски."];
const LIVE = {
  en: p => `Пятеро экспертов оценили каждый звук в ${p.n} фразах живых учеников. Верным звукам репетитор ставит в среднем ${p.good}, неверным — ${p.bad}, и отличает одни от других в ${p.tell} случаях из 100. Балл фразы совпадает с оценкой экспертов на ${num(p.phrase, 2)}, где 1 — полностью.`,
  cs: p => `Экзамен по чешскому, ступень A2: ${p.n} реплик, носители говорят с учениками. Носителям репетитор ставит в среднем ${p.good}, ученикам — ${p.bad}, и отличает одних от других в ${p.tell} случаях из 100.`
};
const WEAK = {
  ru: ["В разговоре фраза неизвестна заранее. «Дом» → «том» остаётся осмысленным, и ошибку не отличить от другого слова. Точнее всего — «Проверь сам» → «Звуки» и карточки.", "Ударение в служебных словах (уже, меня, если) не судим: в живой речи они почти безударны.", "Картавое «р» отдельно не проверено."],
  cs: ["Долгота гласных — самое слабое место: краткую вместо долгой репетитор замечает в двух случаях из трёх.", "Ударение не оцениваем: у самих чехов первый слог звучит сильнейшим лишь в 31% слов.", "Грамматику репетитор не разбирает: может лишь повторить твою мысль уже верно."],
  uk: ["«і» вместо «и» — самое слабое место: «кіт» вместо «кит» тренировка пропускает чаще, чем в половине случаев.", "Безударные «е» и «и» в живой речи сближаются: за это не поправляем."]
};

/* ---------- указания: что велено каждой модели ---------- */
async function agentsPage(box) {
  let a; try { a = await api("api/agents"); } catch (e) { return oops(e); }
  const text = t => h("div", "prompt", t.trim().split("\n").filter(Boolean).map(l => h("p", l.startsWith("- ") ? "li" : "", l.replace(/^- /, ""))));
  const who = (s, m) => h("p", "dim", nameOf(s, m) + (s === "talk" ? ` · ${money(chosen("talk").hour)} за час` : ""));
  const own = h("textarea", { rows: 3, maxlength: 600, "aria-label": "Свои указания собеседнику", placeholder: "Например: говори про велосипеды и рыбалку, вставляй сленг", value: a.talk.own });
  const stNote = h("span", "dim");

  const body = h("div", "page-wrap page-content",
    h("p", "dim", "Здесь работают пять помощников. Ниже — их настоящие указания, дословно из программы, для твоей пары языков."),
    h("section", "agent", h("h2", {}, "Собеседник"), who("talk", a.talk.model),
      h("dl", "facts", h("dt", {}, "видит"), h("dd", {}, `твою реплику текстом и последние ${a.talk.memory / 2} пар реплик`), h("dt", {}, "отдаёт"), h("dd", {}, "ответ и перевод"), h("dt", {}, "не знает"), h("dd", {}, "как ты произнёс: поправки решает код")),
      h("label", "field", h("span", {}, "Добавь своё"), own),
      h("div", "row", h("button", { class: "primary", onclick: e => busy(e.currentTarget, async () => { await api("api/prefs", { folder: { own: own.value.trim() || null } }); stNote.textContent = "Сохранено, действует со следующей реплики."; }) }, "Сохранить"), stNote),
      h("details", {}, h("summary", {}, "Характер и правила речи"), text(a.talk.prompt)),
      h("details", {}, h("summary", {}, "Ходы: подсказка к каждой реплике"), h("p", "dim", "Порядок после обычной реплики: " + a.talk.round.join(", ") + "."), h("dl", "facts moves", Object.entries(a.talk.moves).flatMap(([k, v]) => [h("dt", {}, k), h("dd", {}, v)]))),
      h("details", {}, h("summary", {}, "Роль в сценке"), text(a.talk.scene))),
    h("section", "agent", h("h2", {}, "Догадка"), who("guess", a.guess.model), h("p", {}, `Возвращает слово, которое ты хотел сказать. Ждём не дольше ${num(a.guess.wait, 1)} с, а верить ли ей, решает словарь.`), h("details", {}, h("summary", {}, "Указание"), text(a.guess.prompt))),
    h("section", "agent", h("h2", {}, "Просьбы голосом"), who("guess", a.commands.model), h("p", {}, "Сначала просьбу ищут простые правила, модель подключается, только если они сомневаются."), h("p", "dim", "Понимает: " + a.commands.names.join(", ") + "."), h("details", {}, h("summary", {}, "Указание"), text(a.commands.prompt))),
    h("section", "agent", h("h2", {}, "Карточки"), who("guess", a.cards.model), h("p", {}, "Один раз на слово: перевод, пример, заметка, формы слова и что искать на картинке."), h("details", {}, h("summary", {}, "Указание"), text(a.cards.prompt))),
    h("section", "agent", h("h2", {}, "Второе мнение"), h("p", "dim", nameOf("talk", a.second.model)), h("p", {}, "Слушает твою запись, только когда ты сам нажал кнопку в окне слова."), h("details", {}, h("summary", {}, "Указание"), text(a.second.prompt))),
    h("section", "agent", h("h2", {}, "Правила без нейросети"), h("p", {}, "Поправку собирает код из готовых фраз, поэтому репетитор не выдумывает ошибок."),
      h("dl", "facts", a.rules.pick.flatMap(p => [h("dt", {}, p.name), h("dd", {}, `ошибки от ${p.from_} баллов серьёзности`)])),
      h("details", {}, h("summary", {}, "Готовые фразы и подсказки"), h("p", { lang: target() }, [...a.rules.open, ...a.rules.good].join(" · ")), h("dl", "facts moves", Object.entries(a.rules.tips).flatMap(([k, v]) => [h("dt", { lang: target() }, k), h("dd", {}, v)])))));

  fill(box, pageHead("Указания", "sky", "gears", "", "", "#inside"), body);
}

/* ---------- проверь сам ---------- */
const TESTS = { stt: "Слова", guess: "Догадка", sounds: "Звуки", talk: "Ответ", voice: "Голос" };
const canTry = k => k === "sounds" || C.stages[k].some(m => !m.need), firstTry = () => canTry("stt") ? "stt" : "sounds";     // без ключей работает только «Звуки»
const than = (ms, sec) => !sec ? "" : ms / 1000 < sec * .75 ? " — быстрее обычного" : ms / 1000 > sec * 1.4 ? " — медленнее обычного" : " — как обычно";
const verdict = (ms, cost, sec) => h("p", "verdict", h("b", {}, num(ms / 1000, 1) + " с"), than(ms, sec), " · ", h("b", {}, cost < .00005 ? "меньше $0,0001" : "$" + num(cost, 4)));

async function tryPage(box, to) {
  const k = TESTS[to] ? to : firstTry(), page = h("div", "try");
  try { R = await api("api/rating"); } catch {}
  const body = h("div", "page-wrap page-content",
    seg("Этап", Object.entries(TESTS), k, v => { history.replaceState(null, "", "#inside/" + v); tryPage(box, v).then(() => refocus(box, "Этап")); }, "five"),
    page);
  fill(box, pageHead("Проверь сам", "mint", "gears", "", "", "#inside"), body);
  TRY[k](page);
  if (!canTry(k)) {     // пробовать нечем: вместо полей и кнопок — чего не хватает
    const [about, ...rest] = page.children; rest.forEach(e => e.tagName !== "SECTION" && e.remove()); about.after(keyAsk("Для этой проверки нужен ключ OpenRouter"));
  }
}

const post = (stage, q, body) => api(at("api/try/" + stage, { lang: target(), level: S.level, ...q }), body ?? {});
const field = (label, v) => h("textarea", { class: "big", "aria-label": label, rows: Math.max(2, Math.ceil(v.length / 34)), lang: target(), spellcheck: "false" }, v);
const wait = (box, t = "Жду ответа…") => fill(box, h("p", "status wait", t)), fail = (box, e) => fill(box, h("p", "trouble", "Не получилось: " + e.message));
const big = (...x) => h("section", {}, h("h2", {}, "Что показали большие проверки"), ...x);
function vote(stage, box, a, b, show) {
  const id = x => x.model || x.id, end = async w => { if (w) try { R = await api("api/rating", { stage, win: id(w), lose: id(w === a ? b : a) }); } catch (e) { oops(e); } show(); fill(box, rating(stage)); };
  fill(box, h("div", "row", h("button", { class: "primary", onclick: () => end(a) }, "Первый лучше"), h("button", { class: "primary", onclick: () => end(b) }, "Второй лучше"), h("button", { class: "chip-btn", onclick: () => end() }, "Одинаково")));
}
const rating = stage => {
  const z = Object.entries(R[stage] || {}).sort((x, y) => y[1][0] / y[1][1] - x[1][0] / x[1][1]);
  return h("div", {}, h("h2", {}, "Твой рейтинг"), z.length ? table(["Модель", "Выбрал", "Сравнений"], z.map(([k, [w, n]]) => [nameOf(stage, k), w, n])) : h("p", "dim", "Пока пусто: выбирай, какой ответ лучше, и он сложится сам."));
};
const shuffle = z => z.map(x => [Math.random(), x]).sort((a, b) => a[0] - b[0]).map(x => x[1]);

const TRY = {
  stt(p) {
    const ms = C.stages.stt.filter(m => !m.need), on = new Set([chosen("stt").id, ...ms.map(m => m.id)].slice(0, 4)), st = h("p", { class: "status", role: "status" }), out = h("div");
    const go = async a => {
      fill(out); st.textContent = "Одну и ту же запись слушают несколько моделей."; const { id } = await api("api/keep", a);
      const rows = await Promise.all(ms.filter(m => on.has(m.id)).map(async m => { const box = h("div", "res", h("h3", {}, m.name)); out.append(box); try { const r = await post("stt", { id, model: m.id }); box.append(h("p", "said", r.text || "ничего не расслышала"), verdict(r.ms, r.usd, m.sec)); return [box, r.text]; } catch (e) { box.append(h("p", "status", "Не получилось: " + e.message)); } }));
      const ok = rows.filter(Boolean), words = t => t.toLowerCase().match(/[\p{L}\d-]+/gu) || [], common = ok.map(([, t]) => words(t));
      for (const [box, t] of ok) { const s = box.querySelector(".said"); fill(s, ...t.split(/([\p{L}\d-]+)/gu).map(x => /[\p{L}\d]/u.test(x) && !common.every(c => c.includes(x.toLowerCase())) ? h("mark", {}, x) : x)); }
      out.prepend(playBtn("api/wav/" + id, "Моя запись", "outline"), h("p", {}, ok.length < 2 ? "" : new Set(common.map(c => c.join(" "))).size === 1 ? "Все услышали одно и то же." : "Подчёркнуто то, что расслышали по-разному.")); st.textContent = "";
    };
    const mic = micButton("Сказать фразу", go, st); mic.className = "primary mic";
    p.append(h("p", {}, "Скажи фразу, можно с нарочной ошибкой. Хорошая модель запишет то, что ты сказал, а не то, что хотел."), h("div", "row", mic), st, out, big(modelList("stt", undefined, canTry("stt"))));
  },
  guess(p) {
    const F = { ru: ["Сопака громко лает", "Мишка бежит в норку от кота", "Он бил по мячу", "Дай мне сапку, на улице холодно"], cs: ["Praga je krásná", "Mám rád cerveny jablko", "Piju kávu s mléko", "Jdu do skoly"], uk: ["Відчини твері", "Іде сильний тощ", "Болить жевіт"], en: ["I sink it is cold", "A glass of vine, please", "He is in the bat"], es: ["Tengo un pero negro", "Como pan con keso", "Hace mucho calo"] }[target()];
    const i = field("Фраза с ошибкой", F[0]), out = h("div");
    const b = h("button", { class: "primary", onclick: async () => {
      wait(out);
      try {
        const r = await post("guess", { text: i.value, model: S.guess });
        fill(out, h("div", "res", h("p", "said", r.got), h("p", {}, r.got === i.value ? "Осталось как было." : "Так поймёт репетитор."),
          ...r.why.map(([x, y, ok, w]) => h("p", ok ? "yes" : "no", `«${x}» → «${y}»: ${w}`)),
          r.why.length ? "" : h("p", "dim", "Модель ничего менять не предложила."),
          verdict(r.ms, r.usd, chosen("guess").sec),
          r.late && h("p", "dim", "В разговоре ждём не дольше 2,2 с, поэтому этот ответ опоздал бы.")));
      } catch (e) { fail(out, e); }
    } }, "Проверить");
    const g = Q[target()]?.intent;
    p.append(h("p", {}, "Напиши фразу с перепутанным звуком. Модель предложит нужное слово, а правила решат, верить ли ей."), i, h("div", "row small", F.map(t => h("button", { class: "chip-btn", onclick: () => { i.value = t; b.click(); } }, t))), h("div", "row", b), out, big(g ? h("p", {}, `Возвращает ${g.back}% искажённых слов. Верных фраз испортила ${g.spoiled} из ${g.clean}.`) : h("p", "dim", "Для этого языка ещё не мерили."), modelList("guess", undefined, canTry("guess"))));
  },
  sounds(p) {
    const l = C.langs[target()]; let k = 0; const i = field("Фраза для чтения", l.phrases[0]), st = h("p", { class: "status", role: "status" }), out = h("div");
    const check = async blob => { st.textContent = "Разбираю…"; try { const r = await api(at("api/assess", { lang: target(), text: i.value }), blob); if (!r.words.length) throw new Error("В записи не слышно речи"); st.textContent = `Готово за ${num(r.ms / 1000, 1)} с. Нажми на слово, чтобы услышать себя.`; fill(out, result(r)); } catch (e) { st.textContent = e.message; } };
    const demo = l.demo.length ? h("select", { "aria-label": "Готовый пример с ошибкой", id: "demo", style: "width:auto;max-width:200px", onchange: async e => { const d = l.demo[e.target.value]; e.target.value = ""; if (!d) return; i.value = d.text; check(await (await fetch(at("api/demo/" + d.i))).blob()); } }, h("option", { value: "" }, "Пример…"), l.demo.map((d, n) => h("option", { value: n }, d.note))) : "";
    const mic = micButton("Прочитать вслух", check, st); mic.className = "primary mic";
    p.append(h("p", {}, "Фраза известна заранее, поэтому проверка здесь самая точная. Прочитай её или впиши свою."), i,
      h("div", "row", mic, playBtn(() => sayUrl(i.value), "Как надо", "outline"), h("button", { class: "chip-btn", onclick: () => { i.value = l.phrases[k = (k + 1) % l.phrases.length]; fill(out); st.textContent = ""; } }, "Другая фраза"), demo, h("label", { class: "file" }, h("input", { type: "file", accept: "audio/*", class: "sr", onchange: e => e.target.files[0] && check(e.target.files[0]) }), h("span", {}, "Файл"))),
      st, out);
    quality(p);
  },
  talk(p) {
    const F = { ru: "Вчера весь день чинил старый велосипед, и он всё равно скрипит.", cs: "Včera jsem celý den opravoval staré kolo a pořád vrže.", uk: "Вчора цілий день лагодив старий велосипед, а він усе одно скрипить.", en: "I spent all day fixing my old bike and it still squeaks.", es: "Ayer pasé todo el día arreglando mi bici vieja y sigue chirriando." }[target()];
    const i = field("Твоя реплика", F), out = h("div"), ask = h("div", {}, rating("talk"));
    const b = h("button", { class: "primary", onclick: async () => {
      const two = shuffle(C.stages.talk.filter(m => !m.need)).slice(0, 2), cols = two.map((m, n) => h("div", {}, h("h3", {}, n ? "Второй" : "Первый"), h("p", "status wait", "думает…")));
      fill(out, h("div", "duel", cols)); fill(ask);
      const r = await Promise.all(two.map(async (m, n) => { try { const x = await post("talk", { text: i.value, model: m.id }); cols[n].replaceChildren(cols[n].firstChild, h("p", { lang: target() }, x.text), x.notes && h("p", "dim", x.notes)); return x; } catch (e) { cols[n].append(h("p", "status", e.message)); } }));
      if (r[0] && r[1]) vote("talk", ask, ...two, () => two.forEach((m, n) => { cols[n].firstChild.textContent = m.name; cols[n].append(verdict(r[n].first, r[n].usd, m.sec)); }));
    } }, "Спросить двоих");
    const d = Q.dialog;
    p.append(h("p", {}, "Одна реплика — два ответа. Чьи они, узнаешь после выбора."), i, h("div", "row", b), out, ask, big(d?.after[target()] ? h("p", {}, `Восемь разных учеников поговорили с репетитором. Судьи вслепую поставили ${num(d.after[target()])} из 10, прежнему — ${num(d.before[target()])}.`) : "", modelList("talk", undefined, canTry("talk"))));
  },
  voice(p) {
    const i = field("Фраза", TRYOUT[target()]), out = h("div"), ask = h("div", {}, rating("voice"));
    const b = h("button", { class: "primary", onclick: async () => {
      const all = shuffle(voices(target()).map(([k, v]) => ({ k, ...v }))), a = all[0], two = [a, all.find(v => v.sex === a.sex && v.model !== a.model) || all[1]];
      const cols = two.map((m, n) => h("div", {}, h("h3", {}, n ? "Второй" : "Первый"), h("p", "status wait", "читает…")));
      fill(out, h("div", "duel", cols)); fill(ask);
      const r = await Promise.all(two.map(async (v, n) => { try { const x = await post("voice", { text: i.value, voice: v.k }); cols[n].replaceChildren(cols[n].firstChild, playBtn(() => bytes(x.wav), "Слушать", "outline")); return x; } catch (e) { cols[n].append(h("p", "status", e.message)); } }));
      if (r[0] && r[1]) vote("voice", ask, ...two, () => two.forEach((v, n) => { const m = C.stages.voice.find(m => m.id === v.model); cols[n].firstChild.textContent = `${v.name}, ${m.name}`; cols[n].append(verdict(r[n].first, r[n].usd, m.sec)); }));
    } }, "Озвучить двумя голосами");
    p.append(h("p", {}, "Одна фраза, два голоса, имена спрятаны. Послушай оба и выбери, с кем приятнее говорить."), i, h("div", "row", b), out, ask, h("section", {}, h("h2", {}, "Все голоса"), voiceList(undefined, canTry("voice"))));
  }
};

function result(r) {
  const s = h("section"), w = h("div", "wordsrow", r.words.map(x => h("button", { class: "word " + x.verdict, onclick: () => typeof hear === "function" && hear(r, x).catch(oops) }, h("b", { lang: r.lang }, x.text), typeof phones === "function" && phones(x, r.lang), h("small", {}, x.score))));
  const row = h("div", "row", playBtn("api/wav/" + r.id, "Вся запись", "outline"), C.azure.includes(r.lang) && h("button", { class: "chip-btn", onclick: async e => { const b = e.currentTarget; b.disabled = true; try { const d = await api("api/azure/" + r.id); s.append(h("p", "dim", `Azure ставит ${num(d.score)} из 100: ` + d.words.map(x => `${x.text} ${num(x.score)}`).join(", ") + ". Ударений он не слышит.")); } catch (x) { oops(x); } } }, "Что скажет Azure"));
  s.append(h("div", "tiles", h("div", {}, h("b", { class: grade(r.score) }, r.score), h("span", {}, "точность из 100")), h("div", {}, h("b", {}, num(r.rate ?? 0)), h("span", {}, `слога/с, у носителей ${num(C.langs[r.lang].rate)}`))),
    w, h("p", "dim", "Под звуком — что прозвучало вместо него. Число — точность слова."),
    ...(typeof fact === "function" ? r.issues.map(q => fact(r, q)) : []),
    ...(r.pauses || []).map(p => h("p", "dim", `Пауза ${num(p.sec)} с после «${p.after}»`)),
    row, r.transcript && r.transcript !== r.text ? h("p", "dim", "Распознавание слов услышало: " + r.transcript) : "");
  return s;
}

function quality(p) {
  const q = Q[target()] || {}, ex = q.exam, tk = q.talk;
  if (!ex) return p.append(big(h("p", "dim", "Для этого языка ещё не мерили.")));
  const tile = (b, s) => h("div", {}, h("b", {}, b), h("span", {}, s)), K = Object.entries(ex.kinds).sort((x, y) => y[1].word - x[1].word);
  p.append(big(
    h("div", "tiles", tile(ex.total.word + "%", `ошибок замечено, фраза известна (из ${ex.total.n})`), tk && tile(tk.caught + "%", `в разговоре (из ${tk.n})`), tile(ex.total.falsered + "%", "лишних красных на верных фразах")),
    ex.total.all && ex.total.all[1] > ex.total.n && h("p", "dim", `Не в счёт ${ex.total.all[1] - ex.total.n} записей, где исходная модель ошибки не слышит. Если считать все ${ex.total.all[1]}, замечено ${ex.total.all[0]}%.`),
    (q.people || q.clean) && h("h3", {}, "На живых людях"),
    q.people && h("p", {}, LIVE[target()](q.people)),
    q.clean && h("p", {}, `Носители читали отдельные слова, каждый на своём микрофоне: чистыми признаны ${q.clean["люди"]}% звуков. Остальное — цена строгости.`),
    q.drill && h("h3", {}, "В тренировке"),
    q.drill && h("p", {}, `Из 100 верных попыток засчитаны ${q.drill.people} у живых людей и ${q.drill.right} у нейроголосов. Из 100 подменённых звуков не засчитаны ${q.drill.wrong}.${q.other ? ` Другое слово вместо нужного узнаёт в ${Math.floor(q.other.caught)} случаях из 100.` : ""}`),
    h("h3", {}, "По видам ошибок"),
    table(["Вид", "Фраза известна", ...(tk ? ["В разговоре"] : [])], K.map(([k, v]) => [k, h("span", "cellbar", h("span", "errbar up", h("i", { style: `width:${v.word}%` })), v.word + "%"), ...(tk ? [tk.kinds[k] == null ? "—" : tk.kinds[k] + "%"] : [])])),
    ex.picks && h("details", {}, h("summary", {}, "Что меняет придирчивость"), picksTable(ex.picks)),
    h("details", {}, h("summary", {}, "Экзамен по голосам"), table(["Голос", "Замечено", "Лишняя красная"], Object.entries(ex.voices).map(([k, v]) => [k, v.word + "%", v.falsered + "% фраз"]))),
    q.round && h("details", {}, h("summary", {}, "Круговой тест: звуки → чужой голос → распознавание"), table(["Что распознаём", "Слов верно", "Букв верно"], q.round)),
    Q.date && h("p", "dim", "Проверено " + Q.date.split("-").reverse().join(".") + ".")));
}
