"use strict";
/* Модели: что выбрано, список с ценой и скоростью, поставщики, проба голоса. */
const split = id => (id || "").split("@"), TOKENS = ["talk", "guess"];
const S1 = { stt: "верно распознанные слова", guess: "возвращённые слова", talk: "оценка двух судей за живость беседы, из 10", voice: "разборчивость: слова, которые расслышало распознавание" };
const UM = { talk: "ум · АА", guess: "ум · АА", voice: "Elo · АА", stt: "ошибок · АА" };
function chosen(stage) {     // выбранная модель вместе с поставщиком
  if (stage === "voice") return C.stages.voice.find(m => m.id === C.voices[target()][voice()].model);
  const [id, by] = split(S[stage]), z = C.stages[stage], sold = S.sold?.[stage], m = z.find(m => m.id === id && !m.need) || (id && sold?.id === id && TOKENS.includes(stage) ? { id, name: sold.name, note: "твой выбор из всех моделей OpenRouter", score: {} } : null) || z.find(m => m.best) || z[0];
  return sold?.id === m.id && (by || !m.hour) ? { ...m, seller: by ? sold.by : null, hour: sold.hour, sec: sold.sec ?? m.sec } : m;
}
const voices = c => Object.entries(C.voices[c]).filter(([, v]) => !C.stages.voice.find(m => m.id === v.model).need), voice = (c = target()) => { const z = voices(c).length ? voices(c) : Object.entries(C.voices[c]); return (z.find(([k]) => k === S.voice) || z[0])[0]; };
const hourly = () => Object.keys(C.stages).reduce((s, k) => s + (chosen(k).hour || 0), 0);
function choose(stage, id, sold) {
  if (stage === "voice") { const k = Object.entries(C.voices[target()]).find(([, v]) => v.model === id); if (k && C.voices[target()][voice()].model !== id) set({ voice: k[0] }); return; }
  set({ [stage]: id, sold: { ...S.sold, [stage]: sold } });
}
const source = () => C.aa && h("p", "dim", "«АА» — чужие оценки: ", h("a", { href: "https://artificialanalysis.ai", target: "_blank", rel: "noopener" }, "Artificial Analysis"), ` от ${C.aa.split("-").reverse().join(".")}. Остальное мерили сами.`);
const meter = (v, max, cls = "") => h("span", "meter " + cls, h("i", { style: `width:${Math.max(2, Math.min(100, 100 * v / max))}%` }));

/* ---------- список моделей этапа ---------- */
function modelList(stage, changed = () => {}) {
  const box = h("div", "models"), c = target(), paint = () => {
    const ms = [...C.stages[stage]], now = chosen(stage); if (!ms.some(m => m.id === now.id)) ms.unshift(now); const top = Math.max(...ms.map(m => m.hour || 0)), slow = Math.max(...ms.map(m => m.sec || 0)), ten = stage === "talk", name = "m" + stage;
    const cell = (t, v, bar) => v != null && h("div", {}, h("small", {}, t), h("b", {}, v), bar), aa = m => m.aa == null ? null : stage === "stt" ? num(100 * m.aa, 1) + "%" : m.aa;
    fill(box, h("fieldset", {}, h("legend", "sr", "Модель"), ms.map(m0 => {
      const on = m0.id === now.id, m = on ? now : m0, p = m.score?.[c], my = R[stage]?.[m.id];
      return h("div", "model" + (on ? " on" : "") + (m.need ? " off" : ""), h("label", {}, h("input", { type: "radio", name, checked: on, disabled: !!m.need, onchange: () => { choose(stage, m.id, null); paint(); changed(); } }), h("span", {}, h("b", {}, m.name), m.best && h("em", {}, "советуем"), h("small", {}, m.note + (my ? `; вслепую ты выбрал её ${my[0]} из ${my[1]}` : "")))), m.need && h("p", "need", "Выключена: " + m.need + "."),
        h("div", "facts3", cell("час", money(m.hour), meter(m.hour || 0, top)), cell("ждать", m.sec == null ? "—" : num(m.sec, 1) + " с", m.sec != null && meter(m.sec, slow)), cell(ten ? "судьи" : "сила", p == null ? "—" : num(p) + (ten ? "" : "%"), p != null && meter(p, ten ? 10 : 100, "up")), stage === "voice" && m.alive != null && cell("живость у нас", m.alive + "%", meter(m.alive, 100, "up")), cell(UM[stage], aa(m), stage !== "stt" && m.aa != null && meter(m.aa, stage === "voice" ? 1400 : 60, "up"))),
        on && TOKENS.includes(stage) && h("button", { class: "seller", onclick: () => sellerSheet(stage, m, () => { paint(); changed(); }) }, h("small", {}, "поставщик"), h("b", {}, m.seller || "самый быстрый из тех, кто не дороже"), h("i", {}, "сменить")));
    })), TOKENS.includes(stage) && market(stage, () => { paint(); changed(); }));
  };
  paint(); return h("div", {}, h("p", "dim", `Час — цена этого шага за час разговора (${C.hour.turns} твоих реплик). Ждать — до ${stage === "voice" ? "первого звука" : stage === "talk" ? "первого предложения" : "ответа"}. ${stage === "talk" ? "Судьи" : "Сила"} — ${S1[stage]}, язык: ${C.langs[c].name}.`), box, source());
}
async function sellerSheet(stage, m, done) {
  const b = sheet("Кто отдаёт " + m.name, h("p", "wait", "Спрашиваю цены у OpenRouter…")); let z; try { z = await api(at("api/sellers", { stage, model: m.id })); } catch (e) { fill(b, h("p", {}, e.message)); return; }
  const by = split(S[stage])[1] || "", per = x => x == null ? "—" : num(x * 1e6, x * 1e6 < 1 ? 3 : 2), fast = Math.min(...z.map(e => e.sec || 99)), cheap = Math.min(...z.map(e => e.hour)), pick = e => { choose(stage, e ? m.id + "@" + e.tag : m.id, e || !C.stages[stage].some(x => x.id === m.id) ? { id: m.id, name: m.name, by: e?.name, hour: e?.hour ?? m.hour, sec: e?.sec ?? null } : null); done(); history.back(); };
  fill(b, h("p", {}, "Одну и ту же модель продают разные компании. Смотри на цену часа: в ней уже учтено, что мы много читаем, мало пишем и что повторное чтение из кеша дешевле."), h("fieldset", "sellers", h("legend", "sr", "Поставщик"),
    h("label", {}, h("input", { type: "radio", name: "seller", checked: !by, onchange: () => pick(null) }), h("span", {}, h("b", {}, "Самый быстрый"), h("small", {}, "OpenRouter выбирает сам, но не дороже нашего потолка; запасные есть всегда"))),
    z.map(e => h("label", {}, h("input", { type: "radio", name: "seller", checked: by === e.tag, onchange: () => pick(e) }), h("span", {}, h("b", {}, e.name), e.quant && e.quant !== "unknown" && h("em", { title: "Насколько сжата модель: fp4 — сильнее, fp8 и выше — почти без потерь" }, e.quant), e.sec === fast && h("em", "tag", "быстрее всех"), e.hour === cheap && z.some(x => x.hour > cheap) && h("em", "tag", "дешевле всех"),
      h("small", {}, `вход ${per(e.inp)}, из кеша ${per(e.cache)}, выход ${per(e.out)} $ за миллион токенов`)), h("div", "nums", h("b", {}, money(e.hour), h("small", {}, " в час")), h("span", {}, e.sec ? num(e.sec, 1) + " с" : "—"), h("span", { class: e.up != null && e.up < 97 ? "badtext" : "" }, e.up == null ? "" : "работает " + num(e.up, e.up < 99.95 ? 1 : 0) + "%"))))),
    h("p", "dim", "Секунды — сколько обычно ждать первого слова за последние полчаса, по данным OpenRouter. Выбранный поставщик работает без запасного: упадёт он — ответит запасная модель, и мы об этом скажем."));
}
function market(stage, done) {     // любая модель OpenRouter
  const out = h("ul", "found"), i = h("input", { type: "search", placeholder: "Например, qwen или gemini", "aria-label": "Найти модель", oninput: () => find() }); let z;
  const find = () => { const q = i.value.toLowerCase().trim(); fill(out, ...(!q || !z ? [] : z.filter(m => q.split(/\s+/).every(w => (m.id + m.name).toLowerCase().includes(w))).sort((a, b) => a.hour - b.hour).slice(0, 12).map(m => h("li", {}, h("button", { onclick: () => { const own = C.stages[stage].find(x => x.id === m.id); if (own?.need) return; choose(stage, m.id, own ? null : { id: m.id, name: m.name, hour: m.hour }); done(); } }, h("b", {}, m.name), h("small", {}, m.id), h("em", {}, money(m.hour) + " в час")))))); };
  return h("details", { ontoggle: async e => { if (e.target.open && !z) { try { z = await api("api/market"); find(); } catch (x) { oops(x); } } } }, h("summary", {}, "Взять любую другую с OpenRouter"), h("p", "dim", "Наших проверок у них нет: может отвечать дольше или путаться в языке."), i, out);
}

/* ---------- голос: послушать до выбора ---------- */
function voiceList(changed = () => {}) {
  const c = target(), F = [TRYOUT[c], ...C.langs[c].phrases.slice(0, 3)], i = h("textarea", { class: "big", rows: 2, lang: c, "aria-label": "Фраза для пробы", spellcheck: "false" }, F[0]), box = h("div", "voices"), by = {};
  for (const [k, v] of Object.entries(C.voices[c])) (by[v.model] ??= []).push([k, v]);
  const paint = () => fill(box, ...C.stages.voice.filter(m => by[m.id]).map(m => h("section", m.need ? "off" : "", h("h3", {}, m.name, m.best && h("em", {}, "советуем")), h("p", "dim", [money(m.hour) + " в час", m.sec != null && `первый звук через ${num(m.sec, 1)} с`, m.alive != null && `живее ElevenLabs в ${m.alive}% сравнений`, m.aa && `Elo ${m.aa}`].filter(Boolean).join(" · ")), h("p", {}, m.note + "."), m.need && h("p", "need", "Выключен: " + m.need + "."),
    h("div", "who", by[m.id].map(([k, v]) => h("div", "one" + (k === voice() ? " on" : ""), !m.need && ear(() => sayUrl(i.value.slice(0, 200), { voice: k })), h("button", { disabled: !!m.need, "aria-pressed": k === voice(), onclick: () => { set({ voice: k }); paint(); changed(); } }, v.name, h("small", {}, v.sex === "ж" ? "женский" : "мужской"))))))));
  paint(); return h("div", {}, h("p", {}, "Нажми на динамик, чтобы послушать, и на имя, чтобы выбрать. Фразу можно вписать свою."), i, h("div", "row small", F.map((f, n) => h("button", { onclick: () => { i.value = f; } }, ["Живая", "Простая", "Трудная", "Длинная"][n]))), box, h("p", "dim", "Живость мерили вслепую: другая модель слушала одну фразу в двух озвучках и выбирала, где говорит человек. Она машина, последнее слово за твоими ушами. Elo — слепые сравнения людей на Artificial Analysis, по-английски."), source());
}
const TRYOUT = { ru: "Да ладно! Ты правда три часа искал ключи, а они лежали в кармане?", uk: "Та невже! Ти справді три години шукав ключі, а вони лежали в кишені?", cs: "Ale nepovídej! Tys fakt tři hodiny hledal klíče a měl jsi je v kapse?", en: "No way! You really spent three hours looking for your keys, and they were in your pocket?", es: "¡Anda ya! ¿De verdad buscaste las llaves tres horas y las tenías en el bolsillo?" };
let R = {};     // личный выбор вслепую: этап → модель → [побед, сравнений]
