// Страница в Chrome без окна. Микрофон поддельный: играет файл out/mic.wav (готовит tests/mic.py). Проходим весь путь: разговор, перебивание,
// отметки, окна, журнал, словарик, схема, «Проверь сам», все языки, телефон и ПК, светлая и тёмная.
// Запускать на отдельной базе с LT_HOME=out/test_home. Адрес через LT_URL. Команда node tests/browser.mjs [talk words pages cloud].
import { spawn } from "node:child_process";
import { existsSync, mkdtempSync, mkdirSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join, resolve } from "node:path";
const PART = process.argv.slice(2), part = p => !PART.length || PART.includes(p),
  port = 9300 + Math.floor(Math.random() * 600), dir = mkdtempSync(join(tmpdir(), "lt-")), PAGE = process.env.LT_URL || "http://127.0.0.1:8793/";
const SHOTS = process.env.LT_SHOTS || "out/browser";
mkdirSync(SHOTS, {recursive:true});
const chrome = process.env.CHROME || ["/opt/pw-browsers/chromium", "C:/Program Files/Google/Chrome/Application/chrome.exe"].find(existsSync) || "google-chrome";
const ch = spawn(chrome, ["--headless=new", ...(process.platform === "linux" ? ["--no-sandbox"] : []),
  `--remote-debugging-port=${port}`, `--user-data-dir=${dir}`, "--use-fake-ui-for-media-stream", "--use-fake-device-for-media-stream",
  `--use-file-for-fake-audio-capture=${resolve("out/mic.wav")}%noloop`, "--autoplay-policy=no-user-gesture-required", "--mute-audio", "--window-size=390,844",
  "about:blank"], { stdio: "ignore" });
let ws, id = 0, code = 0; const wait = new Map(), errs = [], sleep = ms => new Promise(r => setTimeout(r, ms)), ok = (n, v, x = "") => { console.log(v ? "✓" : "✗", n, x); if (!v) code = 1; };
const send = (method, params = {}) => new Promise((yes, no) => { const i = ++id; wait.set(i, [yes, no]); ws.send(JSON.stringify({ id: i, method, params })); });
const js = async x => {
  const r = await send("Runtime.evaluate", { expression: x, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
};
const until = async (x, s, what) => { for (let i = 0; i < s * 10; i++) { if (await js(`!!(${x})`)) return; await sleep(100); }
  throw new Error(`не дождался: ${what}; на странице: ${await js(`$("#state").textContent`)}`); };
const size = (w, h = 844) => send("Emulation.setDeviceMetricsOverride", { width: w, height: h, deviceScaleFactor: 1, mobile: w < 600 }),
  theme = v => send("Emulation.setEmulatedMedia", { features: [{ name: "prefers-color-scheme", value: v }] });
const shot = async n => { await sleep(350); writeFileSync(`${SHOTS}/page_${n}.png`, Buffer.from((await send("Page.captureScreenshot", { format: "png" })).data, "base64")); };
const go = async h => { await js(`location.hash=${JSON.stringify(h)}`); await sleep(250); }, back = async () => { await js(`history.back()`); await sleep(250); },
  open = () => js(`document.querySelectorAll("dialog[open]").length`);
const press = t => js(`[...document.querySelectorAll("dialog[open] button, main:not([hidden]) button, #dock button")].reverse().find(b => b.textContent.includes(${JSON.stringify(t)}) && b.offsetParent).click()`);
const click = q => js(`document.querySelector(${JSON.stringify(q)}).click()`);
const fits = () => js(`document.documentElement.scrollWidth<=innerWidth && $$("dialog").every(d=>d.scrollWidth<=d.clientWidth)`);



async function talk(){
  await go("talk");
  await js(`set({mode:"fix",pick:1,log:true}); $("#call").click()`);
  await until(`T.vad`,20,"микрофон");
  const t0=Date.now(), at=()=>((Date.now()-t0)/1000).toFixed(1)+" с";
  ok("Идёт разговор, вкладки спрятаны",await js(`!$("#session").hidden && !$("#tabs").getClientRects().length`));
  ok("Режим, придирчивость, собеседник и цена под рукой",await js(`$$("#chips .setting").length===2 && $("#cost").innerText.includes(chosen("talk").name)`));
  await until(`T.rows[0]?.r`,38,"разбор реплики");
  ok("Ударение в слове «звонит» отмечено",await js(`T.rows[0].r.issues.some(q=>q.kind==="stress" && q.bad>=75 && q.drill)`),at());
  ok("Волна записи показывает отрезок ошибки",await js(`T.rows[0].wave.querySelectorAll("i").length>20 && !!T.rows[0].wave.querySelector(".error,.maybe")`));
  await until(`T.speaking`,25,"ответ вслух");
  ok("Репетитор отвечает голосом",true,at());
  await shot("talk_light");
  await theme("dark"); await shot("talk_dark"); await theme("light");
  await js(`voiceSheet()`);
  const v=await js(`voice()`);
  await click(`dialog .one button[aria-pressed=false]:not([disabled])`);
  ok("Голос меняется на ходу",await js(`!!T.vad && voice()!==${JSON.stringify(v)}`));
  await back();
  await until(`T.rows.length>=2 && T.rows[1].ms && !T.abort && !T.speaking`,50,"вторая реплика и ответ");
  ok("Репетитора удалось перебить",await js(`!!$(".bot.cut")`),at());
  ok("Получена вторая реплика",await js(`!!T.rows[1].text && !$("#log .trouble")`),at());
  await shot("listen");
  await click("#pause");
  ok("На паузе микрофон отпущен",await js(`T.active && T.paused && !T.vad`));
  await click("#log .me .issue-link"); await shot("fix");
  ok("В поправке можно сравнить голоса и повторить",await js(`$$("#fix .compare-part").length===2 && /Повторить/.test($("#fix").innerText)`));
  await size(320,568); await shot("fix_320");
  ok("На узком экране все действия на месте",await fits() && await js(`$("#stop").getBoundingClientRect().bottom<=innerHeight`));
  await size(1280,800); await shot("fix_1280"); await size(390);
  await click("#fix .my-phrase"); await shot("word");
  ok("В слове видны шкала и звуки",await js(`!!$("dialog .scale") && !!$("dialog .ph")`));
  await press("Второе мнение");
  await until(`$("dialog .second b")`,24,"второе мнение");
  ok("Второе мнение по этой записи",true);
  await shot("second"); await back();
  ok("Назад закрывает окно",!(await open()));
  const sid=await js(`T.sid`);
  await press("Повторить");
  await until(`location.hash.startsWith("#drill/") && $(".dr-back")`,10,"упражнение из поправки");
  ok("Переход на конкретное слово",await js(`decodeURIComponent(location.hash).toLowerCase().includes("звонит") && !T.vad`));
  await click(".dr-back");
  await until(`!$("#session").hidden && T.active`,8,"назад в ту же беседу");
  ok("Сохранены беседа, пауза и реплики",await js(`T.paused && T.sid===${JSON.stringify(sid)} && T.rows.length>=2`));
  await click("#pause"); await until(`T.vad && !T.paused`,12,"продолжение беседы");
  await click("#log .me .issue-link"); await click("#fix .fix-links button:last-child");
  await until(`location.hash.startsWith("#drill/") && $(".dr-back") && !T.vad`,8,"переход без ручной паузы");
  await click(".dr-back");
  await until(`T.vad && !T.paused`,12,"микрофон после тренировки");
  ok("После тренировки разговор продолжается автоматически",await js(`T.sid===${JSON.stringify(sid)} && T.rows.length===2`));
  await click("#pause");
  await click("#chips .setting:last-child"); await click("dialog .picks label:nth-of-type(3) input");
  await until(`S.pick===2 && !sheets.length`,3,"смена придирчивости");
  ok("Придирчивость меняется во время разговора",true);
  await click("#chips .setting"); await click("dialog .picks label:nth-of-type(1) input");
  await until(`S.mode==="chat" && !sheets.length`,3,"смена режима");
  ok("Режим меняется во время разговора",true);
  const tool=await js(`$$("#log .reply .tools").findIndex(t=>t.closest("article").previousElementSibling?.matches(".me"))`);
  if(tool>=0){
    await js(`$$("#log .reply .tools")[${tool}].lastElementChild.click()`);
    if(await js(`!!$("dialog .wave")`)) ok("У записи есть волна",await js(`$$("dialog .wave i").length>20`));
    if(await js(`/Лишняя поправка/.test($("dialog").innerText)`)) await press("Лишняя поправка");
    await press("Ответ не о том");
    await until(`$("dialog").innerText.includes("Отмечено")`,4,"отметка");
    ok("Отметка сохранена",true); await back();
  }
  await click("#log .reply .w");
  ok("Слово из ответа попадает в словарь",await js(`!!$("dialog input")?.value`)); await back();
  await click("#stop"); await until(`$("dialog[open]")`,5,"итоги");
  ok("Разговор окончен, видны итоги",await js(`!T.vad && !T.active && $("dialog h2").textContent==="Как поговорили"`));
  await shot("summary");
  await send("Input.dispatchKeyEvent",{type:"keyDown",key:"Escape",code:"Escape",windowsVirtualKeyCode:27});
  await sleep(300); ok("Esc закрывает окно",!(await open()));
  await go("progress/talks"); await until(`$(".talks button")`,5,"беседы");
  await click(".talks button"); await until(`$("dialog .diary article")`,5,"журнал");
  ok("В журнале есть беседа и отметки",await js(`!!$("dialog .diary [aria-pressed=true]")`));
  await shot("diary"); await back();
}

async function words(){
  await go("words");
  await until(`$("#words .page-content")`,5,"словарь");
  await click(`#words [aria-label="Добавить слово"]`);
  await js(`const input=$("dialog input"); input.value="молоко"; input.dispatchEvent(new Event("input"))`);
  await press("Сохранить в слова");
  await until(`$("dialog .brief")`,30,"готовая карточка");
  ok("Слово и транскрипция",await js(`!!$("dialog .brief .ipa") && $("dialog .brief").innerText.includes("молоко")`));
  await back();
  await until(`W.some(w=>w.text.toLowerCase()==="молоко")`,10,"слово в списке");
  await js(`cardSheet(W.find(w=>w.text.toLowerCase()==="молоко").id)`);
  await until(`$("dialog .card-pic-btn")`,8,"карточка");
  await shot("card");
  ok("Есть образец и возможность произнести слово",await js(`$$("dialog .listens button").length>=2`));
  if(part("cloud")){
    await click("dialog .card-pic-btn");
    await until(`$(".gallery img")`,25,"картинки"); await shot("gallery");
    ok("Есть картинки на выбор",await js(`$$(".gallery img").length>=4`));
    // Оригинал может быть удалён, хотя в поиске ещё видна его миниатюра.
    for(let trial=0;trial<4;trial++){
      await js(`[...document.querySelectorAll(".gallery button:not(.busy)")].find(b=>b.querySelector("img").naturalWidth)?.click()`);
      await until(`sheets.length===1 && $("dialog img.card-pic-img") || sheets.length===3`,18,"картинка сохранена");
      if(await open()===1) break;
      if(!await js(`sheets.at(-1).textContent.includes("Источник не отдал картинку")`)) break;
      console.log("Источник не отдал оригинал, пробую другой");
      const i=errs.findLastIndex(s=>/400 .*api\/words\/\d+/.test(s));
      if(i>=0) errs.splice(i,1);
      await back();
    }
    ok("Картинка в карточке",await js(`$("dialog img.card-pic-img").getAttribute("src").startsWith("api/picture/")`));
  }
  await back(); await shot("words");
  if(await js(`W.some(w=>w.ready)`)){
    await press("Повторить");
    await until(`$("dialog .front")`,5,"повторение");
    await press("Показать"); await until(`$("dialog .know")`,6,"ответ");
    await shot("review"); await click("dialog .know .k2"); await sleep(500);
    ok("Переход к следующей карточке или итогам",await js(`!!$("dialog .finish, dialog .front")`));
    await back();
  }
}

async function pages(c){
  await js(`enter("ru-${c}")`); await go("talk");
  ok(c+" · выбрана пара языков",await js(`S.pair==="ru-${c}"`));
  ok(c+" · пять вкладок, главная с пейзажем",await js(`$$("#tabs a").length===5 && !!$(".postcard .town") && !!$(".ribbon")`));
  await until(`$(".ribbon[href^='#drill/'], .ribbon[href='#sounds']")`,5,"звуки на главной");
  await shot("home_"+c);
  await go("inside");
  for(const v of ["time","cost","case"]){
    await click(`#inside .seg input[value="${v}"]`); await sleep(100);
    ok(c+" · схема "+v,await js(`$$("#inside .track,#inside .case li").length>=${v==="cost"?4:7} || $("#inside").innerText.includes("ещё нет")`));
  }
  await js(`brainSheet()`); await sleep(180);
  ok(c+" · список собеседников с ценой",await js(`$$("dialog .model").length>5`)); await back();
  await go("inside/sounds");
  if(await js(`!!$("#demo")`)){
    await js(`$("#demo").value="0"; $("#demo").dispatchEvent(new Event("change"))`);
    await until(`$("#inside .wordsrow")`,38,"готовый разбор");
    ok(c+" · у ошибки есть пояснение",await js(`!!$("#inside .fact")`));
    await shot("sounds_"+c);
  }
  await go("inside/agents");
  await until(`$$("#inside .prompt").length>=5`,5,"указания моделям");
  ok(c+" · указания видны",true);
  const pages=["talk","sounds","words","progress","progress/talks","more","inside","inside/models","inside/agents","inside/stt","inside/guess","inside/sounds","inside/talk","inside/voice","me"];
  for(const w of [1280,390,320]){
    await size(w,w===320 ? 568 : 800); await theme(w===320?"dark":"light");
    const wide=[];
    for(const p of pages){
      await go(p);
      if(!await fits()) wide.push(p);
      if(p==="talk" && c==="ru") await shot("home_"+w);
      if(await open()) throw new Error("Неожиданное окно в "+p+" · "+await js(`$("dialog").innerText.slice(0,120)`));
    }
    ok(`${c} · 15 разделов при ширине ${w} без прокрутки вбок`,!wide.length,wide.join(", "));
  }
  await go("talk");
  const wide=[];
  for(const f of ["pairSheet","voiceSheet","brainSheet","pickSheet","modeSheet","talkSettings","paceSheet","moreSheet"]){
    await js(`${f}()`); await sleep(120);
    if(!await fits()) wide.push(f);
    await back();
  }
  ok(c+" · окна на 320 пикселях",!wide.length,wide.join(", "));
  await size(390); await theme("light");
}

async function cloud() {     // этапы, которым нужно облако
  await js(`enter("ru-ru")`);
  await js(`brainSheet()`);
  await sleep(150);
  await js(`$("dialog .seller").click()`);
  await until(`$$("dialog .sellers label").length > 2`, 20, "поставщики");
  await shot("sellers");
  await js(`$$("dialog .sellers input")[1].click()`);
  await sleep(400);
  ok("Поставщик выбран и показан",await js(`S.talk.includes("@") && !/самый быстрый/.test($("dialog .seller b").textContent)`));
  await back();
  await go("inside/guess");
  await press("Проверить");
  await until(`$("#inside .res")`, 15, "догадка");
  ok("догадка с причиной", await js(`!!$("#inside .res .yes, #inside .res .no")`), await js(`$("#inside .res").innerText.replace(/\\n/g, " ")`));
  for (const s of ["talk", "voice"]) {
    await go("inside/" + s);
    await press(s === "talk" ? "Спросить двоих" : "Озвучить");
    await until(`[...$$("#inside button")].some(b => b.textContent === "Первый лучше")`, 30, "два ответа: " + s);
    ok(s + ": имена до выбора спрятаны", await js(`$(".duel h3").textContent === "Первый"`));
    await press("Первый лучше");
    await until(`$(".duel h3").textContent !== "Первый" && $("#inside table")`, 5, "рейтинг");
    ok(s + ": выбор попал в рейтинг", true, await js(`$("#inside table").innerText.replace(/\\s+/g, " ")`));
  }
  await js(`set({ talk: null, sold: {} })`);
  await sleep(500);
}


try {
  let t; for (let i = 0; i < 50 && !t; i++) { await sleep(200); t = await fetch(`http://127.0.0.1:${port}/json`).then(r => r.json()).then(l => l.find(p => p.type === "page")).catch(() => 0); }
  ws = new WebSocket(t.webSocketDebuggerUrl); await new Promise(r => ws.onopen = r);
  ws.onmessage = m => {
    const d = JSON.parse(m.data); if (d.id) { const [a, b] = wait.get(d.id); wait.delete(d.id); d.error ? b(new Error(d.error.message)) : a(d.result); }
    if (d.method === "Runtime.exceptionThrown") errs.push(d.params.exceptionDetails.exception?.description);
    if (d.method === "Log.entryAdded" && d.params.entry.level === "error") errs.push(d.params.entry.text + " " + (d.params.entry.url || ""));
  };
  for (const x of ["Runtime", "Log", "Page"]) await send(x + ".enable");
  await size(390); await theme("light"); await send("Page.navigate", { url: PAGE }); await sleep(500); await until(`document.body.dataset.ready`, 15, "настройки");

  await js(`window.originalPair=S.pair; enter("ru-ru").then(()=>{ window.beforeTest={...S}; route() })`);
  if(part("talk")) await talk();
  if(part("words")) await words();
  if(part("pages")) for(const c of await js(`Object.keys(C.langs)`)) await pages(c);
  if(part("cloud")) await cloud();
  ok("ошибок в консоли нет", !errs.length, errs.slice(0, 4).join("\n"));
} catch (e) { ok("тест дошёл до конца", false, e.message + "\n" + errs.join("\n")); await shot("fail").catch(() => {}); } finally {
  if(ws) await js(`(async()=>{
    if(!window.beforeTest) return;
    if(T.active) await finish(true);
    await enter("ru-ru");
    const {pair,...prefs}=window.beforeTest;
    set(prefs); await flush(); await enter(window.originalPair);
  })()`).catch(()=>{});
  ch.kill(); process.exit(code);
}
