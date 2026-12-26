"use strict";
/* Слова: повторение на сегодня, поиск, список, карточка с картинкой, образцом, «сказать вслух» и прошлыми записями. */
let W = [];
let _wSearch = false, _wBy = "new", _wQuery = "";

const _wordArt = w => {
  if (w.about?.image) return h("img", { class: "word-thumb", src: "api/picture/" + w.about.image.file, alt: "", loading: "lazy" });
  const t = (w.text + " " + (w.about?.translation || "")).toLowerCase();
  const map = [[/káv|коф|čaj|чай/, "cup"], [/včer|вчер/, "yesterday"], [/jízden|билет/, "ticket"], [/kin|кино/, "movie"], [/řek|рек/, "river"], [/chléb|хлеб/, "bread"], [/hodin|час/, "clock"]];
  const hit = map.find(([re]) => re.test(t));
  if (hit && typeof drawing === "function") return art(hit[1]);
  return h("span", { class: "word-thumb none", "aria-hidden": "true" }, ico("cards", 22));
};

const _cardPic = a => a?.image
  ? h("img", { class: "card-pic-img", src: "api/picture/" + a.image.file, alt: "" })
  : (typeof drawing === "function" ? art("cards") : h("span", { class: "card-pic-img none", "aria-hidden": "true" }, ico("cards", 34)));

const _sampleOrSay = (text, { slow, rate } = {}) => async () => await sampleOf(text, { slow }) || sayUrl(text, rate ? { rate } : {});

async function wordsPage(id) {
  const box = $("#words"); box.className = "other dictionary";
  try { W = await api("api/words"); } catch (e) { fill(box, h("div", "page-wrap page-content", h("p", "trouble", e.message))); return; }
  const ready = W.filter(w => w.ready), list = h("ul"), empty = h("p", { id: "empty", class: "empty", hidden: true }, "Ничего не нашлось. Попробуй перевод или другое слово.");

  const show = () => {
    const simple = s => s.toLowerCase().normalize("NFD").replace(/\p{M}/gu, "");
    const q = simple(_wQuery.trim()), z = W.filter(w => !q || simple(w.text + " " + (w.about.translation || "")).includes(q));
    if (_wBy === "bad") z.sort((a, b) => (a.last ?? 101) - (b.last ?? 101));
    if (_wBy === "abc") z.sort((a, b) => a.text.localeCompare(b.text));
    fill(list, ...z.map(w => h("li", {}, h("button", { class: "word-row", onclick: () => cardSheet(w.id) },
      _wordArt(w),
      h("span", "stack", h("strong", { lang: target() }, w.text), h("small", {}, w.about.translation || "перевода ещё нет")),
      w.ready && h("span", { class: "word-due", title: "Пора повторить" }),
      h("span", { class: "score " + (w.last == null ? "" : grade(w.last)) }, w.last ?? "—"),
      ico("next", 17)))));
    empty.hidden = z.length > 0 || !W.length;
  };

  const tools = h("div", {},
    W.length > 0 && h("button", { class: "bare", "aria-label": "Найти слово", "aria-pressed": String(_wSearch), onclick: () => { _wSearch = !_wSearch; if (!_wSearch) _wQuery = ""; wordsPage(); if (_wSearch) setTimeout(() => $("#wfind")?.focus(), 20); } }, ico("search", 22)),
    h("button", { class: "bare", "aria-label": "Добавить слово", onclick: () => addSheet() }, ico("plus", 25)));

  const hasKey = !!ME.keys?.OPENROUTER_API_KEY;
  const banner = _wSearch
    ? h("input", { id: "wfind", type: "search", value: _wQuery, placeholder: "Найти слово или перевод", "aria-label": "Найти слово или перевод", oninput: e => { _wQuery = e.target.value; show(); } })
    : ready.length
      ? h("button", { class: "primary full split", onclick: () => review(ready) }, "Повторить " + plural(ready.length, "слово", "слова", "слов"), ico("right", 22))
      : W.length
        ? h("p", "all-done", ico("check", 21), "Повторение на сегодня закончено")
        : h("button", { class: "primary full split", onclick: () => addSheet() }, "Добавить слово", ico("plus", 22));

  const body = W.length
    ? h("div", "page-wrap page-content",
        h("div", "word-sort",
          h("div", "sort", h("strong", {}, `Словарь · ${W.length}`)),
          seg("Порядок", [["new", "новые"], ["bad", "трудные"], ["abc", "А–Я"]], _wBy, v => { _wBy = v; show(); }, "chips")),
        list, empty)
    : h("div", "page-wrap page-content", h("div", "empty-box",
        h("p", {}, "Сюда попадают слова и фразы, которые ты добавил: здесь или из разговора." + (hasKey ? " Перевод, пример и картинка подберутся сами." : "")),
        !hasKey && keyAsk("С ключом OpenRouter перевод и пример подберутся сами.")));

  fill(box, pageHead("Слова", "lilac", "cards", banner, tools), body);
  if (W.length) show();
  if (id) cardSheet(+id);
}

function addSheet(text = "", context = "", lang) {
  text = text.replace(/\u0301/g, ""); context = context.replace(/\u0301/g, "");
  const old = lang && lang !== target(), hasKey = !!ME.keys?.OPENROUTER_API_KEY;
  const tr = !hasKey && native() !== target() && h("input", { lang: native(), "aria-label": "Перевод", maxlength: 200 });     // без ключа перевод вписывают сами
  const i = h("input", { value: text, lang: target(), placeholder: "Например, černou kávu", "aria-label": "Слово или фраза", maxlength: 200, oninput: () => { b.disabled = !i.value.trim(); } });
  const out = h("div"), b = h("button", { class: "primary full", disabled: !text, onclick: () => busy(b, async () => { let w = await api("api/words", { text: i.value.trim(), context }); if (tr && tr.value.trim()) w = await api("api/words/" + w.id, { translation: tr.value.trim() }); fill(out, brief(w)); b.hidden = true; if (!$("#words").hidden) wordsPage(); }) }, "Сохранить в слова");
  const s = sheet(text ? "Это слово" : "Новое слово",
    h("label", "field-label", "Слово или фраза", i),
    tr && h("label", "field-label", "Перевод", tr),
    h("div", "row", text && playBtn(() => sayUrl(i.value), "Послушать", "outline"), context && context.trim().split(/\s+/).length < 16 && context.trim() !== text && h("button", { class: "chip-btn", onclick: () => { i.value = context.trim(); b.disabled = false; } }, "Взять всю фразу")),
    old && h("p", "dim", `Попадёт в открытую папку: ${tint(target())}.`),
    b, h("small", {}, hasKey ? "Перевод, транскрипция и пример подберутся сами." : "С ключом OpenRouter перевод и пример подберутся сами."), out);
  if (!text) setTimeout(() => i.focus(), 40);
  else api("api/said?" + new URLSearchParams({ text })).then(z => { if (z.length) out.append(h("p", "dim", `Ты говорил это вслух ${plural(z.length, "раз", "раза", "раз")}, последняя точность — `, ball(z.at(-1).score))); }).catch(() => {});
  return s;
}
const brief = w => h("div", "brief",
  h("p", {}, h("strong", { lang: target() }, w.text), " ", w.about.ipa && h("span", "ipa", `[${w.about.ipa}]`)),
  h("p", {}, w.about.translation || ME.keys?.OPENROUTER_API_KEY && w.trouble || ""),
  w.about.example && h("p", { lang: target(), class: "dim" }, w.about.example),
  h("div", "row small", h("button", { class: "primary", onclick: () => { history.back(); setTimeout(() => cardSheet(w.id), 90); } }, "Открыть карточку")));

/* ---------- карточка слова ---------- */
async function cardSheet(id, seed) {
  let w = seed; const b = sheet(w?.text || "Слово"), load = async () => { w = await api("api/words/" + id); paint(); };
  b.closest("dialog").addEventListener("gone", () => { if (!$("#words").hidden && !sheets.length) wordsPage(); });
  const save = d => api("api/words/" + id, d).then(load);
  const paint = () => {
    const a = w.about || {}, st = h("p", { class: "status", role: "status" }), saidBox = h("div", "said");
    b.closest("dialog").querySelector("h2").textContent = "Слово";
    const lastScore = w.history?.length ? w.history.at(-1).score : w.last;
    fill(b,
      h("div", "one-word",
        h("button", { class: "card-pic-btn", "aria-label": "Выбрать картинку", onclick: () => pictureSheet(w, load) }, _cardPic(a), h("small", {}, a.image ? "сменить картинку" : "выбрать картинку")),
        h("h2", { lang: target() }, w.text),
        !a.same && a.translation && h("p", {}, a.translation),
        a.ipa && h("p", "ipa", `[${a.ipa}]`)),
      h("div", "listens",
        playBtn(_sampleOrSay(w.text), "Послушать", "listen-sample"),
        playBtn(_sampleOrSay(w.text, { slow: 1, rate: -2 }), "Медленно", "listen-sample")),
      a.example && h("div", "sample-block",
        h("span", "stack", h("strong", { lang: target() }, a.example), a.example_translation && !a.same && h("small", {}, a.example_translation)),
        playBtn(() => sayUrl(a.example), "", "round", "Послушать пример")),
      a.note && h("p", "note2", a.note),
      w.trouble && h("p", "trouble", w.trouble),
      lastScore != null && h("div", "meter-label", "Точность слова", h("b", {}, `${lastScore} из 100`)),
      lastScore != null && h("div", "talk-meter " + (lastScore >= 75 ? "green" : ""), h("div", { style: `width:${lastScore}%` })),
      h("div", "row",
        micButton("Сказать вслух", async blob => {
          const r = await api("api/assess?" + new URLSearchParams({ text: w.text, card: 1 }), blob);
          if (!r.words.length) { st.textContent = r.why === "other" ? `Похоже, прозвучало другое. Скажи только «${w.text}».` : QUIET; return; }
          await load(); fill(b.querySelector(".said"), ...verdictOf(r));
        }, st)),
      st, saidBox,
      history_(w.history || []),
      h("div", "row small edit",
        h("button", { class: "chip-btn", onclick: () => editSheet(w, save) }, "Изменить"),
        ME.keys?.OPENROUTER_API_KEY && h("button", { class: "chip-btn", onclick: e => busy(e.currentTarget, () => save({ fill: 1 })) }, "Подобрать заново"),
        h("button", { class: "chip-btn", onclick: () => sure("Удалить карточку?", `«${w.text}» исчезнет из словаря. Записи голоса останутся в журнале.`, "Удалить", () => api("api/words/" + id, undefined, "DELETE")) }, "Удалить")));
    const mic = b.querySelector(".mic"); if (mic) mic.className = "primary full mic";
  };
  if (w) paint();
  try { await load(); } catch (e) { fill(b, h("p", "trouble", e.message)); }
}

const verdictOf = r => [
  h("div", "row between",
    h("div", "wordsrow", r.words.map((x, n) => h("button", { class: "word " + x.verdict, onclick: () => typeof wordSheet === "function" && wordSheet(r, n, 3) }, h("b", { lang: r.lang }, x.text), typeof phones === "function" && phones(x, r.lang)))),
    h("b", "huge " + grade(r.score), r.score)),
  ...(typeof fact === "function" ? r.issues.filter(q => q.level < 3).slice(0, 3).map(q => fact(r, q)) : [])
];

function history_(z) {
  if (!z.length) return h("p", "dim", "Здесь появятся все твои произнесения: из разговоров и отсюда.");
  const all = [...z].reverse(), list = h("ol", "takes");
  const row = t => h("li", {},
    t.wav ? playBtn(() => at(`api/voice/${t.turn}`, { from: t.start, to: t.stop }), "", "round", "Послушать запись") : h("span"),
    h("span", {}, when(t.at), t.text && t.text.toLowerCase() !== z[0].text?.toLowerCase() && h("small", { lang: target() }, t.text), t.wrong?.length ? h("small", "wrong", t.wrong.join("; ")) : ""),
    ball(t.score));
  let n = 6;
  const show = () => fill(list, ...all.slice(0, n).map(row), all.length > n ? h("li", {}, h("span"), h("button", { class: "chip-btn", onclick: () => { n += 30; show(); } }, `Показать ещё ${all.length - n}`), h("span")) : "");
  show();
  return h("section", "history", h("h3", {}, "Мои записи"), z.length > 1 && chart(z.map(t => ({ v: t.score, t: when(t.at) }))), list);
}

function chart(z) {
  const w = 300, H = 84, x = i => z.length < 2 ? w / 2 : 8 + i * (w - 16) / (z.length - 1), y = v => 8 + (H - 16) * (1 - v / 100);
  const NS = "http://www.w3.org/2000/svg", s = document.createElementNS(NS, "svg");
  const el = (t, a) => { const e = document.createElementNS(NS, t); for (const k in a) e.setAttribute(k, a[k]); s.append(e); return e; };
  s.setAttribute("viewBox", `0 0 ${w} ${H}`); s.setAttribute("role", "img"); s.setAttribute("aria-label", "Точность: " + z.map(p => p.v).join(", "));
  for (const v of [50, 100]) el("line", { x1: 0, x2: w, y1: y(v), y2: y(v), class: "grid" });
  el("path", { d: "M" + z.map((p, i) => `${x(i)} ${y(p.v)}`).join("L"), class: "line" });
  const dot = el("circle", { r: 4.5, class: "dot" }), cap = h("p", "cap");
  const at_ = i => { dot.setAttribute("cx", x(i)); dot.setAttribute("cy", y(z[i].v)); fill(cap, h("b", {}, z[i].v), " · " + z[i].t); };
  at_(z.length - 1);
  s.onpointermove = s.onpointerdown = e => { const r = s.getBoundingClientRect(); at_(Math.max(0, Math.min(z.length - 1, Math.round(((e.clientX - r.left) / r.width * w - 8) / (w - 16) * (z.length - 1))))); };
  s.onpointerleave = () => at_(z.length - 1);
  return h("div", "chart", s, cap);
}

function editSheet(w, save) {
  const F = [["translation", "Перевод"], ["example", "Пример"], ["example_translation", "Перевод примера"], ["note", "Заметка"]];
  const i = Object.fromEntries(F.map(([k, t]) => [k, h("textarea", { rows: 2, "aria-label": t, value: w.about[k] || "" })]));
  sheet("Изменить карточку", F.map(([k, t]) => h("label", "field", h("span", {}, t), i[k])),
    h("button", { class: "primary full", onclick: e => busy(e.currentTarget, async () => { await save(Object.fromEntries(F.map(([k]) => [k, i[k].value.trim()]))); history.back(); }) }, "Сохранить"));
}

async function pictureSheet(w, done) {
  const q = h("input", { type: "search", "aria-label": "Что искать, лучше по-английски", placeholder: "Слово по-английски" });
  const grid = h("div", "gallery"), take = async p => { try { await api("api/words/" + w.id, { picture: p }); await done(); history.back(); } catch (e) { oops(e); } };
  const find = async s => {
    fill(grid, h("p", "wait", "Ищу картинки…"));
    try {
      const d = await api(`api/words/${w.id}/pictures` + (s ? "?q=" + encodeURIComponent(s) : "")); q.value = d.query;
      fill(grid, ...(d.found.length ? d.found.map(p => h("button", { title: `${p.by}, ${p.license}`, onclick: e => { e.currentTarget.classList.add("busy"); take(p); } },
        h("img", { src: p.thumb, alt: p.by, loading: "lazy", referrerpolicy: "no-referrer", onerror: e => e.target.closest("button").remove() }),
        h("small", {}, p.license))) : [h("p", "dim", "Ничего не нашлось. Попробуй другое слово или загрузи своё.")]));
    } catch (e) { fill(grid, h("p", "trouble", e.message)); }
  };
  const file = h("input", { type: "file", accept: "image/*", class: "sr", onchange: async e => {
    const f = e.target.files[0]; if (!f) return;
    try {
      const m = await createImageBitmap(f), k = Math.min(1, 640 / Math.max(m.width, m.height));
      const c = h("canvas", { width: Math.round(m.width * k), height: Math.round(m.height * k) });
      c.getContext("2d").drawImage(m, 0, 0, c.width, c.height);
      await api(`api/words/${w.id}/upload`, await new Promise(r => c.toBlob(r, "image/jpeg", .85)));
      await done(); history.back();
    } catch (x) { oops(x); }
  } });
  sheet("Картинка для «" + w.text + "»",
    h("form", { class: "add", onsubmit: e => { e.preventDefault(); find(q.value); } }, q, h("button", { class: "primary" }, "Искать")),
    grid,
    h("div", "row", h("label", "file", file, h("span", {}, "Своя картинка")), w.about.image && h("button", { class: "chip-btn", onclick: () => take(null) }, "Убрать картинку")),
    h("p", "dim", "Свободные базы: ARASAAC, Openverse, Wikimedia Commons; с ключами — Pixabay и Pexels." + (w.about.image ? ` Сейчас: ${w.about.image.by || "своя"}${w.about.image.license ? ", " + w.about.image.license : ""}.` : "")));
  find();
}

/* ---------- повторение: вспомни и скажи вслух ---------- */
const QUIET = "Плохо слышно. Скажи громче, телефон ближе.";
function review(z) {
  const queue = [...z], all = [...z], b = sheet("Повторение"), done = { n: 0, ok: 0 }; b.classList.add("review-body");
  const next = () => {
    if (!queue.length) {
      fill(b, h("div", "finish", typeof drawing === "function" ? art("win") : "", h("p", "huge good", `${done.ok} из ${done.n}`), h("p", {}, "вспомнил с первого раза."), h("button", { class: "primary full", onclick: () => closeAll(wordsPage) }, "Готово")));
      return;
    }
    const w = queue.shift(), a = w.about || {}, st = h("p", { class: "status", role: "status" }), back = h("div", "back");
    const front = h("div", "front", _cardPic(a), a.same ? h("p", { class: "word", lang: target() }, w.text) : h("p", "word", a.translation || w.text), h("p", "dim", a.same ? "Прочитай вслух" : "Скажи вслух"));
    const after = ["10 мин", ...[1, 3, 7, 16, 35, 90, 180].map(d => plural(d, "день", "дня", "дней"))];
    const step = k => k === 0 ? 0 : k === 1 ? Math.max(1, w.step) : Math.min(7, w.step + 1);
    const reveal = r => {
      ask.hidden = true;
      fill(back,
        !a.same ? h("p", { class: "word", lang: target() }, w.text) : "",
        a.ipa ? h("p", "ipa", `[${a.ipa}]`) : "",
        h("div", "row center", playBtn(_sampleOrSay(w.text), "Послушать", "outline")),
        ...(r ? verdictOf(r) : []),
        a.example ? h("div", "sample-block", h("span", "stack", h("strong", { lang: target() }, a.example), a.example_translation && !a.same && h("small", {}, a.example_translation)), playBtn(() => sayUrl(a.example), "", "round")) : "",
        h("div", "know", [["Не помню", 0], ["С трудом", 1], ["Помню", 2]].map(([t, k]) =>
          h("button", { class: "k" + k, onclick: async () => { try { await api("api/words/" + w.id, { know: k }); done.n++; done.ok += k > 0; if (!k && all.includes(w)) queue.push({ ...w, step: 0 }); next(); } catch (e) { oops(e); } } }, t, h("small", {}, after[step(k)])))));
      if (!r) play(sayUrl(w.text)).catch(() => {});
    };
    const mic = micButton("Сказать", async blob => { const r = await api("api/assess?" + new URLSearchParams({ text: w.text, card: 1 }), blob); if (!r.words.length) { const other = r.why === "other"; if (other) reveal(); st.textContent = other ? "Прозвучало другое слово." : QUIET; return; } reveal(r); }, st);
    mic.className = "primary mic";
    const ask = h("div", "listens", mic, h("button", { class: "outline", onclick: () => reveal() }, "Показать"));
    b.closest("dialog").querySelector("h2").textContent = `Осталось: ${queue.length + 1}`;
    fill(b, front, ask, st, back);
  };
  next();
}
