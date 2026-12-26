"use strict";
/* Успехи: «было и стало» своим голосом, 14 дней точности, трудные слова и звуки, прошлые беседы и их экспорт. */
let days = 0;

function progressPage(sub) {
  const box = $("#progress"); box.className = "other results";
  return (sub === "talks" ? talksPage : statsPage)(box);
}

function _build14(list) {
  const byDay = new Map((list || []).map(x => [x.day, x]));
  const lastStr = list?.length ? list.at(-1).day : new Date().toISOString().slice(0, 10);
  const end = new Date(lastStr + "T12:00:00");
  return Array.from({ length: 14 }, (_, i) => {
    const dt = new Date(end); dt.setDate(end.getDate() - (13 - i));
    const key = dt.toISOString().slice(0, 10), hit = byDay.get(key);
    return { day: key, date: dt, score: hit ? Math.round(hit.score) : null, n: hit ? hit.n : 0 };
  });
}
const _fmtDay = (dt, short) => dt.toLocaleDateString("ru", { day: "numeric", month: short ? "short" : "long" });

async function statsPage(box) {
  let d, thenList = [];
  try {
    [d, thenList] = await Promise.all([api("api/stats?days=" + days), api("api/then").catch(() => [])]);
  } catch (e) { fill(box, pageHead("Успехи", "mint", "hill"), h("div", "page-wrap page-content", h("p", "trouble", e.message))); return; }

  const span14 = _build14(d.days), active14 = span14.filter(x => x.score != null).length;
  const periodLbl = `${span14[0].date.getDate()}–${_fmtDay(span14[13].date, false)}`;
  const tile = (n, ...forms) => h("div", {}, h("strong", {}, String(n)), plural(n, ...forms).slice(String(n).length + 1));
  const stats = h("div", "statistics",
    tile(active14, "день из 14", "дня из 14", "дней из 14"),
    tile(d.said || 0, "слово вслух", "слова вслух", "слов вслух"),
    tile(d.known || 0, "разное слово", "разных слова", "разных слов"));

  const body = h("div", "page-wrap page-content");
  if (!d.said) {
    const hasKey = !!ME.keys?.OPENROUTER_API_KEY;
    body.append(
      days ? seg("За сколько времени", [[7, "неделя"], [30, "месяц"], [0, "всё время"]], days, v => { days = +v; progressPage(); }, "chips") : "",
      h("div", "empty-box",
        h("p", {}, days
          ? "За это время ты ничего не говорил вслух."
          : "Здесь появятся твоя точность за 14 дней, «было и стало» своим голосом и трудные звуки."),
        h("a", { class: "primary full split", href: hasKey ? "#talk" : "#sounds" }, hasKey ? "Начать разговор" : "Потренировать звуки", ico("right", 22)),
        !hasKey && keyAsk("Для разговора нужен ключ OpenRouter, а звуки работают сразу.")));
    fill(box, pageHead("Успехи", "mint", "hill", stats, h("span", {}, periodLbl)), body);
    return;
  }

  /* 14-дневный график точности с ползунком */
  let sel = span14.reduce((best, x, i) => x.score != null ? i : best, 13);
  const valEl = h("span", {}, span14[sel].score ?? "—");
  const lblEl = h("div", {}, _fmtDay(span14[sel].date, false) + (span14[sel].score != null ? ` · ${plural(span14[sel].n, "реплика", "реплики", "реплик")}` : " · день отдыха"));
  const minS = Math.min(60, ...span14.filter(x => x.score != null).map(x => Math.floor(x.score / 10) * 10));
  const midS = Math.round((minS + 100) / 2);
  const cols = span14.map((x, i) => h("i", {
    class: (i === sel ? "selected" : "") + (x.score == null ? " gap" : ""),
    style: `--h:${x.score == null ? 3 : Math.max(8, Math.round((x.score - minS) * 100 / Math.max(10, 100 - minS)))}%`
  }));
  const range = h("input", {
    type: "range", min: 0, max: 13, value: sel, "aria-label": "День занятия",
    oninput: e => {
      sel = +e.target.value; const x = span14[sel];
      valEl.textContent = x.score ?? "—";
      lblEl.textContent = _fmtDay(x.date, false) + (x.score != null ? ` · ${plural(x.n, "реплика", "реплики", "реплик")}` : " · день отдыха");
      cols.forEach((c, i) => c.classList.toggle("selected", i === sel));
    }
  });

  const said = days && d.said < 10 ? (await api("api/stats?days=0").catch(() => d)).said : d.said;     // по паре слов балл обманывает: молчим, пока их не десять
  if (said < 10) body.append(h("div", "period", h("h2", {}, "Точность слов")), h("p", "dim", `Пока мало слов — скажи ещё ${10 - said}.`));
  else body.append(
    h("div", "period", h("h2", {}, "Точность слов"), h("span", {}, "из 100")),
    h("div", "reading", valEl, lblEl),
    h("div", "graph", h("div", { class: "ticks", "aria-hidden": "true" }, h("span", {}, "100"), h("span", {}, String(midS)), h("span", {}, String(minS))), h("div", { class: "columns", "aria-hidden": "true" }, cols), range),
    h("div", "axis", h("span", {}, _fmtDay(span14[0].date, true)), h("span", {}, _fmtDay(span14[13].date, true))));

  /* Было и стало своим голосом (api/then) */
  if (Array.isArray(thenList) && thenList.length) {
    const thenCard = item => {
      const badge = item.sound && typeof letter === "function"
        ? letter(item.sound, item.now?.level ?? 75, { size: 52 })
        : h("div", "letter-badge", item.sound || String(item.now?.level ?? "✓"));
      return h("div", "then-card",
        h("div", "breakthrough",
          badge,
          h("span", "stack",
            h("strong", { lang: target() }, item.text),
            h("small", {}, [item.tr, item.was && item.now && `было ${item.was.level} → стало ${item.now.level}`].filter(Boolean).join(" · ")))),
        h("div", "beforeafter",
          item.was?.turn && playBtn(() => `api/voice/${item.was.turn}`, "В начале", "listen-sample"),
          item.now?.turn && playBtn(() => `api/voice/${item.now.turn}`, "Сегодня", "listen-sample preferred")));
    };
    body.append(h("h2", {}, "Было и стало"), thenCard(thenList[0]),
      thenList.length > 1 && h("details", "then-more",
        h("summary", {}, `Ещё ${plural(thenList.length - 1, "пример", "примера", "примеров")}`),
        ...thenList.slice(1).map(thenCard)));
  }

  /* Быстрые входы: трудные звуки и прошлые беседы */
  const topSounds = d.sounds.slice(0, 3).map(s => s.want).join(", ");
  body.append(
    h("h2", {}, "Над чем поработать"),
    seg("За сколько времени", [[7, "неделя"], [30, "месяц"], [0, "всё время"]], days, v => { days = +v; progressPage(); }, "chips"),
    d.sounds.length ? rowLink("voice", "Трудные звуки", topSounds ? `${topSounds} · открыть тренировку` : "Посмотреть по звукам", () => soundsSheet(d.sounds), "sun") : "",
    rowLink("history", "Прошлые беседы", "Записи разговоров и разбор реплик", "#progress/talks", "lilac"),
    h("h2", {}, "Слова, где ошибок больше"),
    d.words.length
      ? h("ol", "rank", d.words.slice(0, 15).map(w => h("li", {}, h("button", { onclick: () => takesSheet(w.text) },
          h("span", "word-col", h("b", { lang: target() }, w.text), h("span", "errbar", h("i", { style: `width:${Math.round(100 * w.bad / w.n)}%` })), h("small", {}, `${w.bad} из ${w.n} · ${w.what}`)),
          ball(w.score), ico("next", 17)))))
      : h("p", "dim", "Уверенных ошибок за этот период нет."));

  fill(box, pageHead("Успехи", "mint", "hill", stats, h("span", {}, periodLbl)), body);
}

function soundsSheet(sounds) {
  const b = sheet("Трудные звуки", h("ol", "rank", sounds.map(s => {
    const to = typeof soundLink === "function" ? soundLink(s.id || s.want) : "#sounds";
    return h("li", {}, h("div", {},
      typeof letter === "function" ? letter(s.want, Math.round(100 * (1 - s.bad / s.n)), { size: 46 }) : h("span", "glyph", s.want),
      h("span", "word-col",
        h("b", {}, `${s.bad} из ${s.n}`),
        h("span", "errbar", h("i", { style: `width:${Math.round(100 * s.bad / s.n)}%` })),
        h("small", {}, "чаще " + (s.heard === "нет" ? "пропадает" : `звучит «${s.heard}»`) + (s.tip ? ` · ${s.tip}` : ""))),
      h("button", { class: "chip-btn", onclick: () => jump(to) }, "Тренировать")));
  })));
  return b;
}

async function takesSheet(text) {
  const b = sheet(text, h("p", "wait", "Ищу записи…"));
  try {
    const z = await api("api/said?" + new URLSearchParams({ text }));
    fill(b,
      h("div", "listens", playBtn(() => sayUrl(text), "Как надо", "listen-sample"), h("button", { class: "listen-sample", onclick: () => addSheet(text) }, ico("plus", 18), "В словарик")),
      history_(z));
  } catch (e) { fill(b, h("p", "trouble", e.message)); }
}

/* ---------- прошлые беседы ---------- */
async function talksPage(box) {
  let z;
  try { z = await api("api/journal"); } catch (e) { fill(box, pageHead("Беседы", "lilac", "cards", "", "", "#progress"), h("div", "page-wrap page-content", h("p", "trouble", e.message))); return; }
  const body = h("div", "page-wrap page-content",
    h("p", "dim", (z.length ? plural(z.length, "беседа", "беседы", "бесед") + ". " : "") + (ME.site ? "Записи и тексты лежат на сервере сайта, видишь их только ты." : "Записи и тексты лежат только на этом компьютере.")),
    z.length
      ? h("ol", "talks", z.map(t => h("li", {}, h("button", { onclick: () => diary(t) },
          h("span", "stack",
            h("strong", { lang: target() }, t.first ? `«${t.first}»` : "Только приветствие"),
            h("small", {}, [when(t.at), plural(t.n, "реплика", "реплики", "реплик"), usd(t.usd || 0), t.marks ? `отметок: ${t.marks}` : ""].filter(Boolean).join(" · "))),
          ball(t.score != null ? Math.round(t.score) : null), ico("next", 17)))))
      : h("p", "empty", S.log ? "Пока пусто. Поговори — и беседа появится здесь." : "Запись бесед выключена в настройках разговора."),
    z.length && h("div", "row small edit", h("button", { class: "chip-btn", onclick: () => sure("Удалить весь журнал?", `Бесед: ${z.length}. Пропадут и записи голоса, и история слов этой папки.`, "Удалить", () => api("api/journal", undefined, "DELETE")) }, "Удалить весь журнал")));
  fill(box, pageHead("Беседы", "lilac", "cards", "", exportBtn(), "#progress"), body);
}

/* ---------- экспорт: одним текстом, чтобы отправить на разбор ---------- */
const exportBtn = t => h("button", { class: "chip-btn", onclick: () => exportSheet(t) }, ico("share", 18), "Экспорт");
async function exportSheet(t) {     // t — одна беседа {id, at}; без неё — всё
  const b = sheet(t ? "Экспорт беседы" : "Экспорт", h("p", "wait", "Собираю текст…"));
  try {
    const d = await api("api/export?" + new URLSearchParams({ tz: Intl.DateTimeFormat().resolvedOptions().timeZone || "", ...(t && { talk: t.id }) }));
    const day = (t?.at ? new Date(t.at * 1000) : new Date()).toLocaleString("sv").slice(0, t ? 16 : 10).replace(/[ :]/g, "-");
    const file = new File([d.text], `tutor-${day}.txt`, { type: "text/plain" });
    const save = () => { const a = h("a", { href: URL.createObjectURL(file), download: file.name }); a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 9e3); note("Файл в загрузках: " + file.name); };
    const send = () => navigator.share({ files: [file] }).catch(e => { if (e.name !== "AbortError") save(); });     // закрыл окно отправки — не сбой
    const phone = matchMedia("(pointer: coarse)").matches && navigator.canShare?.({ files: [file] });
    const inside = [!t && d.talks && plural(d.talks, "беседа", "беседы", "бесед"), d.turns && plural(d.turns, "реплика", "реплики", "реплик"), d.drill && plural(d.drill, "попытка", "попытки", "попыток") + " в тренировке", d.card && plural(d.card, "карточка", "карточки", "карточек") + " вслух"].filter(Boolean).join(", ");
    fill(b,
      h("p", {}, inside + (!t && ME.folders.length > 1 ? " из всех папок" : "") + " — одним текстом: твои слова, ответы репетитора, разбор звуков и отметки. Голоса в файле нет."),
      h("button", { class: "primary full", onclick: phone ? send : save }, ico("share", 21), phone ? "Отправить файл" : "Скачать файл"),
      h("div", "row small",
        phone && h("button", { class: "chip-btn", onclick: save }, "Скачать"),
        h("button", { class: "chip-btn", onclick: e => busy(e.currentTarget, async () => { await navigator.clipboard.writeText(d.text); note("Текст скопирован"); }) }, "Скопировать текст")),
      h("p", "dim", "Репетитор ответил плохо? Нажми «не то» под этим ответом в беседе — отметка попадёт в файл."));
  } catch (e) { fill(b, h("p", "trouble", e.message)); }
}

async function diary(t) {
  let z; try { z = await api("api/journal/" + t.id); } catch (e) { return oops(e); }
  const src = x => "api/voice/" + x.id, rows = z.filter(x => x.result?.words).map(x => ({ r: x.result, src: src(x) }));
  const wrong = typeof mistakes === "function" ? mistakes(rows, 1) : [];
  const flag = (x, mark, b) => {
    const on = b.getAttribute("aria-pressed") !== "true";
    api("api/mark/" + x.id, { mark, on, word: x.marks.find(q => q.mark === mark)?.word }).then(() => b.setAttribute("aria-pressed", String(on)), oops);
  };
  const modesText = t.modes?.length ? t.modes.map(m => C.modes[m]?.[0] || m).join(", ") : "";
  sheet(when(t.at),
    h("div", "row between", h("p", "dim", [modesText, usd(t.usd || 0)].filter(Boolean).join(" · ")), exportBtn(t)),
    wrong.length && typeof mistakeList === "function" ? h("details", {}, h("summary", {}, `Что поправить: ${wrong.length}`), mistakeList(wrong)) : h("p", "dim", "Уверенных ошибок не было."),
    h("div", "diary", z.flatMap(x => {
      const m = k => x.marks.find(q => q.mark === k);
      const btn = k => h("button", { class: "link", "aria-pressed": String(!!m(k)), onclick: e => flag(x, k, e.currentTarget) }, k + (m(k)?.word ? `: ${m(k).word}` : ""));
      return [
        x.heard && h("article", "me",
          x.result?.words && typeof marked === "function" ? marked(x.result, x.text, 1, src(x)) : h("p", "text", x.text),
          x.text !== x.heard && h("p", "raw", `Дословно: «${x.heard}»`),
          h("div", "end", x.wav && playBtn(src(x), "", "round", "Послушать себя"), x.result?.score != null && h("span", "dim", `точность ${x.result.score}`), btn("пропустил ошибку"), btn("зря"))),
        x.said && h("article", "bot",
          h("p", { class: "text", lang: x.lang }, x.said.slice(0, x.after || 0), x.fix ? h("strong", {}, x.said.slice(x.after || 0, (x.after || 0) + x.fix)) : "", x.said.slice((x.after || 0) + (x.fix || 0))),
          x.notes && h("p", "tr", x.notes),
          h("div", "end", h("button", { class: "link", onclick: () => turnSheet(x) }, `${num((x.ms["первый звук"] || 0) / 1000, 1)} с · ${usd(x.usd || 0)}`), btn("не то")))
      ];
    })),
    h("div", "row small edit", h("button", { class: "chip-btn", onclick: () => sure("Удалить беседу?", "Записи и текст исчезнут.", "Удалить", () => api("api/journal/" + t.id, undefined, "DELETE")) }, "Удалить эту беседу")));
}

const nameOf = (s, id) => C.stages[s].find(m => m.id === split(id)[0])?.name || id;
function turnSheet(x) {
  sheet("Об этой реплике",
    typeof timeline === "function" && timeline(x, null),
    h("dl", "facts",
      h("dt", {}, "режим"), h("dd", {}, `${C.modes[x.mode]?.[0] || x.mode}, ${C.picks[x.pick]?.name || ""}`),
      ...Object.entries(x.models || {}).flatMap(([s, id]) => [h("dt", {}, { stt: "слова", guess: "догадка", talk: "собеседник", voice: "голос" }[s] || s), h("dd", {}, nameOf(s, id))]),
      h("dt", {}, "цена"), h("dd", {}, usd(x.usd || 0))));
}
