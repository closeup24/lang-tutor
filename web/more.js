"use strict";
/* Ещё: цена часа и готовые наборы, голос и поправки, модели, устройство, ключи, языки и профиль. */

function morePage() {
  const box = $("#more"); box.className = "other";
  const cur = currentSet(), curName = cur ? SETS[cur] : "Свой набор";
  const vName = C.voices[target()]?.[voice()]?.name || "—";
  const modeName = S.mode === "scene" ? "Сценка: " + (C.scenes[S.scene]?.name || "") : (C.modes[S.mode]?.[0] || S.mode);
  const pickName = C.picks[S.pick]?.name || "обычно";
  const rateLbl = typeof RATE !== "undefined" ? RATE[S.rate] : "обычный";
  const orKey = ME.keys?.OPENROUTER_API_KEY;
  const keySummary = orKey === "свой" ? "OpenRouter подключён" : orKey === "с компьютера" ? "OpenRouter из .env" : ME.host ? orKey ? `Всё подключено, платит ${ME.host}` : hostKeys() : "Нужен ключ OpenRouter";
  const pairText = native() === target() ? tint(target()) : `${tint(native())} → ${tint(target())}`;

  const priceHeader = h("div", {},
    h("div", "more-price",
      h("strong", {}, `≈ ${usd(hourly())} / час`),
      h("span", "dim", `${chosen("talk").name} · ${chosen("voice").name}`)),
    h("div", "more-presets", Object.entries(SETS).map(([k, label]) =>
      h("button", { class: "preset-pill", "aria-pressed": String(cur === k), onclick: () => { applySet(k); morePage(); } },
        h("b", {}, label), h("small", {}, usd(setHourly(k)) + "/ч")))));

  const body = h("div", "page-wrap page-content",
    h("h2", {}, "Репетитор"),
    rowLink("voice", "Голос и темп", `${vName} · ${rateLbl}`, () => typeof voiceSheet === "function" ? voiceSheet() : jump("inside/models"), "mint"),
    rowLink("tune", "Как поправлять", `${modeName} · ${pickName}`, () => typeof modeSheet === "function" ? modeSheet() : jump("talk"), "sun"),
    rowLink("coins", "Модели и цены", `${curName} · около ${usd(hourly())} за час`, "#inside/models", "lilac"),
    rowLink("layers", "Устройство и проверки", "Путь фразы, указания, «Проверь сам»", "#inside", "sky"),

    h("h2", {}, "Мой профиль"),
    rowLink("key", "Ключи и сервисы", keySummary, "#me", orKey || ME.host ? "neutral" : "sun"),
    rowLink("share", "Экспорт", "Все беседы и тренировки", () => exportSheet(), "neutral"),
    rowLink("globe", "Языки и папки", `${pairText} · ${plural(ME.folders.length, "папка", "папки", "папок")}`, () => pairSheet(), "neutral"),
    (ME.site || ME.user?.admin) && rowLink("user", ME.site ? ME.user.admin ? "Люди, пароль и выход" : "Пароль и выход" : "Оценки и приложение", ME.site ? ME.user.name : "Обновить рейтинги и установить на телефон", "#me", "neutral"));

  fill(box, pageHead("Ещё", "sky", "gears", priceHeader, ME.site ? h("span", {}, ME.user.name) : ""), body);
}
