"use strict";
/* Словарик: слова и фразы, карточка с картинкой и всеми прошлыми произнесениями, повторение. */
let W = [];
const pic = (a, cls = "") => a.image ? h("img", { class: "pic " + cls, src: "api/picture/" + a.image.file, alt: "", loading: "lazy" }) : h("span", { class: "pic none " + cls, "aria-hidden": "true" });
async function wordsPage(id) {
  const box = $("#words"); try { W = await api("api/words"); } catch (e) { fill(box, h("p", {}, e.message)); return; }
  const ready = W.filter(w => w.ready), i = h("input", { placeholder: "Слово или фраза", "aria-label": "Добавить слово или фразу", lang: target(), maxlength: 200 }), list = h("ul", "words"), find = h("input", { type: "search", placeholder: "Найти", "aria-label": "Найти в словарике", oninput: () => show() }); let by = "new";
  const show = () => { const q = find.value.toLowerCase(), z = W.filter(w => !q || (w.text + " " + (w.about.translation || "")).toLowerCase().includes(q)); if (by === "bad") z.sort((a, b) => (a.last ?? 101) - (b.last ?? 101)); if (by === "abc") z.sort((a, b) => a.text.localeCompare(b.text)); fill(list, ...z.map(w => h("li", {}, h("button", { onclick: () => cardSheet(w.id) }, pic(w.about, "small"), h("span", {}, h("b", { lang: target() }, w.text), h("small", {}, w.about.translation || "перевода ещё нет")), h("span", "side", ball(w.last), h("small", {}, w.said ? `сказано ${plural(w.said, "раз", "раза", "раз")}` : "вслух не звучало")))))); if (!z.length) list.append(h("li", "dim", "Ничего не нашлось.")); };
  const f = h("form", { class: "add", onsubmit: async e => { e.preventDefault(); const t = i.value.trim(); if (!t) return; const b = f.querySelector("button"); await busy(b, async () => { const w = await api("api/words", { text: t }); i.value = ""; await wordsPage(); cardSheet(w.id, w); }); } }, i, h("button", { class: "main" }, "Добавить"));
  fill(box, h("h1", {}, "Слова"), f, h("p", "dim", "Перевод, транскрипция и пример подберутся сами. В разговоре можно нажать на любое слово и сохранить его."),
    ready.length ? h("button", { class: "review", onclick: () => review(ready) }, h("b", {}, "Повторить"), h("span", {}, plural(ready.length, "карточка", "карточки", "карточек"))) : W.length ? h("p", {}, "На сегодня всё повторено.") : h("p", "empty", "Пока пусто. Добавь первое слово — то, на котором спотыкаешься."),
    ...(W.length ? [h("div", "tools", W.length > 6 && find, seg("Порядок", [["new", "новые"], ["bad", "трудные"], ["abc", "по алфавиту"]], by, v => { by = v; show(); }, "chips")), list] : [])); if (W.length) show();
  if (id) cardSheet(+id);
}
function addSheet(text = "", context = "", lang) {     // нажали на слово в разговоре
  text = text.replace(/\u0301/g, ""); context = context.replace(/\u0301/g, ""); const old = lang && lang !== target(), i = h("input", { value: text, lang: target(), "aria-label": "Слово или фраза", maxlength: 200, oninput: () => { b.disabled = !i.value.trim(); } }), out = h("div"), b = h("button", { class: "main", disabled: !text, onclick: () => busy(b, async () => { const w = await api("api/words", { text: i.value, context }); fill(out, brief(w)); b.hidden = true; }) }, "В словарик");
  const s = sheet(text ? "Это слово" : "Новое слово", h("div", "add", i), h("div", "row", b, text && ear(() => sayUrl(i.value), "Послушать"), context && context.trim().split(/\s+/).length < 16 && context.trim() !== text && h("button", { onclick: () => { i.value = context.trim(); b.disabled = false; } }, "Взять всю фразу")), old && h("p", "dim", `Слово попадёт в открытую папку: ${tint(target())}.`), out);
  if (!text) i.focus(); else api("api/said?" + new URLSearchParams({ text })).then(z => { if (z.length) out.append(h("p", "dim", `Ты говорил это вслух ${plural(z.length, "раз", "раза", "раз")}, последняя точность — `, ball(z.at(-1).score))); }).catch(() => {}); return s;
}
const brief = w => h("div", "brief", h("p", {}, h("b", { lang: target() }, w.text), " ", w.about.ipa && h("span", "ipa", `[${w.about.ipa}]`)), h("p", {}, w.about.translation || w.trouble || ""), w.about.example && h("p", { class: "ex", lang: target() }, w.about.example), h("div", "row small", h("button", { onclick: () => { history.back(); setTimeout(() => cardSheet(w.id), 80); } }, "Открыть карточку")));

/* ---------- карточка ---------- */
async function cardSheet(id, seed) {
  let w = seed; const b = sheet(w?.text || "Карточка"), load = async () => { w = await api("api/words/" + id); paint(); }; b.closest("dialog").addEventListener("gone", () => { if (!$("#words").hidden && !sheets.length) wordsPage(); });
  const save = d => api("api/words/" + id, d).then(load), paint = () => {
    const a = w.about, st = h("p", { class: "status", role: "status" }), res = h("div"); b.closest("dialog").querySelector("h2").textContent = w.text;
    fill(b, h("div", "card", h("button", { class: "picbox", "aria-label": "Выбрать картинку", onclick: () => pictureSheet(w, load) }, pic(a, "big"), h("small", {}, a.image ? "сменить" : "выбрать картинку")), h("div", {}, h("p", { class: "word", lang: target() }, w.text), a.ipa && h("p", "ipa", `[${a.ipa}]`), h("div", "row", ear(() => sayUrl(w.text), "Послушать"), ear(() => sayUrl(w.text, { rate: -2 }), "Медленно")), !a.same && h("p", "tr2", a.translation))),
      a.example && h("div", "ex", ear(() => sayUrl(a.example)), h("p", { lang: target() }, a.example), a.example_translation && !a.same && h("p", "dim", a.example_translation)), a.note && h("p", "note2", a.note), w.trouble && h("p", "trouble", w.trouble),
      h("div", "row", micButton("Сказать вслух", async blob => { const r = await api("api/assess?" + new URLSearchParams({ text: w.text, card: 1 }), blob); if (!r.words.length) { st.textContent = "В записи не слышно речи."; return; } await load(); fill($(".card ~ .said"), ...verdictOf(r)); }, st)), st, h("div", "said"),
      history_(w.history || []), h("div", "row small edit", h("button", { onclick: () => editSheet(w, save) }, "Изменить"), h("button", { onclick: e => busy(e.target, () => save({ fill: 1 })) }, "Подобрать заново"), h("button", { onclick: () => sure("Удалить карточку?", `«${w.text}» исчезнет из словарика. Записи голоса останутся в журнале.`, "Удалить", () => api("api/words/" + id, undefined, "DELETE")) }, "Удалить")));
  };
  if (w) paint(); try { await load(); } catch (e) { fill(b, h("p", {}, e.message)); }
}
const verdictOf = r => [h("div", "row between", h("div", "wordsrow", r.words.map((x, n) => h("button", { class: "word " + x.verdict, onclick: () => wordSheet(r, n, 3) }, h("b", { lang: r.lang }, x.text), phones(x, r.lang)))), h("b", "huge " + grade(r.score), r.score)), ...r.issues.filter(q => q.level < 3).slice(0, 3).map(q => fact(r, q))];
function history_(z) {     // все разы, когда это слово звучало: график точности и записи, свежие сверху
  if (!z.length) return h("p", "dim", "Здесь появятся все твои произнесения: из разговоров и отсюда.");
  const all = [...z].reverse(), list = h("ol", "takes"), row = t => h("li", {}, t.wav ? ear(() => at(`api/voice/${t.turn}`, { from: t.start, to: t.stop })) : h("span"), h("span", {}, when(t.at), t.text && t.text.toLowerCase() !== z[0].text?.toLowerCase() && h("small", { lang: target() }, " " + t.text), t.wrong?.length ? h("small", "wrong", t.wrong.join("; ")) : ""), ball(t.score)); let n = 6; const show = () => fill(list, ...all.slice(0, n).map(row), all.length > n ? h("li", {}, h("button", { class: "link", onclick: () => { n += 30; show(); } }, `Показать ещё ${all.length - n}`)) : ""); show();
  return h("section", "history", h("h3", {}, "Как ты это говорил"), z.length > 1 && chart(z.map(t => ({ v: t.score, t: when(t.at) }))), list);
}
function chart(z) {     // точность по времени: линия 0–100, подпись у точки под пальцем
  const w = 300, H = 84, x = i => z.length < 2 ? w / 2 : 8 + i * (w - 16) / (z.length - 1), y = v => 8 + (H - 16) * (1 - v / 100), S_ = "http://www.w3.org/2000/svg", s = document.createElementNS(S_, "svg"), el = (t, a) => { const e = document.createElementNS(S_, t); for (const k in a) e.setAttribute(k, a[k]); s.append(e); return e; }; s.setAttribute("viewBox", `0 0 ${w} ${H}`); s.setAttribute("role", "img"); s.setAttribute("aria-label", "Точность: " + z.map(p => p.v).join(", "));
  for (const v of [50, 100]) el("line", { x1: 0, x2: w, y1: y(v), y2: y(v), class: "grid" }); el("path", { d: "M" + z.map((p, i) => `${x(i)} ${y(p.v)}`).join("L"), class: "line" }); const dot = el("circle", { r: 4.5, class: "dot" }), cap = h("p", "cap"), at_ = i => { dot.setAttribute("cx", x(i)); dot.setAttribute("cy", y(z[i].v)); fill(cap, h("b", {}, z[i].v), " " + z[i].t); }; at_(z.length - 1);
  s.onpointermove = s.onpointerdown = e => { const r = s.getBoundingClientRect(); at_(Math.max(0, Math.min(z.length - 1, Math.round(((e.clientX - r.left) / r.width * w - 8) / (w - 16) * (z.length - 1))))); }; s.onpointerleave = () => at_(z.length - 1); return h("div", "chart", s, cap);
}
function editSheet(w, save) {
  const F = [["translation", "Перевод"], ["example", "Пример"], ["example_translation", "Перевод примера"], ["note", "Заметка"]], i = Object.fromEntries(F.map(([k, t]) => [k, h("textarea", { rows: 2, "aria-label": t, value: w.about[k] || "" })]));
  sheet("Изменить карточку", F.map(([k, t]) => h("label", "field", h("span", {}, t), i[k])), h("div", "row", h("button", { class: "main", onclick: e => busy(e.target, async () => { await save(Object.fromEntries(F.map(([k]) => [k, i[k].value.trim()]))); history.back(); }) }, "Сохранить")));
}
async function pictureSheet(w, done) {
  const q = h("input", { type: "search", "aria-label": "Что искать, лучше по-английски" }), grid = h("div", "gallery"), take = async p => { try { await api("api/words/" + w.id, { picture: p }); await done(); history.back(); } catch (e) { oops(e); } };
  const find = async s => { fill(grid, h("p", "wait", "Ищу картинки…")); try { const d = await api(`api/words/${w.id}/pictures` + (s ? "?q=" + encodeURIComponent(s) : "")); q.value = d.query; fill(grid, ...(d.found.length ? d.found.map(p => h("button", { title: `${p.by}, ${p.license}`, onclick: e => { e.currentTarget.classList.add("busy"); take(p); } }, h("img", { src: p.thumb, alt: p.by, loading: "lazy", referrerpolicy: "no-referrer", onerror: e => e.target.closest("button").remove() }), h("small", {}, p.license))) : [h("p", {}, "Ничего не нашлось. Попробуй другое слово или загрузи своё.")])); } catch (e) { fill(grid, h("p", {}, e.message)); } };
  const file = h("input", { type: "file", accept: "image/*", class: "sr", onchange: async e => { const f = e.target.files[0]; if (!f) return; try { const m = await createImageBitmap(f), k = Math.min(1, 640 / Math.max(m.width, m.height)), c = h("canvas", { width: Math.round(m.width * k), height: Math.round(m.height * k) }); c.getContext("2d").drawImage(m, 0, 0, c.width, c.height); await api(`api/words/${w.id}/upload`, await new Promise(r => c.toBlob(r, "image/jpeg", .85))); await done(); history.back(); } catch (x) { oops(x); } } });
  sheet("Картинка для «" + w.text + "»", h("form", { class: "add", onsubmit: e => { e.preventDefault(); find(q.value); } }, q, h("button", { class: "main" }, "Искать")), grid, h("div", "row", h("label", "file", file, h("span", {}, "Своя картинка")), w.about.image && h("button", { onclick: () => take(null) }, "Убрать картинку")), h("p", "dim", "Картинки свободные: ARASAAC, Openverse, Wikimedia Commons, а с ключами в настройках — ещё Pixabay и Pexels. Автор и лицензия сохраняются с карточкой." + (w.about.image ? ` Сейчас: ${w.about.image.by || "своя"}${w.about.image.license ? ", " + w.about.image.license : ""}.` : ""))); find();
}

/* ---------- повторение: вспомни и скажи вслух ---------- */
function review(z) {
  const all = [...z], b = sheet("Повторение"), done = { n: 0, ok: 0 }; b.classList.add("review-body");
  const next = () => {
    if (!z.length) { fill(b, h("div", "finish", h("p", "huge good", done.ok + " из " + done.n), h("p", {}, "вспомнил с первого раза."), h("button", { class: "main", onclick: () => closeAll(wordsPage) }, "Готово"))); return; }
    const w = z.shift(), a = w.about, st = h("p", { class: "status", role: "status" }), back = h("div", "back"), front = h("div", "front", pic(a, "big"), a.same ? h("p", { class: "word", lang: target() }, w.text) : h("p", "word plain", a.translation || w.text), h("p", "dim", a.same ? "Прочитай вслух." : "Как это сказать?"));
    const after = ["10 минут", ...[1, 3, 7, 16, 35, 90, 180].map(d => plural(d, "день", "дня", "дней"))], step = k => k === 0 ? 0 : k === 1 ? Math.max(1, w.step) : Math.min(7, w.step + 1), reveal = r => {
      ask.hidden = true; fill(back, !a.same ? h("p", { class: "word", lang: target() }, w.text) : "", a.ipa ? h("p", "ipa", `[${a.ipa}]`) : "", h("div", "row", ear(() => sayUrl(w.text), "Послушать")), ...(r ? verdictOf(r) : []), a.example ? h("p", { class: "ex", lang: target() }, a.example) : "",
        h("div", "know", [["Не помню", 0], ["С трудом", 1], ["Помню", 2]].map(([t, k]) => h("button", { class: "k" + k, onclick: async () => { try { await api("api/words/" + w.id, { know: k }); done.n++; done.ok += k > 0; if (!k && all.includes(w)) { z.push({ ...w, step: 0 }); } next(); } catch (e) { oops(e); } } }, t, h("small", {}, after[step(k)])))));
      if (!r) play(sayUrl(w.text)).catch(() => {}); };
    const ask = h("div", "row center", micButton("Сказать", async blob => { const r = await api("api/assess?" + new URLSearchParams({ text: w.text, card: 1 }), blob); if (!r.words.length) { st.textContent = "В записи не слышно речи."; return; } reveal(r); }, st), h("button", { onclick: () => reveal() }, "Показать"));
    fill(b, h("p", "dim", `Осталось: ${z.length + 1}`), front, ask, st, back);
  };
  next();
}
