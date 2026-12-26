"use strict";
/* Модели, наборы «Дёшево / Средне / Лучшее», поставщики, проба голоса и общие помощники страниц. */
const split = id => (id || "").split("@"), TOKENS = ["talk", "guess"];
const S1 = { stt: "верно распознанные слова", guess: "возвращённые слова", talk: "оценка двух судей за живость беседы, из 10", voice: "разборчивость: слова, которые расслышало распознавание" };
const UM = { talk: "ум · АА", guess: "ум · АА", voice: "Elo · АА", stt: "ошибок · АА" };
const SETS = { cheap: "Дёшево", middle: "Средне", best: "Лучшее" };
const TRYOUT = {
  ru: "Да ладно! Ты правда три часа искал ключи, а они лежали в кармане?",
  uk: "Та невже! Ти справді три години шукав ключі, а вони лежали в кишені?",
  cs: "Ale nepovídej! Tys fakt tři hodiny hledal klíče a měl jsi je v kapse?",
  en: "No way! You really spent three hours looking for your keys, and they were in your pocket?",
  es: "¡Anda ya! ¿De verdad buscaste las llaves tres horas y las tenías en el bolsillo?"
};
let R = {};     // личный выбор вслепую: этап → модель → [побед, сравнений]

/* ---------- безопасные обёртки над art.js и шапка разделов ---------- */
const _FALLBACK_ICO = {
  globe: '<circle cx="12" cy="12" r="9.4"/><ellipse cx="12" cy="12" rx="4.3" ry="9.4"/><path d="M3 12h18"/>',
  down: '<path d="m6 9 6 6 6-6"/>', right: '<path d="M4 12h16m-7-7 7 7-7 7"/>',
  back: '<path d="M20 12H4m7 7-7-7 7-7"/>', next: '<path d="m9 5 7 7-7 7"/>',
  plus: '<path d="M4 12h16M12 4v16"/>', search: '<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
  play: '<path fill="currentColor" stroke="none" d="M6 4.7c0-1 .7-1.6 1.7-1l12 7.3a1.2 1.2 0 0 1 0 2l-12 7.3c-1 .6-1.7 0-1.7-1z"/>',
  check: '<path d="m4 12 5 5L20 6" stroke-width="2.6"/>',
  voice: '<path d="M3 10v4m4.5-7v10M12 3v18m4.5-14v10m4.5-7v4" stroke-width="2.5"/>',
  tune: '<path d="M3 7h4m6 0h8M3 17h8m6 0h4"/><circle cx="10" cy="7" r="3"/><circle cx="14" cy="17" r="3"/>',
  coins: '<ellipse cx="12" cy="6" rx="8.5" ry="3.3"/><path d="M3.5 6v12c0 4.4 17 4.4 17 0V6m-17 6c0 4.4 17 4.4 17 0"/>',
  layers: '<path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
  key: '<circle cx="16" cy="8" r="5.5"/><path d="M11 11 3 19v3h4v-3h3v-3h2l3-3"/>',
  user: '<circle cx="12" cy="8" r="4.5"/><path d="M3.5 21c1-8 16-8 17 0"/>',
  history: '<path d="M3 10a9 9 0 1 1 2 8m-2-8h5m-5 0V5m9 2v6l3 1"/>',
  eye: '<path d="M2 12Q12-3 22 12 12 27 2 12Z"/><circle cx="12" cy="12" r="3.2"/>',
  hidden: '<path d="M3 3l18 18M3 10l-1 2q5 8 13 7m-7-13q8-3 14 6l-2 3"/>',
  audio: '<path d="M3 9h4l5-5v16l-5-5H3zm13 0q3 3 0 6m3-9q6 6 0 12"/>',
  cards: '<rect x="7" y="5" width="13" height="16" rx="2.5"/><path d="M3 16V5a3 3 0 0 1 3-3h9m-4 8h5m-5 4h3"/>'
};
function _toNode(x) {
  if (!x) return "";
  if (x instanceof Node) return x;
  const t = document.createElement("template"); t.innerHTML = String(x).trim();
  return t.content.firstElementChild || "";
}
function ico(name, size = 22) {
  if (typeof icon === "function") { const r = icon(name, size); if (r) return _toNode(r); }
  const s = `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">${_FALLBACK_ICO[name] || _FALLBACK_ICO.right}</svg>`;
  return _toNode(s);
}
function art(name) { return typeof drawing === "function" ? _toNode(drawing(name)) : ""; }
function radioArt(state, opts) { return typeof radio === "function" ? _toNode(radio(state, opts)) : ""; }
function pairBtn() {
  const n = tint(native()), t = tint(target()), cap = s => s ? s[0].toUpperCase() + s.slice(1) : "";
  return h("button", { class: "pair", "aria-label": "Выбрать языки", onclick: () => typeof pairSheet === "function" && pairSheet() },
    ico("globe", 20), ...(native() === target() ? [h("b", {}, cap(t))] : [h("span", {}, cap(n)), ico("right", 16), h("b", {}, cap(t))]), ico("down", 16));
}
function pageHead(title, tone, artName, body, tools, back) {
  const left = back ? h("a", { class: "back-bar", href: back }, ico("back", 20), "Назад") : (typeof pairButton === "function" ? pairButton() : pairBtn());
  return h("header", "page-top " + tone, h("div", "page-wrap",
    h("div", "page-actions", left, tools || ""),
    h("div", "page-title", h("h1", {}, title), artName ? art(artName) : ""),
    body || ""));
}
function rowLink(iconName, title, sub, act, tone = "neutral", right) {
  const isHref = typeof act === "string", tag = isHref ? "a" : "button";
  return h(tag, isHref ? { class: "row-link", href: act } : { class: "row-link", onclick: act },
    iconName && h("span", "spot " + tone, ico(iconName, 22)),
    h("span", "stack", h("strong", {}, title), sub && h("small", {}, sub)),
    right ?? ico("next", 18));
}
function playBtn(urlOrFn, text = "", cls = "round", label = "Послушать") {
  return h("button", {
    class: cls, "aria-label": text || label,
    onclick: e => {
      e.stopPropagation(); const b = e.currentTarget; b.classList.add("playing");
      play(typeof urlOrFn === "function" ? urlOrFn() : urlOrFn).catch(oops).finally(() => b.classList.remove("playing"));
    }
  }, ico("play", cls === "round" ? 19 : 18), text);
}

/* ---------- расчёт выбранных моделей и цены часа ---------- */
function chosen(stage) {
  if (stage === "voice") return C.stages.voice.find(m => m.id === C.voices[target()][voice()].model);
  const [id, by] = split(S[stage]), z = C.stages[stage], sold = S.sold?.[stage];
  const m = z.find(m => m.id === id && !m.need) || (id && sold?.id === id && TOKENS.includes(stage) ? { id, name: sold.name, note: "твой выбор из всех моделей OpenRouter", score: {} } : null) || z.find(m => m.best) || z[0];
  return sold?.id === m.id && (by || !m.hour) ? { ...m, seller: by ? sold.by : null, hour: sold.hour, sec: sold.sec ?? m.sec } : m;
}
const voices = c => Object.entries(C.voices[c]).filter(([, v]) => !C.stages.voice.find(m => m.id === v.model).need);
const voice = (c = target()) => { const z = voices(c).length ? voices(c) : Object.entries(C.voices[c]); return (z.find(([k]) => k === S.voice) || z[0])[0]; };
const hourly = () => Object.keys(C.stages).reduce((s, k) => s + (chosen(k).hour || 0), 0);
function choose(stage, id, sold) {
  if (stage === "voice") { const k = Object.entries(C.voices[target()]).find(([, v]) => v.model === id); if (k && C.voices[target()][voice()].model !== id) set({ voice: k[0] }); return; }
  set({ [stage]: id, sold: { ...S.sold, [stage]: sold } });
}
function currentSet() {
  return Object.keys(SETS).find(k => Object.entries(C.sets[k]).every(([s, id]) => chosen(s).id === id && !(S[s] || "").includes("@"))) || null;
}
function setHourly(k) {
  return Object.entries(C.sets[k]).reduce((sum, [s, id]) => sum + (C.stages[s].find(m => m.id === id)?.hour || 0), 0);
}
function applySet(k) { for (const [s, id] of Object.entries(C.sets[k])) choose(s, id, null); }
function presetsBlock(onPick) {
  const cur = currentSet();
  return h("div", "mode-list", Object.entries(SETS).map(([k, name]) => {
    const on = cur === k, talkM = C.stages.talk.find(m => m.id === C.sets[k].talk), voiceM = C.stages.voice.find(m => m.id === C.sets[k].voice);
    return h("button", { class: "choice", "aria-pressed": String(on), onclick: () => { applySet(k); onPick?.(k); } },
      h("span", "stack", h("strong", {}, `${name} · ${usd(setHourly(k))}/ч`), h("small", {}, `${talkM?.name || ""} и ${voiceM?.name || ""}`)),
      h("span", "chosen", on ? ico("check", 16) : ""));
  }));
}
const source = () => C.aa && h("p", "dim", "«АА» — чужие оценки: ", h("a", { href: "https://artificialanalysis.ai", target: "_blank", rel: "noopener" }, "Artificial Analysis"), ` от ${C.aa.split("-").reverse().join(".")}. Остальное мерили сами.`);
const meter = (v, max, cls = "") => h("span", "errbar " + cls, h("i", { style: `width:${Math.max(2, Math.min(100, 100 * v / max))}%` }));

/* ---------- список моделей этапа ---------- */
// нет ключа OpenRouter — говорим один раз над списком; у моделей без него — чей ключ нужен
const keyRow = ms => !ME.keys?.OPENROUTER_API_KEY && ms.some(m => m.need) && keyAsk("Нужен ключ OpenRouter");
const needs = m => m.need && !m.need.includes("OpenRouter") && h("p", "need", m.need + ".");
function modelList(stage, changed = () => {}, ask = true) {
  const box = h("div", "models"), c = target();
  const paint = () => {
    const ms = [...C.stages[stage]], now = chosen(stage); if (!ms.some(m => m.id === now.id)) ms.unshift(now);
    const top = Math.max(...ms.map(m => m.hour || 0), .001), slow = Math.max(...ms.map(m => m.sec || 0), .1), ten = stage === "talk", name = "m" + stage;
    const cell = (t, v, bar) => v != null && h("div", {}, h("small", {}, t), h("b", {}, v), bar);
    const aa = m => m.aa == null ? null : stage === "stt" ? num(100 * m.aa, 1) + "%" : m.aa;
    fill(box, h("fieldset", {}, h("legend", "sr", "Модель"), ms.map(m0 => {
      const on = m0.id === now.id, m = on ? now : m0, p = m.score?.[c], my = R[stage]?.[m.id];
      return h("div", "model" + (on ? " on" : "") + (m.need ? " off" : ""),
        h("label", {}, h("input", { type: "radio", name, checked: on, disabled: !!m.need, onchange: () => { choose(stage, m.id, null); paint(); changed(); } }),
          h("span", {}, h("b", {}, m.name), m.best && h("em", {}, "советуем"), h("small", {}, m.note + (my ? `; вслепую ты выбрал её ${my[0]} из ${my[1]}` : "")))),
        needs(m),
        h("div", "facts3", cell("час", money(m.hour), meter(m.hour || 0, top)), cell("ждать", m.sec == null ? "—" : num(m.sec, 1) + " с", m.sec != null && meter(m.sec, slow)),
          cell(ten ? "судьи" : "сила", p == null ? "—" : num(p) + (ten ? "" : "%"), p != null && meter(p, ten ? 10 : 100, "up")),
          stage === "voice" && m.alive != null && cell("живость", m.alive + "%", meter(m.alive, 100, "up")),
          cell(UM[stage], aa(m), stage !== "stt" && m.aa != null && meter(m.aa, stage === "voice" ? 1400 : 60, "up"))),
        on && TOKENS.includes(stage) && h("button", { class: "seller", onclick: () => sellerSheet(stage, m, () => { paint(); changed(); }) },
          h("span", "stack", h("small", {}, "поставщик"), h("b", {}, m.seller || "самый быстрый из недорогих")), h("i", {}, "сменить")));
    })), TOKENS.includes(stage) && market(stage, () => { paint(); changed(); }));
  };
  paint();
  return h("div", {}, h("p", "dim", `Час — цена шага за час разговора (${C.hour.turns} реплик). Ждать — до ${stage === "voice" ? "первого звука" : stage === "talk" ? "первого предложения" : "ответа"}. ${stage === "talk" ? "Судьи" : "Сила"} — ${S1[stage]}, язык: ${C.langs[c].name}.`), ask && keyRow(C.stages[stage]) || "", box, source());
}

async function sellerSheet(stage, m, done) {
  const b = sheet("Кто отдаёт " + m.name, h("p", "wait", "Спрашиваю цены у OpenRouter…")); let z;
  try { z = await api(at("api/sellers", { stage, model: m.id })); } catch (e) { fill(b, h("p", {}, e.message)); return; }
  const by = split(S[stage])[1] || "", per = x => x == null ? "—" : num(x * 1e6, x * 1e6 < 1 ? 3 : 2);
  const fast = Math.min(...z.map(e => e.sec || 99)), cheap = Math.min(...z.map(e => e.hour));
  const pick = e => { choose(stage, e ? m.id + "@" + e.tag : m.id, e || !C.stages[stage].some(x => x.id === m.id) ? { id: m.id, name: m.name, by: e?.name, hour: e?.hour ?? m.hour, sec: e?.sec ?? null } : null); done(); history.back(); };
  fill(b, h("p", {}, "Одну и ту же модель продают разные компании. Смотри на цену часа: в ней учтены вход, выход и повторное чтение из кэша."),
    h("fieldset", "sellers", h("legend", "sr", "Поставщик"),
      h("label", {}, h("input", { type: "radio", name: "seller", checked: !by, onchange: () => pick(null) }),
        h("span", {}, h("b", {}, "Самый быстрый"), h("small", {}, "OpenRouter выбирает сам, не дороже потолка; запасные есть всегда"))),
      z.map(e => h("label", {}, h("input", { type: "radio", name: "seller", checked: by === e.tag, onchange: () => pick(e) }),
        h("span", {}, h("b", {}, e.name), e.quant && e.quant !== "unknown" && h("em", { title: "Сжатие модели" }, e.quant),
          e.sec === fast && h("em", "tag", "быстрее всех"), e.hour === cheap && z.some(x => x.hour > cheap) && h("em", "tag", "дешевле всех"),
          h("small", {}, `вход ${per(e.inp)}, кэш ${per(e.cache)}, выход ${per(e.out)} $ за млн токенов`)),
        h("div", "nums", h("b", {}, money(e.hour), h("small", {}, " /ч")), h("span", {}, e.sec ? num(e.sec, 1) + " с" : "—"),
          h("span", { class: e.up != null && e.up < 97 ? "badtext" : "" }, e.up == null ? "" : num(e.up, e.up < 99.95 ? 1 : 0) + "%"))))),
    h("p", "dim", "Выбранный вручную поставщик работает без запасного: если упадёт, ответит запасная модель."));
}

function market(stage, done) {     // любая модель OpenRouter
  const out = h("ul", "found"), i = h("input", { type: "search", placeholder: "Например, qwen или gemini", "aria-label": "Найти модель", oninput: () => find() }); let z;
  const find = () => {
    const q = i.value.toLowerCase().trim();
    fill(out, ...(!q || !z ? [] : z.filter(m => q.split(/\s+/).every(w => (m.id + m.name).toLowerCase().includes(w))).sort((a, b) => a.hour - b.hour).slice(0, 12)
      .map(m => h("li", {}, h("button", { onclick: () => { const own = C.stages[stage].find(x => x.id === m.id); if (own?.need) return; choose(stage, m.id, own ? null : { id: m.id, name: m.name, hour: m.hour }); done(); } },
        h("span", "stack", h("strong", {}, m.name), h("small", {}, m.id)), h("span", "dim", money(m.hour) + "/ч"))))));
  };
  return h("details", { ontoggle: async e => { if (e.target.open && !z) { try { z = await api("api/market"); find(); } catch (x) { oops(x); } } } },
    h("summary", {}, "Взять любую другую с OpenRouter"), h("p", "dim", "Наших проверок у них нет: может отвечать дольше или путаться в языке."), i, out);
}

/* ---------- голос: послушать до выбора ---------- */
function voiceList(changed = () => {}, ask = true) {
  const c = target(), F = [TRYOUT[c], ...C.langs[c].phrases.slice(0, 3)];
  const i = h("textarea", { class: "big", rows: 2, lang: c, "aria-label": "Фраза для пробы", spellcheck: "false" }, F[0]);
  const box = h("div", "voices"), by = {};
  for (const [k, v] of Object.entries(C.voices[c])) (by[v.model] ??= []).push([k, v]);
  const paint = () => fill(box, ...C.stages.voice.filter(m => by[m.id]).map(m =>
    h("section", m.need ? "off" : "",
      h("h3", {}, m.name, m.best && h("em", {}, "советуем")),
      h("p", "dim", [money(m.hour) + " в час", m.sec != null && `первый звук ${num(m.sec, 1)} с`, m.alive != null && `живее ElevenLabs в ${m.alive}%`, m.aa && `Elo ${m.aa}`].filter(Boolean).join(" · ")),
      h("p", {}, m.note + "."), needs(m),
      h("div", "who", by[m.id].map(([k, v]) => h("div", "one" + (k === voice() ? " on" : ""),
        !m.need && playBtn(() => sayUrl(i.value.slice(0, 200), { voice: k }), "", "round", "Послушать " + v.name),
        h("button", { disabled: !!m.need, "aria-pressed": String(k === voice()), onclick: () => { set({ voice: k }); paint(); changed(); } },
          h("b", {}, v.name), h("small", {}, v.sex === "ж" ? "женский" : "мужской"))))))));
  paint();
  return h("div", {}, h("p", {}, "Нажми на воспроизведение, чтобы послушать, и на имя, чтобы выбрать."), i,
    h("div", "row small", F.map((f, n) => h("button", { class: "chip-btn", onclick: () => { i.value = f; } }, ["Живая", "Простая", "Трудная", "Длинная"][n]))),
    ask && keyRow(C.stages.voice) || "", box, h("p", "dim", "Живость мерили вслепую; Elo — сравнения людей на Artificial Analysis."), source());
}
