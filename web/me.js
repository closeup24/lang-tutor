"use strict";
/* Ключи с честным статусом, люди, оценки моделей и экран входа по приглашению. */
const KEYS = [
  ["OPENROUTER_API_KEY", "OpenRouter", "Собеседник, распознавание, почти все голоса. Обязательный.", "https://openrouter.ai/keys", "openrouter.ai → Keys; там же поставь предел расходов"],
  ["ELEVENLABS_API_KEY", "ElevenLabs", "Тот же голос напрямую: быстрее и дешевле при подписке.", "https://elevenlabs.io/app/developers/api-keys", "elevenlabs.io → Developers → API Keys, право Text to Speech"],
  ["AZURE_SPEECH_KEY", "Azure Speech", "Голоса и распознавание Microsoft напрямую: есть бесплатная доля.", "https://portal.azure.com", "портал Azure → ресурс Speech → Keys and Endpoint"],
  ["AZURE_SPEECH_REGION", "Регион Azure", "Например, northeurope.", null, "там же, строка Location/Region"],
  ["PIXABAY_API_KEY", "Pixabay", "Больше картинок для карточек. Бесплатно.", "https://pixabay.com/api/docs/", "pixabay.com → API"],
  ["PEXELS_API_KEY", "Pexels", "Больше фотографий для карточек. Бесплатно.", "https://www.pexels.com/api/", "pexels.com → API"],
  ["ARTIFICIAL_ANALYSIS_API_KEY", "Artificial Analysis", "Обновлять чужие оценки моделей. Бесплатно.", "https://artificialanalysis.ai/", "artificialanalysis.ai → Account → API"]
];

async function mePage() {
  const box = $("#me-page"); box.className = "other";
  const u = ME.user, sect = (t, ...x) => h("section", {}, h("h2", {}, t), ...x);
  const keyState = st => st === "свой" ? ["подключён", true] : st === "с компьютера" ? ["из .env", true] : ["не задан", false];

  const body = h("div", "page-wrap page-content",
    sect("Ключи",
      h("p", "dim", ME.site
        ? "У каждого здесь свои ключи: разговор оплачиваешь ты сам. Храним их зашифрованными и никому не показываем."
        : "На этом компьютере ключи берутся из файла .env. Здесь можно вписать другие — они важнее."),
      h("ul", "keylist", KEYS.filter(([k]) => u.admin || !k.startsWith("ARTIFICIAL")).map(([k, n, d, url, where]) => {
        const st = ME.keys[k], [label, ok] = keyState(st), main = !ok && k === "OPENROUTER_API_KEY";
        return h("li", {},
          h("div", {}, h("b", {}, n), h("span", { class: "key-state" + (ok ? " good" : "") }, label), h("small", {}, d)),
          h("button", { class: main ? "primary" : "chip-btn", onclick: () => keySheet(k, n, url, where) }, ok ? "Сменить" : "Добавить"));
      }))));

  if (ME.site) {
    body.append(sect("Вход", h("div", "row",
      h("button", { class: "outline", onclick: passSheet }, "Сменить пароль"),
      h("button", { class: "chip-btn", onclick: async () => { await api("api/logout", {}); ME = { site: true, user: null }; location.replace(location.pathname + "#login"); location.reload(); } }, "Выйти"))));
  }
  if (ME.site && u.admin) { const p = sect("Люди", h("p", "wait", "Загружаю список…")); body.append(p); people(p); }
  if (u.admin) {
    const st = h("p", { class: "dim", role: "status" }, C.aa ? `Сейчас стоят от ${C.aa.split("-").reverse().join(".")}.` : "Ещё не скачаны.");
    body.append(sect("Оценки моделей",
      h("p", {}, "Ум собеседников, живость голосов и ошибки распознавания берём у Artificial Analysis и ставим рядом со своими проверками."),
      st,
      h("div", "row", h("button", { class: "outline", onclick: e => busy(e.currentTarget, async () => { const d = await api("api/scores", {}); C = await api("api/config"); st.textContent = `Обновлены: собеседников ${d.talk}, голосов ${d.voice}, распознавателей ${d.stt}.`; }) }, "Обновить оценки"))));
  }
  body.append(sect("На телефоне",
    h("p", {}, ME.site
      ? "Открой этот сайт в Chrome на Android → меню ⋮ → «Установить приложение». Появится значок, и репетитор откроется без адресной строки."
      : "Пока репетитор работает на этом компьютере. На сайте его можно установить на Android как приложение."),
    h("p", "dim", `С последнего запуска потрачено ${usd(C.spent)}` + (ME.site ? " всеми вместе." : "."))));

  fill(box, pageHead(ME.site ? u.name : "Ключи и профиль", "sky", "gears", "", "", "#more"), body);
}

function keySheet(k, name, url, where) {
  const i = h("input", { type: k.endsWith("REGION") ? "text" : "password", autocomplete: "off", "aria-label": name, placeholder: k.endsWith("REGION") ? "northeurope" : "Вставь ключ", spellcheck: "false" });
  const save = v => api("api/keys", { name: k, value: v }).then(async () => { ME = await api("api/me"); C = await api("api/config"); draw(); closeAll(mePage); });
  sheet(name,
    h("p", {}, "Где взять: ", url ? h("a", { href: url, target: "_blank", rel: "noopener" }, where) : where, "."),
    h("div", "add", i, h("button", { class: "primary", onclick: e => busy(e.currentTarget, () => save(i.value)) }, "Сохранить")),
    ME.keys[k] === "свой" && h("button", { class: "chip-btn", onclick: e => busy(e.currentTarget, () => save("")) }, "Убрать свой ключ"),
    h("p", "dim", "Значение увидит только сервер: он хранит его зашифрованным и отправляет лишь этому сервису."));
  setTimeout(() => i.focus(), 40);
}

function passSheet() {
  const a = h("input", { type: "password", autocomplete: "current-password" }), b = h("input", { type: "password", autocomplete: "new-password" });
  sheet("Сменить пароль",
    h("label", "field", h("span", {}, "Прежний"), a),
    h("label", "field", h("span", {}, "Новый, от 10 знаков"), b),
    h("button", { class: "primary full", onclick: e => busy(e.currentTarget, async () => { await api("api/password", { old: a.value, new: b.value }); history.back(); }) }, "Сменить пароль"),
    h("p", "dim", "На остальных устройствах придётся войти заново."));
}

async function people(p) {
  const again = () => people(p), d = await api("api/people").catch(e => { p.append(h("p", "trouble", e.message)); });
  if (!d) return;
  const note = h("input", { placeholder: "Для кого — пометка себе", maxlength: 60, "aria-label": "Для кого приглашение" });
  fill(p, h("h2", {}, "Люди"),
    h("ul", "keylist",
      d.people.map(x => h("li", {},
        h("div", {}, h("b", {}, x.name), x.admin ? h("span", "key-state good", "хозяин") : x.off ? h("span", "key-state", "отключён") : "", h("small", {}, x.seen ? "входил " + when(x.seen) : "ещё не входил")),
        !x.admin && h("button", { class: "chip-btn", onclick: e => busy(e.currentTarget, () => api("api/people", { user: x.id, off: !x.off }).then(again)) }, x.off ? "Включить" : "Отключить"))),
      d.invites.map(x => h("li", {},
        h("div", {}, h("b", {}, x.note || "Приглашение"), h("span", "key-state", "ждёт"), h("small", {}, "до " + when(x.till).replace("сегодня", "сегодняшнего дня"))),
        h("button", { class: "chip-btn", onclick: e => busy(e.currentTarget, () => api("api/people", { revoke: x.id }).then(again)) }, "Отозвать")))),
    h("div", "add", note, h("button", { class: "primary", onclick: e => busy(e.currentTarget, async () => {
      const { token } = await api("api/people", { invite: note.value }), url = `${location.origin}/#join/${token}`;
      const i = h("input", { value: url, readonly: true, "aria-label": "Ссылка-приглашение", onclick: () => i.select() });
      await again();
      sheet("Приглашение готово",
        h("p", {}, "Ссылка одноразовая и живёт трое суток. Показываю её один раз — скопируй и отправь."),
        h("div", "add", i, h("button", { class: "primary", onclick: async ev => { await navigator.clipboard.writeText(url); ev.currentTarget.textContent = "Скопировано"; } }, "Копировать")));
    }) }, "Пригласить")));
}

/* ---------- вход и приглашение ---------- */
async function gatePage(token) {
  const box = $("#gate"); box.className = "gate";
  const joining = location.hash.startsWith("#join/");
  const name = h("input", { autocomplete: "username", maxlength: 40, placeholder: "Как тебя называть?", required: true });
  const pass = h("input", { type: "password", autocomplete: joining ? "new-password" : "current-password", placeholder: joining ? "Минимум 10 знаков" : "Твой пароль", required: true, minlength: joining ? 10 : null });
  const eye = h("button", { type: "button", class: "bare", "aria-label": "Показать пароль", onclick: () => { const show = pass.type === "password"; pass.type = show ? "text" : "password"; fill(eye, ico(show ? "hidden" : "eye", 22)); eye.setAttribute("aria-label", show ? "Скрыть пароль" : "Показать пароль"); } }, ico("eye", 22));
  const err = h("p", { class: "trouble", role: "alert", hidden: true });
  const b = h("button", { type: "submit", class: "primary full" }, joining ? "Принять приглашение" : "Войти", ico("right", 22));
  const form = h("form", {
    onsubmit: e => {
      e.preventDefault(); err.hidden = true; b.disabled = true;
      api(joining ? "api/join" : "api/login", { token, name: name.value, password: pass.value })
        .then(() => { location.replace(location.pathname + "#talk"); location.reload(); },
          x => { err.textContent = x.message; err.hidden = false; b.disabled = false; });
    }
  },
    h("label", {}, "Имя", name),
    h("label", {}, h("span", {}, "Пароль", joining && h("small", {}, "от 10 знаков")), h("span", "password", pass, eye)),
    b, err);

  fill(box,
    h("section", "gate-art sun",
      h("div", "gate-name", ico("voice", 26), "Репетитор произношения"),
      h("div", "gate-illus", radioArt("home", { city: true }))),
    h("section", "entry",
      h("h1", {}, joining ? "Добро пожаловать!" : "С возвращением!"),
      h("p", {}, joining ? "Приглашение действует. Придумай имя и пароль для входа." : "Репетитор произношения для своих. Войди, чтобы продолжить занятия."),
      form,
      h("small", {}, joining ? "Дальше понадобится свой ключ OpenRouter — подскажу, где его взять." : "Войти можно по приглашению от хозяина.")));

  if (joining) {
    try { await api("api/invited?token=" + encodeURIComponent(token || "")); }
    catch (e) { fill(form, h("p", "trouble", e.message), h("a", { class: "outline full", href: "#login" }, "У меня уже есть вход")); }
  }
}
