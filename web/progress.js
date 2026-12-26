"use strict";
/* Успехи: где ошибки чаще, как меняется точность, прошлые беседы. */
let days = 0;
async function progressPage(sub) {
  const box = $("#progress"), tab = sub === "talks" ? "talks" : "stats"; fill(box, h("h1", {}, "Успехи"), seg("Что показать", [["stats", "Ошибки"], ["talks", "Беседы"]], tab, v => { history.replaceState(null, "", "#progress/" + v); progressPage(v).then(() => refocus(box, "Что показать")); }, "wide"));
  try { await (tab === "talks" ? talksTab : statsTab)(box); } catch (e) { box.append(h("p", {}, e.message)); }
}
async function statsTab(box) {
  const d = await api("api/stats?days=" + days), tile = (b, t) => h("div", {}, h("b", {}, b), h("span", {}, t)), avg = d.days.length ? Math.round(d.days.reduce((s, x) => s + x.score * x.n, 0) / d.days.reduce((s, x) => s + x.n, 0)) : null;
  box.append(seg("За сколько времени", [[7, "неделя"], [30, "месяц"], [0, "всё время"]], days, v => { days = +v; progressPage(); }, "chips"));
  if (!d.said) return box.append(h("p", "empty", days ? "За это время ты ничего не говорил вслух." : "Здесь будет видно, на каких словах и звуках ты ошибаешься. Поговори с репетитором или скажи вслух пару карточек."));
  box.append(h("div", "tiles", tile(avg, "средняя точность из 100"), tile(d.said, "слов сказано вслух"), tile(d.known, "разных слов")),
    d.days.length > 1 ? h("section", {}, h("h2", {}, "Точность по дням"), chart(d.days.map(x => ({ v: x.score, t: new Date(x.day).toLocaleDateString("ru", { day: "numeric", month: "long" }) + `, ${plural(x.n, "реплика", "реплики", "реплик")}` })))) : "",
    h("section", {}, h("h2", {}, "Слова, где ошибок больше"), d.words.length ? h("ol", "rank", d.words.slice(0, 20).map(w => h("li", {}, h("button", { onclick: () => takesSheet(w.text) }, h("b", { lang: target() }, w.text), h("span", {}, h("span", "meter errbar", h("i", { style: `width:${100 * w.bad / w.n}%` })), h("small", {}, `${w.bad} из ${w.n} · ${w.what}`)), ball(w.score))))) : h("p", {}, "Уверенных ошибок нет.")),
    d.sounds.length ? h("section", {}, h("h2", {}, "Трудные звуки"), h("ol", "rank", d.sounds.map(s => h("li", {}, h("div", {}, h("b", { lang: target() }, s.want), h("span", {}, h("span", "meter errbar", h("i", { style: `width:${100 * s.bad / s.n}%` })), h("small", {}, `${s.bad} из ${s.n}, чаще всего ` + (s.heard === "нет" ? "пропадает" : `звучит «${s.heard}»`) + (s.tip ? ` · ${s.tip}` : "")))))))) : "");
}
async function takesSheet(text) { const b = sheet(text, h("p", "wait", "Ищу записи…")); try { const z = await api("api/said?" + new URLSearchParams({ text })); fill(b, h("div", "row", ear(() => sayUrl(text), "Как надо"), h("button", { onclick: () => addSheet(text) }, "В словарик")), history_(z)); } catch (e) { fill(b, h("p", {}, e.message)); } }

/* ---------- беседы ---------- */
async function talksTab(box) {
  const z = await api("api/journal"); box.append(h("p", "dim", ME.site ? "Записи и тексты лежат на сервере сайта, видишь их только ты." : "Записи и тексты лежат только на этом компьютере."), z.length ? h("ol", "talks", z.map(t => h("li", {}, h("button", { onclick: () => diary(t) }, h("b", { lang: target() }, t.first ? `«${t.first}»` : "Только приветствие"), h("small", {}, [when(t.at), plural(t.n, "реплика", "реплики", "реплик"), t.modes.map(m => C.modes[m]?.[0] || m).join(", "), usd(t.usd || 0), t.marks ? `отметок: ${t.marks}` : ""].filter(Boolean).join(" · ")), ball(t.score))))) : h("p", "empty", S.log ? "Пока пусто. Поговори — и беседа появится здесь." : "Запись бесед выключена: разговор → «ещё»."),
    z.length ? h("div", "row small edit", h("button", { onclick: () => sure("Удалить весь журнал?", `Бесед: ${z.length}. Пропадут и записи голоса, и история слов этой папки. Вернуть их будет нельзя.`, "Удалить", () => api("api/journal", undefined, "DELETE")) }, "Удалить весь журнал")) : "");
}
async function diary(t) {
  let z; try { z = await api("api/journal/" + t.id); } catch (e) { return oops(e); }
  const src = x => "api/voice/" + x.id, rows = z.filter(x => x.result?.words).map(x => ({ r: x.result, src: src(x) })), wrong = mistakes(rows, 1), flag = (x, mark, b) => { const on = b.getAttribute("aria-pressed") !== "true"; api("api/mark/" + x.id, { mark, on, word: x.marks.find(q => q.mark === mark)?.word }).then(() => b.setAttribute("aria-pressed", on), oops); };
  sheet(when(t.at), wrong.length ? h("details", {}, h("summary", {}, `Что поправить: ${wrong.length}`), mistakeList(wrong)) : h("p", "dim", "Уверенных ошибок не было."), h("div", "diary", z.flatMap(x => {
    const m = k => x.marks.find(q => q.mark === k), btn = k => h("button", { class: "link", "aria-pressed": String(!!m(k)), onclick: e => flag(x, k, e.target) }, k + (m(k)?.word ? `: ${m(k).word}` : ""));
    return [x.heard && h("article", "me", x.result?.words ? marked(x.result, x.text, 1, src(x)) : h("p", "text", x.text), x.text !== x.heard && h("p", "raw", `Дословно: «${x.heard}»`), h("div", "end", x.wav && ear(src(x)), x.result?.score != null && h("span", "dim", `точность ${x.result.score}`), btn("пропустил ошибку"), btn("зря"))),
      x.said && h("article", "bot", h("p", { class: "text", lang: x.lang }, x.fix ? h("strong", {}, ...lit(x.said.slice(0, x.fix))) : "", ...lit(x.said.slice(x.fix || 0))), x.notes && h("p", "tr", x.notes), h("div", "end", h("button", { class: "link", onclick: () => turnSheet(x) }, `${num((x.ms["первый звук"] || 0) / 1000, 1)} с · ${usd(x.usd || 0)}`), btn("не то")))];
  })), h("div", "row small edit", h("button", { onclick: () => sure("Удалить беседу?", "Записи и текст исчезнут.", "Удалить", () => api("api/journal/" + t.id, undefined, "DELETE")) }, "Удалить эту беседу")));
}
const nameOf = (s, id) => C.stages[s].find(m => m.id === split(id)[0])?.name || id;
function turnSheet(x) { sheet("Об этой реплике", timeline(x, null), h("dl", "facts", h("dt", {}, "режим"), h("dd", {}, `${C.modes[x.mode][0]}, ${C.picks[x.pick].name}`), ...Object.entries(x.models).flatMap(([s, id]) => [h("dt", {}, { stt: "слова", guess: "догадка", talk: "собеседник", voice: "голос" }[s]), h("dd", {}, nameOf(s, id))]), h("dt", {}, "цена"), h("dd", {}, usd(x.usd || 0)))); }
