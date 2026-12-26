"use strict";
/* Основа: узлы, настройки человека и папки, окна, звук, разделы. */
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
function h(tag, a, ...kids) {     // h("button", {class: "x", onclick: f}, "текст", узел)
  const e = document.createElement(tag); if (typeof a === "string") a = { class: a };
  for (const [k,v] of Object.entries(a || {})){
    if(k.startsWith("aria-") && typeof v==="boolean"){ e.setAttribute(k,v); continue; }
    if(v==null || v===false) continue;
    if(k.startsWith("on")) e[k]=v;
    else if(k==="class") e.className=v;
    else if(k==="value") e.value=v;
    else e.setAttribute(k,v===true ? "" : v);
  }
  e.append(...kids.flat().filter(x => x != null && x !== false)); return e;
}
const fill = (e, ...kids) => e.replaceChildren(...kids.flat().filter(x => x != null && x !== false));     // заменить всё внутри; пустое пропускаем
const num = (x, n) => (n == null ? String(x) : (+x).toFixed(n)).replace(".", ","), usd = x => "$" + num(x, x && x < .01 ? 4 : 2), money = x => x == null ? "цены нет" : x && x < .1 ? "$" + num(x, 3) : "$" + num(x, 2);
const plural = (n, a, b, c) => n + " " + (n % 10 === 1 && n % 100 !== 11 ? a : n % 10 > 1 && n % 10 < 5 && (n % 100 < 10 || n % 100 > 20) ? b : c);
const when = at => {
  const d=new Date(at*1000), days=Math.round((new Date().setHours(0,0,0,0)-new Date(at*1000).setHours(0,0,0,0))/864e5);
  const t=d.toLocaleTimeString("ru",{hour:"2-digit",minute:"2-digit"});
  if(days===0) return "сегодня в "+t;
  if(days===1) return "вчера в "+t;
  return d.toLocaleDateString("ru",{day:"numeric",month:"short",...(d.getFullYear()!==new Date().getFullYear() && {year:"numeric"})})+" в "+t;
};
let C, Q = {}, ME, ctx;

/* ---------- сервер ---------- */
const at=(url,q={})=>{
  const u=new URL(url,document.baseURI);
  if(S.pair && !u.searchParams.has("pair")) u.searchParams.set("pair",S.pair);
  if(ME?.user && !u.searchParams.has("me")) u.searchParams.set("me",ME.user.id);     // в соседней вкладке вошёл другой человек — сервер откажет, а не запишет чужое
  for(const [k,v] of Object.entries(q)) if(v!=null) u.searchParams.set(k,v);
  return u.href;
};
async function api(url, body, method) {
  const raw=body instanceof Blob;
  const init=body===undefined && !method ? {} : {method:method || "POST",body:raw ? body : body===undefined ? undefined : JSON.stringify(body)};
  const r=await (raw ? give(url,body,body.early,init) : fetch(at(url),init)).catch(e=>{throw e.name==="AbortError" ? e : new Error("Нет связи с сервером")});
  if (r.status === 401 && ME?.user) { ME = { site: true, user: null }; route(); }
  if (!r.ok) throw new Error(await r.text() || `Сервер ответил ${r.status}`); return r.json();
}

/* ---------- настройки: у человека общие, у папки (пары языков) свои; живут на сервере и одинаковы на всех устройствах ---------- */
const USER = { stt: null, guess: null, talk: null, pause: .8, log: true, tr: true, sold: {} }, FOLDER = { mode: "fix", pick: 1, rate: 0, scene: "cafe", level: "A2", voice: null };
const S = { pair: "", ...USER, ...FOLDER }, native = () => S.pair.split("-")[0], target = () => S.pair.split("-")[1];
let dirty = {}, saving;
function set(ch) {
  Object.assign(S, ch); for (const [k, v] of Object.entries(ch)) (dirty[k in USER ? "user" : "folder"] ??= {})[k] = v;
  clearTimeout(saving); saving = setTimeout(flush, 300); draw();
}
async function flush() { clearTimeout(saving); const d = dirty; dirty = {}; if (Object.keys(d).length) await api("api/prefs", d).catch(oops); }
async function enter(pair) {     // открыть папку: свои слова, записи и настройки
  if (pair && pair !== S.pair) { await flush(); if (T.active) await finish(true); fresh(true); await api(at("api/prefs", { pair }), { user: { pair } }); }
  ME = await api(at("api/me", pair ? { pair } : {})); if (!ME.user) return;
  for (const k in S) if (k in USER) S[k] = ME.prefs[k] ?? USER[k]; else if (k in FOLDER) S[k] = ME.folder[k] ?? FOLDER[k];
  S.pair = ME.pair;
  const firstLang = Object.keys(C.langs || {})[0];
  if (!C.langs?.[target()]) {
    if (firstLang) return enter(native() + "-" + firstLang);
    throw new Error("На сервере ещё не подключён ни один язык");
  }
  document.documentElement.style.setProperty("--n", ""); draw();
}

/* ---------- окна: закрываются жестом вниз, «назад», Esc и нажатием мимо ---------- */
const sheets = [];
let afterClose = null, noteTimer;
function note(text) {
  const n = $("#note");
  clearTimeout(noteTimer);
  (sheets.at(-1) || document.body).append(n);
  n.textContent = text;
  noteTimer = setTimeout(() => n.textContent = "", 3000);
}
function sheet(title, ...body) {
  const d = h("dialog", { class: "sheet", "aria-label": title, tabindex: "-1" });
  const x = h("button", { class:"x bare", "aria-label":"Закрыть", onclick:()=>history.back() }, icon("close"));
  const head = h("header", "sheet-head", h("i", {class:"grip","aria-hidden":"true"}), h("h2", {}, title), x);
  const box = h("div", "body sheet-body", ...body);
  d.append(head, box);
  document.body.append(d);
  d.showModal(); d.focus(); sheets.push(d);
  history.pushState({sheet:sheets.length}, "");
  d.oncancel = e => { e.preventDefault(); history.back() };
  d.addEventListener("click", e => {
    if(e.target!==d) return;
    const b=d.getBoundingClientRect();
    if(e.clientX<b.left || e.clientX>b.right || e.clientY<b.top || e.clientY>b.bottom) history.back();
  });
  let y0 = null;
  head.onpointerdown = e => { if(e.target.closest("button")) return; y0=e.clientY; head.setPointerCapture(e.pointerId) };
  head.onpointermove = e => { if(y0!=null) d.style.transform = `translateY(${Math.max(0,e.clientY-y0)}px)` };
  head.onpointerup = head.onpointercancel = e => {
    if(y0==null) return;
    if(e.clientY-y0>80) history.back(); else d.style.transform="";
    y0=null;
  };
  return box;
}
function dismissSheets(depth=0) {
  while(sheets.length>depth) {
    const d=sheets.pop();
    if(d.contains($("#note"))) document.body.append($("#note"));
    d.close(); d.remove(); d.dispatchEvent(new Event("gone"));
  }
}
addEventListener("popstate", e => {
  if(!sheets.length) return route();
  dismissSheets(e.state?.sheet || 0);
  const then=afterClose;
  afterClose=null;
  if(then) then();
});
function closeAll(then) {
  if(sheets.length){afterClose=then; history.go(-sheets.length)}
  else if(then) then();
}
function jump(to) {
  const dest=to.startsWith("#")?to:"#"+to;
  closeAll(()=>{if(location.hash===dest) route(); else location.hash=dest});
}
const oops = e => sheet("Не получилось", h("p", {}, e.message || String(e)));
function sure(title,text,verb,act){
  const yes=h("button",{class:"main bad",onclick:()=>busy(yes,async()=>{await act();closeAll(route)})},verb);
  sheet(title,h("p",{},text),h("div","row",yes,h("button",{onclick:()=>history.back()},"Оставить")));
}
async function busy(b, f) { b.disabled = true; b.classList.add("busy"); try { return await f(); } catch (e) { oops(e); } finally { b.disabled = false; b.classList.remove("busy"); } }

/* ---------- звук ---------- */
const AC = () => { ctx ??= new AudioContext(); if (ctx.state === "suspended") ctx.resume(); return ctx; };
function wav(f32, sr = 16000) {
  const b = new DataView(new ArrayBuffer(44 + f32.length * 2)), s = (o, t) => [...t].forEach((c, i) => b.setUint8(o + i, c.charCodeAt(0)));
  s(0, "RIFF"); b.setUint32(4, 36 + f32.length * 2, true); s(8, "WAVEfmt "); b.setUint32(16, 16, true); b.setUint16(20, 1, true); b.setUint16(22, 1, true);
  b.setUint32(24, sr, true); b.setUint32(28, sr * 2, true); b.setUint16(32, 2, true); b.setUint16(34, 16, true); s(36, "data"); b.setUint32(40, f32.length * 2, true);
  f32.forEach((v, i) => b.setInt16(44 + i * 2, Math.max(-1, Math.min(1, v)) * 32767, true)); return new Blob([b], { type: "audio/wav" });
}
let one, playId=0;
async function play(url,from=0,to){
  const c=AC(), id=++playId;
  let b=await url;     // адрес, сам звук или обещание того и другого
  if(typeof b==="string"){
    const r=await fetch(at(b));
    if(!r.ok) throw new Error(await r.text() || "Нет записи");
    b=await r.arrayBuffer();
  }
  const buf=await c.decodeAudioData(b.slice(0));
  if(id!==playId) return;
  one?.stop();
  const s=one=c.createBufferSource();
  s.buffer=buf; s.connect(c.destination);
  const start=Math.max(0,from), duration=Math.max(0,Math.min(to ?? buf.duration,buf.duration)-start);
  quietClip(duration);
  s.start(0,start,duration);
  return new Promise(ok=>s.onended=()=>{
    if(s===one){one=null; quietClip(0)}
    ok();
  });
}
const ear=(url,text="",...cut)=>h("button",{
  class:"ear"+(text?"":" bare"),"aria-label":text || "Послушать",onclick:e=>{
    e.stopPropagation();
    const b=e.currentTarget;
    b.classList.add("on");
    play(typeof url==="function" ? url() : url,...cut).catch(oops).finally(()=>b.classList.remove("on"));
  }
},icon("play",20),text);
const bytes = s => Uint8Array.from(atob(s), x => x.charCodeAt(0)).buffer;
const sayUrl = (text, o = {}) => at("api/say", { lang: target(), voice: voice(), text, ...o });
const sampleUrl=(text,{v=0, slow=false}={})=>at("api/sample",{text,v,slow:slow?1:undefined});
// образец, записанный заранее; нет его — null: тогда читает синтез
const sampleOf=async(text,o)=>{ const r=await fetch(sampleUrl(text,o)).catch(()=>null); return r?.status===200 ? r.arrayBuffer() : null; };
const VENDOR = new URL("vendor/", document.baseURI).href, TAB = crypto.randomUUID();
function vadOptions(o) {     // пауза, по которой узнаём конец фразы, серверу не нужна: от неё оставляем треть секунды
  let rest=0;
  return { model: "v6", baseAssetPath: VENDOR, onnxWASMBasePath: VENDOR, preSpeechPadMs: 300, minSpeechMs: 250, positiveSpeechThreshold: .5, negativeSpeechThreshold: .35,
    submitUserSpeechOnPause: true, getStream: micStream, ...o,
    onFrameProcessed:(p,f)=>{rest=p.isSpeech<.35 ? rest+1 : 0; o.onFrameProcessed?.(p,f)},
    onSpeechEnd:a=>o.onSpeechEnd(rest>10 ? a.subarray(0,a.length-(rest-10)*512) : a) };
}
// Треть секунды тишины — скорее всего, фраза закончена: отдаём её серверу сразу, а сами ждём, не продолжишь ли. Ответ приходит на полсекунды раньше.
// Продолжишь — сервер начатое бросит. q() — что ещё ему сказать; null — сейчас не надо. Числа — кадры по 32 мс, как в vadOptions
function eager(o, q) {
  let buf=[], loud=0, quiet=0, sent=null;
  const take=()=>{ const x=sent; buf=[]; loud=quiet=0; sent=null; return x; };
  const send=extra=>{ const id=crypto.randomUUID(), all=new Float32Array(buf.length*buf[0].length); buf.forEach((f,i)=>all.set(f,i*f.length));
    return {id,ok:fetch(at("api/early",{id,tab:TAB,...extra}),{method:"POST",body:wav(all)}).then(async r=>(await r.text(),r.ok)).catch(()=>false)}; };
  return vadOptions({...o,
    onFrameProcessed:(p,f)=>{
      o.onFrameProcessed?.(p,f); if(!f) return;
      buf.push(f);
      if(p.isSpeech>=.5){loud++; quiet=0; sent=null}
      else if(!loud){if(buf.length>9) buf.shift()}
      else if(p.isSpeech<.35 && ++quiet===10 && loud>=7){const extra=q(); if(extra) sent=send(extra)}
    },
    onVADMisfire:()=>{take(); o.onVADMisfire?.()}, onSpeechEnd:a=>{const x=take(); o.onSpeechEnd(a,x)},
    ...(o.pauseStream && {pauseStream:async s=>{take(); return o.pauseStream(s)}})});
}
// реплика: отданную раньше называем по номеру, иначе — и если сервер её потерял — шлём запись
async function give(url, audio, x, init={}) {
  const to=at(url,{tab:TAB}), post=(q,body)=>fetch(at(to,q),{...init,method:"POST",body});     // папку и человека запоминаем сразу: пока ждём, их могли сменить
  const early=x && await Promise.race([x.ok,new Promise(r=>setTimeout(r,4000))]);
  const r=early && await post({early:x.id}); return r && r.status!==409 ? r : post({},audio);
}
// встроенный браузер может не ответить на запрос микрофона вовсе — тогда не молчим
const micStream = async () => {
  if(!navigator.mediaDevices) throw new Error("Permission: нет HTTPS");
  const audio={channelCount:1,echoCancellation:true,autoGainControl:true,noiseSuppression:true};
  let timer,expired=false;
  const limit=new Promise((_,no)=>{timer=setTimeout(()=>{expired=true; no(new Error("Permission: нет ответа"))},15000)});
  const stream=navigator.mediaDevices.getUserMedia({audio}).then(s=>{
    if(expired) s.getTracks().forEach(t=>t.stop());
    return s;
  });
  try{return await Promise.race([stream,limit])}finally{clearTimeout(timer)}
};
const LOST = "Нет связи с сервером";     // этими словами api() называет обрыв
const micDenied = e => /denied|NotAllowed/i.test(e.name + e.message);
const micError = e => /нет ответа|нет HTTPS/.test(e.message) ? "Браузер не дал микрофон. Если он спрашивает разрешение — нажми «Разрешить». Если нет — открой сайт в Chrome."
  : !micDenied(e) ? "Микрофон не включился: " + e.message
  : matchMedia("(display-mode: standalone)").matches ? "Открой Chrome → ⋮ → Настройки → Настройки сайтов → Микрофон, найди там репетитора, разреши и вернись сюда."
  : matchMedia("(pointer: coarse)").matches ? "Нажми значок слева от адреса → Разрешения → Микрофон → Разрешить и вернись сюда."
  : "Нажми значок слева от адреса сайта и включи микрофон.";
const micSheet = (e, again) => sheet(micDenied(e) ? "Микрофон запрещён" : "Микрофон не включился", h("p", {}, micError(e)), h("button", { class: "primary full", onclick: () => closeAll(again) }, "Попробовать снова"));
let rec;     // одна фраза с микрофона: Promise с записью; повторный вызов останавливает
async function listen(say, onlevel) {
  if (rec) { rec(); return null; }
  AC(); say("Включаю микрофон…"); let v;
  try {
    return await new Promise(async (ok, no) => {
      try {
        v=await vad.MicVAD.new(vadOptions({
          redemptionMs:1100,startOnLoad:true,onFrameProcessed:p=>onlevel?.(p.isSpeech),
          onSpeechStart:()=>say("Слушаю…"), onVADMisfire:()=>say("Слишком коротко, скажи ещё раз"),onSpeechEnd:a=>ok(wav(a))
        }));
        rec=async()=>{await v.pause();ok(null)};
        say("Говори");
      } catch(e){no(new Error(micError(e)))}
    });
  } finally { rec = null; v?.destroy(); }
}
function micButton(label, done, st) {     // кнопка «Сказать»: слушает до паузы и отдаёт запись
  const b=h("button",{class:"main mic",onclick:async()=>{
    try {
      const a=await listen(t=>{st.textContent=t;b.textContent="Стоп";b.classList.add("live")});
      st.textContent="";
      if(a) await busy(b,()=>done(a));
    } catch(e){st.textContent=e.message}
    finally{b.textContent=label;b.classList.remove("live")}
  }},label);
  return b;
}

/* ---------- маленькие части ---------- */
function seg(label, opts, value, on, cls = "") {     // полоска вариантов на обычных radio: работает и стрелками
  const name = "r" + Math.random().toString(36).slice(2), f = h("fieldset", "seg " + cls, h("legend", "sr", label));
  for (const [v, t, tip] of opts) f.append(h("label", { title: tip }, h("input", { type: "radio", name, value: v, checked: String(v) === String(value), onchange: () => on(v) }), h("span", {}, t))); return f;
}
function picks(label, opts, value, on) {     // список крупных вариантов: [значение, название, пояснение, справа]
  const name = "p" + Math.random().toString(36).slice(2);
  return h("fieldset", "picks", h("legend", "sr", label), opts.map(([v, t, d, r]) => h("label", {},
    h("input", { type: "radio", name, checked: String(v) === String(value), onchange: () => on(v) }), h("span", {}, h("b", {}, t), d && h("small", {}, d)), r && h("em", {}, r))));
}
const opt = (t, ...x) => h("div", "opt", h("div", {}, t), ...x);
const table = (head, rows) => h("div", "t", h("table", {}, h("tr", {}, head.map(x => h("th", {}, x))), rows.map(r => h("tr", {}, r.map(x => h("td", {}, x))))));
const grade = s => s >= 85 ? "good" : s >= 60 ? "mid" : "low", ball = s => s == null ? "" : h("span", { class: "ball " + grade(s), title: `Точность ${s} из 100` }, s);
const refocus = (box, label) => [...box.querySelectorAll("fieldset")].find(f => f.querySelector("legend").textContent === label)?.querySelector("input:checked")?.focus({ preventScroll: true });
const tint = c => C.langs[c]?.name || C.native[c] || c;

/* ---------- разделы ---------- */
const PAGES = { talk:"talk", sounds:"sounds", drill:"drill", words:"words", progress:"progress", more:"more", inside:"inside", me:"me-page", login:"gate", join:"gate" };
function pairButton(){
  const same=native()===target(), name=tint(native());
  return h("button",{class:"pair","aria-label":"Сменить языки",onclick:pairSheet},icon("globe",20),!same&&name,!same&&icon("right",16),h("b",{},tint(target())),icon("down",16));
}
function draw() {
  if(!C||!S.pair||!C.langs?.[target()]) return;
  fill($("#pair"), ...pairButton().childNodes);
  drawTalk();
}
function decodePart(part){
  if(!part) return;
  try {return decodeURIComponent(part)} catch {return part}
}
function route(){
  if(!ME) return;
  let [n, sub, word]=location.hash.slice(1).split("/");
  if(!Object.hasOwn(PAGES,n)) n="talk";
  if(!ME.user && n!=="join") n="login";
  if(ME.user && PAGES[n]==="gate") n="talk";
  if(n!=="talk" && T.active){
    if(n==="drill"){
      if(document.body.dataset.page==="talk"){
        T.returning=!T.paused;
        pauseTalk(); hideFix();
      }
    } else finish(true);
    document.body.classList.remove("on");
  }
  const page=$("#"+PAGES[n]);
  document.body.dataset.page=n;
  $$("main").forEach(m=>m.hidden=m!==page);
  $("#dock").hidden=n!=="talk";
  $("#top").hidden=PAGES[n]==="gate"||n==="drill";
  const tab=n==="inside"||n==="me"?"more":n;
  $$("#tabs a").forEach(a=>a.hash==="#"+tab?a.setAttribute("aria-current","page"):a.removeAttribute("aria-current"));
  scrollTo(0,0);
  const render={words:window.wordsPage, progress:window.progressPage, sounds:window.soundsPage, drill:window.drillPage,
    more:window.morePage, inside:window.insidePage, me:window.mePage, login:window.gatePage, join:window.gatePage}[n];
  if(n==="talk"){
    drawTalk();
    if(T.returning){
      T.returning=false;
      setTimeout(()=>{if(T.active && !page.hidden) call()},0);
    }
    else if(ME.user && !T.active) loadToday();
    return;
  }
  if(render) T.releasing.then(()=>{
    if(!page.hidden) return render(decodePart(sub),decodePart(word));
  }).catch(oops);
  else if(n==="more") fill(page,h("a",{href:"#inside"},"Устройство"),h("a",{href:"#me"},"Профиль"));
  else fill(page,h("p","wait","Раздел готовится"));
}
function pairSheet(){
  let [n,t]=[native(),target()];
  const b=sheet("Языки");
  const go=()=>closeAll(async()=>{
    try {await enter(n+"-"+t);route()}
    catch(e){oops(e)}
  });
  const folder=f=>{
    const [a,c]=f.pair.split("-");
    return h("li",{},h("button",{"aria-pressed":f.pair===S.pair,disabled:!C.langs[c],onclick:()=>{[n,t]=[a,c];go()}},
      h("b",{},a===c?tint(c):`${tint(a)} → ${tint(c)}`),
      h("small",{},`${plural(f.words,"слово","слова","слов")}, ${plural(f.said,"запись","записи","записей")}`)));
  };
  const paint=()=>fill(b,
    opt("Родной язык",seg("Родной язык",Object.entries(C.native),n,v=>{n=v;paint();refocus(b,"Родной язык")},"chips")),
    opt("Учу",seg("Учу",Object.entries(C.langs).map(([k,v])=>[k,v.name]),t,v=>{t=v;paint();refocus(b,"Учу")},"chips")),
    h("p","dim",n===t ? "Поработаем над произношением на родном языке." : "Говори на обоих языках. Поправлю только тот, который учишь."),
    h("button",{class:"primary",disabled:n+"-"+t===S.pair,onclick:go},n+"-"+t===S.pair ? "Эта папка открыта" : "Открыть"),
    ME.folders.length>1 && h("div",{},h("h3",{},"Твои папки"),h("p","dim","У каждой пары свои слова, записи и настройки."),h("ul","folders",ME.folders.map(folder))));
  paint();
}
async function start() {
  $$("[data-icon]").forEach(a=>a.prepend(icon(a.dataset.icon,25)));
  try {
    ME = await api("api/me"); if (!ME.user) { route(); document.body.dataset.ready = 1; return; }
    [C, Q] = await Promise.all([api("api/config"), fetch("quality.json").then(r => r.ok ? r.json() : {}).catch(() => ({}))]); await enter();
  } catch (e) {
    $$("main").forEach(m => m.hidden = m.id !== "talk");
    $("#session").hidden = true; $("#hero").hidden = false;
    $("#dock").hidden = $("#top").hidden = true; addEventListener("online", () => location.reload()); document.body.dataset.ready = 1;
    $("#hero").classList.add("offline","sun");
    fill($("#hero"),radio("home"),h("h1",{},"Нет связи"),
      h("p",{},"Репетитору нужен интернет. Когда появится связь, страница откроется сама."),
      e.message!=="Нет связи с сервером" && h("p","dim",e.message),
      h("button",{class:"primary",onclick:()=>location.reload()},"Попробовать снова"));
    return;
  }
  $("#call").onclick=call;
  $("#fixes").onclick=summary;
  $("#pair").onclick=pairSheet;
  $("#addword").onclick=()=>addSheet();
  $("#tune").onclick=$("#cost").onclick=talkSettings;
  $("#pause").onclick=()=>T.paused ? call() : pauseTalk();
  $("#stop").onclick=()=>finish();
  state("off"); route(); document.body.dataset.ready=1;
}
addEventListener("pagehide", () => { if (Object.keys(dirty).length) navigator.sendBeacon(at("api/prefs"), JSON.stringify(dirty)); });
addEventListener("DOMContentLoaded", start);
if ("serviceWorker" in navigator && location.protocol === "https:") {
  navigator.serviceWorker.register("sw.js", { updateViaCache: "none" }).catch(() => {});
  // поиск речи весит 6 МБ: докачиваем тихо, пока человек осматривается, — тогда первое «Начать» не ждёт сети
  navigator.serviceWorker.ready.then(async () => { if (!navigator.connection?.saveData) for (const f of ["ort-wasm-simd-threaded.wasm", "silero_vad_v6.onnx"])
    if (!await caches.match(VENDOR + f)) await fetch(VENDOR + f, { priority: "low" }).then(r => r.blob()); }).catch(() => {});
}
