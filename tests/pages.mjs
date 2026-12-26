// Проверка страниц Neon в Chrome без окна: Слова и карточка, Успехи («было и стало», 14 дней, беседы), Ещё, Модели, Устройство, Ключи и вход.
// Запуск: LT_URL=http://127.0.0.1:8795/ node tests/pages.mjs
// С проверкой входа в режиме сайта: LT_URL=http://127.0.0.1:8795/ LT_SITE_URL=http://127.0.0.1:8796/ LT_SITE_USER=Мария LT_SITE_PASS=test-pass-2026 node tests/pages.mjs
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, rmSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";

const port = 9300 + Math.floor(Math.random() * 600);
const dir = mkdtempSync(join(tmpdir(), "lt-pages-"));
const PAGE = process.env.LT_URL || "http://127.0.0.1:8795/";
const SITE = process.env.LT_SITE_URL || "";
const SITE_USER = process.env.LT_SITE_USER || "Мария";
const SITE_PASS = process.env.LT_SITE_PASS || "test-pass-2026";
const chrome = process.env.CHROME || ["/opt/pw-browsers/chromium", "C:/Program Files/Google/Chrome/Application/chrome.exe"].find(existsSync) || "google-chrome";
const ch = spawn(chrome, ["--headless=new", ...(process.platform === "linux" ? ["--no-sandbox"] : []), `--remote-debugging-port=${port}`, `--user-data-dir=${dir}`, "--mute-audio", "--window-size=390,844", "about:blank"], { stdio: "ignore" });

let ws, id = 0, code = 0;
const wait = new Map(), errs = [], sleep = ms => new Promise(r => setTimeout(r, ms));
const ok = (name, cond, info = "") => { console.log(cond ? "✓" : "✗", name, info); if (!cond) code = 1; };
const send = (method, params = {}) => new Promise((yes, no) => { const i = ++id; wait.set(i, [yes, no]); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async expr => { const r = await send("Runtime.evaluate", { expression: expr, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text); return r.result.value; };
const until = async (expr, sec, what) => { for (let i = 0; i < sec * 10; i++) { if (await js(`!!(${expr})`)) return; await sleep(100); } throw new Error("не дождался: " + what); };
const size = (w, h = 844) => send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: w < 600 });
const theme = v => send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: v }] });
const go = async hash => { await js(`closeAll(()=>jump(${JSON.stringify(hash)}))`); await sleep(350); };
const back = async () => { await js("history.back()"); await sleep(250); };

try {
  let target;
  for (let i = 0; i < 50 && !target; i++) { await sleep(200); target = await fetch(`http://127.0.0.1:${port}/json`).then(r => r.json()).then(l => l.find(p => p.type === "page")).catch(() => 0); }
  ws = new WebSocket(target.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  ws.onmessage = m => {
    const d = JSON.parse(m.data);
    if (d.id) { const [a, b] = wait.get(d.id); wait.delete(d.id); d.error ? b(new Error(d.error.message)) : a(d.result); }
    if (d.method === "Runtime.exceptionThrown") errs.push(d.params.exceptionDetails.exception?.description || d.params.exceptionDetails.text);
    if (d.method === "Log.entryAdded" && d.params.entry.level === "error") errs.push(d.params.entry.text + " " + (d.params.entry.url || ""));
  };
  for (const x of ["Runtime", "Log", "Page"]) await send(x + ".enable");
  await size(390, 844); await theme("light");
  await send("Page.navigate", { url: PAGE + "#words" });
  await until("document.body.dataset.ready", 15, "готовность страницы");

  // 1. Слова: список, карточка, шкала точности и записи
  await until("$$('#words .word-row').length > 0", 8, "список слов");
  ok("Слова: показан список и шапка повторения", await js("$$('#words .word-row').length >= 5 && !!$('#words .page-top.lilac')"));
  await js("$('#words .word-row').click()");
  await until("$('dialog[open] .one-word h2')", 6, "карточка слова");
  ok("Карточка слова: образец, шкала точности и записи", await js("!!$('dialog .listens') && !!$('dialog .talk-meter') && !!$('dialog .takes')"));
  await back();

  // 2. Успехи: 14 дней, ползунок, «было и стало», трудные звуки, беседы и журнал
  await go("progress");
  await until("$$('#progress .columns i').length === 14", 8, "14 столбцов точности");
  ok("Успехи: 14 дней и статистика в шапке", await js("$$('#progress .statistics > div').length === 3 && $$('#progress .columns i').length === 14"));
  ok("Успехи: блок «Было и стало» с двумя записями", await js("$('#progress .then-card')?.querySelectorAll('.beforeafter button').length === 2"));
  await js("const r=$('#progress input[type=range]'); r.value='0'; r.dispatchEvent(new Event('input'));");
  ok("Успехи: ползунок меняет день", await js("$('#progress .reading div').textContent.length > 0"));
  await go("progress/talks");
  await until("$$('#progress .talks li').length > 0", 8, "список бесед");
  ok("Беседы: список открывается", await js("$$('#progress .talks li').length > 0"));
  for (const [finger, label] of [[true, "Отправить файл"], [false, "Скачать файл"]]) {      // на телефоне файл уходит в «Поделиться», на компьютере — в загрузки
    await send("Emulation.setTouchEmulationEnabled", { enabled: finger, maxTouchPoints: 5 });
    await js("window.sent=null; navigator.canShare=d=>/[.]txt$/.test(d.files[0].name); navigator.share=async d=>{sent=await d.files[0].text()}; URL.createObjectURL=f=>{f.text().then(t=>sent=t); return 'blob:x'}; HTMLAnchorElement.prototype.click=()=>{}");
    await js("$('#progress .page-actions .chip-btn').click()"); await until("$('dialog[open] .primary')", 8, "экспорт");
    const said = await js("$('dialog[open] .primary').textContent"); await js("$('dialog[open] .primary').click()"); await until("window.sent", 5, "файл");
    ok(`Экспорт: «${label}», внутри беседы и тренировки`, said === label && await js("/## Беседа/.test(sent) && /## Тренировка/.test(sent) && /21 беседа, 35 реплик, 3 попытки/.test($('dialog[open]').textContent)")); await back();
  }
  await js("$('#progress .talks button').click()");
  await until("$('dialog[open] .diary')", 8, "дневник беседы");
  ok("Журнал беседы: реплики и разбор", await js("$$('dialog .diary article').length > 0"));
  await back();

  ok("Успехи: пока слов меньше десяти, балла нет", await js(`(async()=>{
    const f=window.fetch; window.fetch=async(u,o)=>{ const r=await f(u,o); return /api\\/stats/.test(String(u)) ? new Response(JSON.stringify({...await r.json(),said:2,known:2})) : r; };
    try{ closeAll(()=>jump("progress")); await new Promise(r=>setTimeout(r,900)); } finally{ window.fetch=f }
    const t=$("#progress").innerText; return /Пока мало слов — скажи ещё 8/.test(t) && !$("#progress .columns") && /2\\s+слова вслух/.test(t) && /2\\s+разных слова/.test(t);
  })()`));

  // 3. Ещё и Модели: наборы Дёшево / Средне / Лучшее
  await go("more");
  await until("$$('#more .preset-pill').length === 3", 6, "Ещё");
  const beforePrice = await js("$('#more .more-price strong').textContent");
  await js("$$('#more .preset-pill')[0].click()");
  await sleep(250);
  const cheapPrice = await js("$('#more .more-price strong').textContent");
  await js("$$('#more .preset-pill')[2].click()");
  await sleep(250);
  ok("Ещё: переключение наборов меняет цену часа", beforePrice !== cheapPrice, `${beforePrice} → ${cheapPrice}`);

  await go("inside/models");
  await until("$$('#inside .choice').length === 3 && $$('#inside .process').length === 4", 6, "Модели");
  ok("Модели: 3 набора и 4 платных шага", true);
  await js("$('#inside .process').click()");
  await until("$('dialog[open] .models')", 6, "окно этапа модели");
  ok("Модели: окно выбора модели шага открывается", await js("$$('dialog .model').length >= 2"));
  await back();

  // 4. Устройство: время, деньги, пример, указания, проверь сам
  await go("inside");
  for (const v of ["time", "cost", "case"]) {
    await js(`document.querySelector('#inside .seg input[value="${v}"]').click()`);
    await sleep(150);
    ok(`Устройство: вкладка «${v}»`, await js(`$$('#inside .track, #inside .case li').length >= 4`));
  }
  await go("inside/agents");
  await until("$$('#inside .prompt').length === 6", 8, "указания");
  ok("Указания: все 6 блоков на месте", true);
  await go("inside/sounds");
  await until("$('#inside textarea.big')", 6, "Проверь сам");
  ok("Проверь сам: вкладка «Звуки» и оценки", await js("$$('#inside .tiles > div').length >= 2"));

  // 5. Ключи и профиль + предпросмотр формы входа
  await go("me");
  await until("$$('#me-page .keylist li').length >= 5", 6, "ключи");
  ok("Ключи: честные статусы и кнопки Сменить/Добавить", await js("$$('#me-page .key-state.good').length > 0 && /Сменить/.test($('#me-page .keylist').textContent)"));
  ok("Ключи: на виду только OpenRouter, остальное свёрнуто", await js("$$('#me-page section > .keylist > li').length === 1 && !$('#me-page details').open && $$('#me-page details .keylist li').length >= 4"));
  await js("document.querySelectorAll('main').forEach(m=>m.hidden=m.id!=='gate'); $('#top').hidden=true; gatePage('');");
  await sleep(150);
  ok("Вход: форма, иллюстрация и кнопка показа пароля", await js("!!$('#gate .gate-art') && !!$('#gate form input[type=password]') && !!$('#gate .password button')"));
  await js("$('#top').hidden=false;");

  // 6. Нет горизонтальной прокрутки на 320, 390, 1280 в светлой и тёмной теме
  const routes = ["words", "progress", "progress/talks", "more", "inside", "inside/models", "inside/agents", "inside/stt", "me"];
  for (const mode of ["light", "dark"]) {
    await theme(mode);
    for (const w of [320, 390, 1280]) {
      await size(w, w === 1280 ? 800 : 844);
      let bad = "";
      for (const r of routes) {
        await go(r);
        const over = await js("document.documentElement.scrollWidth - innerWidth");
        if (over > 0) bad += `${r}(+${over}px) `;
      }
      ok(`Без прокрутки вбок: ${w}px, ${mode}`, !bad, bad);
    }
  }

  // 6b. Защиты основы: пустой C.langs, обрыв сети посреди ответа, фон (visibilitychange)
  await go("talk");
  ok("Основа: пустой C.langs не роняет drawTalk()", await js(`(()=>{const s=C.langs; try{C.langs={}; drawTalk(); return true} finally{C.langs=s; drawTalk()}})()`));
  ok("Разговор: обрыв сети даёт кнопку «Ещё раз» без вечного «Думаю»", await js(`(async()=>{
    const f=window.fetch; T.active=true; T.paused=false; T.sid="t-drop"; T.rows=[];
    $("#hero").hidden=true; $("#session").hidden=false; fill($("#log"));
    window.fetch=()=>Promise.reject(new TypeError("Failed to fetch"));
    try{await turn(new Float32Array(1600),false)} finally{window.fetch=f}
    const good=$("#log").innerText.includes("Связь прервалась") && !!$("#log .retry-btn") && document.body.dataset.state!=="think" && T.abort===null;
    await finish(true); return good;
  })()`));
  ok("Разговор: фон отпускает микрофон и сам его не включает", await js(`(async()=>{
    let dead=false, hid=true;
    T.active=true; T.paused=false; T.bgMs=50; T.bgPaused=false; T.vad={destroy(){dead=true}};
    Object.defineProperty(document,"hidden",{configurable:true,get:()=>hid});
    document.dispatchEvent(new Event("visibilitychange"));
    await new Promise(r=>setTimeout(r,120));
    const left=dead && T.paused && !T.vad && T.bgPaused;
    hid=false; document.dispatchEvent(new Event("visibilitychange"));
    await new Promise(r=>setTimeout(r,60));
    const back=T.paused && !T.vad && !T.bgPaused;
    delete document.hidden; T.bgMs=30000; await finish(true);
    return left && back;
  })()`));

  // 7. Режим сайта (LT_SITE=1): вход, неверный пароль, пустые страницы без ключей, выход
  if (SITE) {
    await theme("light"); await size(390, 844);
    await send("Page.navigate", { url: SITE + "#login" });
    await until("document.body.dataset.ready && $('#gate form')", 15, "экран входа на сайте");
    const errBeforeJoin = errs.length;
    await js("location.hash='#join/net-takogo'");
    await until("/не действует/.test($('#gate h1')?.textContent)", 8, "негодное приглашение");
    ok("Сайт: негодное приглашение — один ответ и одна кнопка «Войти»", await js("!$('#gate form') && !$('#gate .trouble') && !/Приглашение действует|OpenRouter/.test($('#gate').innerText) && $$('#gate .entry a, #gate .entry button').map(e=>e.textContent.trim()).join() === 'Войти'"));
    while (errs.length > errBeforeJoin && /api\/invited|status of 40[0-9]/.test(errs.at(-1))) errs.pop();
    await js("$('#gate .primary').click()");
    await until("$('#gate form')", 5, "форма входа");
    const errBeforeWrong = errs.length;
    await js(`(()=>{const a=$$('#gate input'); a[0].value=${JSON.stringify(SITE_USER)}; a[1].value='wrong-pass-000'; $('#gate button[type=submit]').click()})()`);
    await until("$('#gate .trouble') && !$('#gate .trouble').hidden", 10, "ошибка неверного пароля");
    ok("Сайт: неверный пароль показывает ошибку", await js("/не подошли/i.test($('#gate .trouble').textContent)"));
    // 400/401 от намеренно неверного пароля — ожидаемый ответ сервера, убираем его из списка неожиданных ошибок
    while (errs.length > errBeforeWrong && /40[01].*api\/login|status of 40[01]/.test(errs.at(-1))) errs.pop();

    await js(`(()=>{const a=$$('#gate input'); a[0].value=${JSON.stringify(SITE_USER)}; a[1].value=${JSON.stringify(SITE_PASS)}; $('#gate button[type=submit]').click()})()`);
    await sleep(1000);
    await until("document.body.dataset.ready && ME && ME.user", 15, "вход на сайт");
    ok("Сайт: вход по имени и паролю выполнен", await js(`ME.user.name === ${JSON.stringify(SITE_USER)}`));
    ok("Сайт без ключей: на главной кнопка «Тренировать звуки» и строка про ключ", await js(`
      $('#call').textContent.includes('Тренировать звуки') && !$('#key-bar').hidden
      && $('#key-bar').textContent.includes('OpenRouter') && !$('.ribbon.mint')
    `));
    await js("$('#call').click()"); await sleep(250);
    ok("Сайт без ключей: главная кнопка ведёт в #sounds", await js("location.hash === '#sounds'"));

    await go("words");
    ok("Сайт без ключей: в «Словах» главная кнопка — «Добавить слово»", await js("$('#words .page-top .primary')?.textContent.trim() === 'Добавить слово' && $('#words .key-inline button')?.textContent === 'Добавить ключ'"));
    await js("$('#words .page-top .primary').click()"); await sleep(250);
    ok("Сайт без ключей: у нового слова есть поле «Перевод»", await js("!!$('dialog[open] input[aria-label=\"Перевод\"]')"));
    await back();
    await js("$('#words .key-inline button').click()"); await sleep(250);
    ok("Сайт без ключей: «Добавить ключ» сразу открывает окно с шагами", await js("$$('dialog[open] .steps li').length === 3 && $('dialog[open] a.outline')?.href === 'https://openrouter.ai/keys' && $('dialog[open] a.outline').rel === 'noopener'"));
    await back();
    await go("inside/stt"); await sleep(400);
    ok("Сайт без ключей: «Проверь сам» вместо кнопки говорит про ключ", await js("!$('#inside .try .mic') && $$('#inside .key-inline').length === 1 && !$('#inside .need')"));
    await go("inside/voice"); await sleep(400);
    ok("Сайт без ключей: чужих ключей и имён вроде AZURE_… не просим", await js("!/_KEY|_REGION|Azure/.test($('#inside').innerText) && $$('#inside .key-inline').length === 1"));
    await go("progress");
    ok("Сайт без ключей: «Успехи» ведут в тренировку звуков", await js("$('#progress a.primary')?.getAttribute('href') === '#sounds' && $('#progress .key-inline button')?.textContent === 'Добавить ключ'"));
    await go("me");
    await until("$$('#me-page .keylist li').length >= 5", 8, "ключи на сайте");
    ok("Сайт без ключей: только OpenRouter выделен главной кнопкой", await js("$$('#me-page .keylist button.primary').length === 1"));

    const errBeforeLogout = errs.length;
    await js("[...$$('#me-page button')].find(b => b.textContent.trim() === 'Выйти').click()");
    await sleep(1000);
    await until("document.body.dataset.ready && $('#gate form')", 15, "выход на экран входа");
    ok("Сайт: выход возвращает на экран входа без лишних запросов (401)", await js("!ME.user && !$('#gate').hidden") && errs.length === errBeforeLogout, errs.slice(errBeforeLogout).join(" | "));
  }

  ok("Ошибок JS нет", !errs.length, errs.join(" | "));
} catch (e) {
  ok("Сценарий дошёл до конца", false, e.message);
} finally {
  ws?.close(); ch.kill(); await sleep(300);
  try { rmSync(dir, { recursive: true, force: true }); } catch {}
  process.exit(code);
}
