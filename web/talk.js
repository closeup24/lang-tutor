"use strict";
/* Разговор и разбор произношения. Нажатие на слово ведёт к записи, звукам и тренировке. */
const L = (p, c) => C.langs[c]?.letters[p] || p;
const noticed = (r, max = S.pick) => r.issues.filter(q => q.level <= max);
const hear = (r, w, src) => play(src || "api/wav/" + r.id, (w.phones[0]?.start || .05) - .05, w.phones.length ? w.phones.at(-1).end + .08 : undefined);
const phones = (w, c) => h("span", "ph", w.phones.map(p => h("span", {
  class:w.stress && p.want.startsWith("ˈ") ? w.stress.verdict : p.verdict,
  style:`flex-grow:${Math.max(1, Math.round((p.end - p.start) * 20))}`
}, L(p.want,c), p.verdict!=="ok" && h("small",{},p.heard==="∅" ? "нет" : L(p.heard,c)))));
const lit = t => t.split(/([\p{L}\u0301][\p{L}\p{M}'’-]*)/u).map(x => /^\p{L}/u.test(x) ? h("button", "w", x) : x);
function marked(r, text, max, src) {
  const p = h("p", {class:"text", lang:r.lang}), bad = new Map(noticed(r,max).map(q=>[q.i,q]));
  let i=0;
  const low=text.toLowerCase();
  r.words.forEach((w,n)=>{
    const k=low.indexOf(w.text.toLowerCase(),i);
    if(k<0) return;
    const t=text.slice(k,k+w.text.length), q=bad.get(n);
    p.append(...lit(text.slice(i,k)),h("button", {class:q ? q.red ? "error" : "maybe" : "clear", onclick:()=>wordSheet(r,n,max,src)}, t));
    i=k+w.text.length;
  });
  p.append(...lit(text.slice(i)));
  return p;
}
const stepName = bad => {
  const k=C.picks.findIndex(p=>bad>=p.at);
  return k<0 ? "ни на одной ступени" : k ? `на ступени «${C.picks[k].name}» и строже` : "на любой ступени";
};
function gauge(q) {
  return h("div","gauge",h("span",{},"Серьёзность ",h("b",{},q.bad)," из 100"),
    h("div","scale",h("i",{style:`width:${q.bad}%`}),C.picks.map(p=>h("u",{style:`left:${p.at}%`}))),
    h("small",{},`Замечаю ${stepName(q.bad)}.`+(q.habit>0?" Эта ошибка повторяется.":q.habit<0?" Обычно этот звук у тебя верный.":"")));
}
const fact = (r,q) => h("div","fact",h("p",{},h("b",{},q.word)," — ",q.text,q.red?"":" (возможно)"),q.tip && h("p","dim",q.tip),gauge(q));
const drillHref = (sound,word) => typeof soundLink==="function" ? soundLink(sound,word) : "#drill/"+encodeURIComponent(sound)+(word ? "/"+encodeURIComponent(word) : "");
function practice(r,q,cls="primary") {
  if(!q?.drill || r.lang!==target()) return null;
  return h("button",{class:cls,onclick:()=>jump(drillHref(q.drill,q.word))},icon("repeat"),"Повторить");
}
function contrast(r,q){
  if(q.kind==="stress") {
    const spoken=q.text.split("прозвучало ")[1];
    return [spoken || `слог ${q.heard}`,q.show || `слог ${q.want}`];
  }
  return [q.heard==="∅" ? "пропуск" : L(q.heard,r.lang),L(q.want,r.lang)];
}
async function modelWord(r,w) {
  return play(r.lang===target() && await sampleOf(w.text) || sayUrl(w.text,{lang:r.lang,voice:voice(r.lang)}));
}
// Запись остаётся в памяти страницы даже с выключенным журналом. Столбики совпадают с отрезками слов в разборе.
function spokenWave(samples,audio,r){
  const step=Math.max(1100,Math.ceil(samples.length/84)), peaks=[], ranges=[];
  for(const q of noticed(r)){
    const p=r.words[q.i].phones;
    if(p.length) ranges.push([p[0].start,p.at(-1).end,q.red]);
  }
  for(let i=0;i<samples.length;i+=step){
    let v=0;
    for(let k=i;k<Math.min(samples.length,i+step);k+=4) v=Math.max(v,Math.abs(samples[k]));
    peaks.push(v);
  }
  const top=Math.max(.02,...peaks);
  return h("button",{class:"wave","aria-label":"Послушать запись",onclick:async()=>play(await audio.arrayBuffer()).catch(oops)},
    peaks.map((v,i)=>{
      const time=(i+.5)*step/16000, range=ranges.find(([a,b])=>time>=a && time<=b);
      return h("i",{class:range ? range[2] ? "error" : "maybe" : "",style:`height:${Math.max(4,36*Math.sqrt(v/top))}px`});
    }));
}
function accent(value){
  const i=value.indexOf("\u0301");
  if(i>0) return [value.slice(0,i-1),h("em",{},value.slice(i-1,i+1)),value.slice(i+1)];
  return h("em",{},value);
}
function compareWord(r,w,q,src){
  const [a,b]=q ? contrast(r,q) : [w.text,w.text];
  function part(kind,label,value,listen) {
    const b=h("button",{class:"compare-part "+kind,onclick:()=>busy(b,listen)},
      h("span",{},icon("play",18),label),h("strong",{lang:r.lang},q ? accent(value):value));
    if(value.length>5) b.classList.add("long");
    return b;
  }
  return h("div","compare",part(q?"error":"","У тебя",a,()=>hear(r,w,src)),icon("right",23),part("correct","Образец",b,()=>modelWord(r,w)));
}
function wordSheet(r,n,max=S.pick,src) {
  const w=r.words[n], qs=noticed(r,max).filter(q=>q.i===n).sort((a,b)=>b.bad-a.bad), q=qs[0];
  const title=q?.show || w.text;
  const box=sheet(title,compareWord(r,w,q,src),
    q?.tip && h("p","hint-text",q.tip),
    practice(r,q),h("div","row between",phones(w,r.lang),ball(w.score)),
    h("small","dim","Сверху нужные звуки. Под ними — что услышал репетитор."),
    h("div","row",h("button",{class:"soft",onclick:()=>addSheet(w.text,r.text,r.lang)},icon("save",20),"В словарь"),
      h("button",{class:"soft",onclick:e=>second(e.currentTarget,r,w)},icon("ear",20),"Второе мнение")),
    h("p",{class:"second",hidden:true}));
  if(q) box.append(h("details","word-facts",h("summary",{},"Почему здесь поправка"),qs.map(x=>fact(r,x))));
}
async function second(b,r,w) {
  const p=b.closest("dialog").querySelector(".second"), [caught,nag]=Q.models?.listen?.[C.second]?.[r.lang] || [];
  const same=x=>x.normalize("NFD").replace(/\u0301/g,"").normalize("NFC").replace(/[^\p{L}]/gu,"").toLowerCase();
  b.disabled=true; p.hidden=false; p.textContent="Слушает другая модель…";
  try {
    const d=await api(at("api/second",{lang:r.lang,text:r.text,...(r.turn ? {turn:r.turn} : {id:r.id})}),{});
    const hit=d.word && same(d.word)===same(w.text);
    fill(p,h("b",{},d.name),hit ? ` тоже слышит здесь ошибку. У неё вышло «${d.heard || d.word}».` :
      d.word ? ` здесь ошибки не слышит, зато нашла её в слове «${d.word}».` : " ошибки во фразе не слышит.",
      caught && h("small",{},` На экзамене она находит ${caught}% ошибок и зря ругает ${nag}% верных фраз.`));
  } catch(e){p.textContent=e.message; b.disabled=false}
}

/* Запись, перебивание и ответ по кусочкам. У паузы и перехода в упражнение остаётся один и тот же сеанс. */
const T = {
  vad:null, active:false, paused:false, bgPaused:false, bgTimer:0, bgMs:30000, returning:false, open:0, sid:crypto.randomUUID(), abort:null, srcs:[], at:0, ends:[], cut:null, turn:0,
  speaking:false, bye:false, rows:[], usd:0, start:0, elapsed:0, correction:null, muted:0, releasing:Promise.resolve()
};
const WORDS={mic:"Включаю микрофон…",listen:"Слушаю",hear:"Слышу тебя",think:"Думаю",speak:"Говорю",pause:"Пауза",fix:"Поправка"};
const loud=x=>document.body.style.setProperty("--lvl",x.toFixed(2));
function state(s,msg) {
  const body=document.body;
  if(body.dataset.state===s && !msg) return;
  body.dataset.state=s;
  if(s==="off") return;
  const kind=({hear:"listen",mic:"think",pause:"home"})[s] || s;
  const pic=$(".stage .radio"), cls=({listen:"sun",think:"lilac",speak:"mint",fix:"sky",home:"neutral"})[kind];
  $(".studio").className="studio "+cls;
  if(!pic) $(".stage").prepend(radio(kind));
  else if(!pic.classList.contains(kind)) pic.replaceWith(radio(kind));
  if(s==="fix") {
    const label=$(".stage .radio text");
    if(label) label.textContent=T.glyph || "!";
  }
  $("#state").textContent=msg || WORDS[s];
  $("#hint").textContent=({listen:"Говори, когда будешь готов",speak:"Можно перебить",pause:"Микрофон выключен",fix:"Можно сразу ответить"})[s] || "";
}
function rest() {
  if(!T.active) return state("off");
  if(T.paused) return state("pause");
  if(T.correction) return state("fix",T.correction);
  state(T.vad ? "listen" : "mic");
}
function hideFix(){
  T.correction=null;
  $("#log").hidden=false;
  $("#fix").hidden=true;
  if(!T.speaking && !T.abort) rest();
  follow();
}
function showFix(r,q) {
  const w=r.words[q.i];
  T.glyph=q.kind==="stress" ? q.show?.match(/\p{L}\u0301/u)?.[0] || "´" : L(q.want,r.lang);
  T.correction=q.kind==="stress" ? "Ударение" : contrast(r,q).join(" → ");
  $("#log").hidden=true;
  $("#fix").hidden=false;
  const both=practice(r,q);
  const phrase=h("button",{class:"my-phrase",onclick:()=>wordSheet(r,q.i)},h("b",{lang:r.lang},q.word),icon("next",19));
  fill($("#fix"),phrase,compareWord(r,w,q),
    h("p","tip-text",(q.red ? "" : "Возможно, ")+(q.tip || q.text)),
    h("div","fix-links",h("button",{class:"soft",onclick:hideFix},icon("chat",20),"К беседе"),
      both || h("button",{class:"soft",onclick:()=>wordSheet(r,q.i)},icon("ear",20),"Разобрать")));
  if(!T.paused) state("fix",T.correction);
  $(".log").scrollTop=0;
}
function interrupt(){
  if(!T.abort && !T.speaking) return;
  T.cut=T.ends.filter(t=>t && t<=AC().currentTime+.15).length;
  T.turn++; T.abort?.abort(); T.abort=null;
  T.srcs.forEach(s=>{s.onended=null; s.stop()});
  T.srcs=[]; T.speaking=false; loud(0);
  $("#log").lastElementChild?.classList.add("cut");
}
let out;
function pulse(){
  if(!T.speaking) return;
  const a=new Float32Array(out.fftSize);
  out.getFloatTimeDomainData(a);
  loud(volume(a));
  requestAnimationFrame(pulse);
}
function volume(a) {
  let energy=0;
  for(const v of a) energy+=v*v;
  return Math.min(1,Math.sqrt(energy/a.length)*8);
}
function afterSpeech(){
  if(T.srcs.length) return;
  T.speaking=false; loud(0);
  if(!T.abort && T.active) T.bye ? finish() : rest();
}
function chunk(e,keep) {
  const c=AC(), i16=new Int16Array(bytes(e.pcm)), f=c.createBuffer(1,i16.length,e.sr), d=f.getChannelData(0);
  for(let i=0;i<i16.length;i++) d[i]=i16[i]/32768;
  if(!out){out=c.createAnalyser();out.fftSize=512;out.connect(c.destination)}
  const s=c.createBufferSource(); s.buffer=f; s.connect(out);
  T.at=Math.max(T.at,c.currentTime+.06); s.start(T.at); T.at+=f.duration;
  T.ends[e.i]=T.at; T.srcs.push(s); keep.push(f);
  if(!T.speaking){T.speaking=true; pulse()}
  if(!T.correction) state("speak");
  s.onended=()=>{T.srcs=T.srcs.filter(x=>x!==s);afterSpeech()};
}
async function again(bufs) {
  const all=new Float32Array(bufs.reduce((n,b)=>n+b.length,0));
  let i=0;
  for(const f of bufs){all.set(f.getChannelData(0),i);i+=f.length}
  return play(await wav(all,bufs[0].sampleRate).arrayBuffer());
}
function quietClip(seconds){
  if(!T.active) return;
  if(seconds>0) interrupt();
  T.muted=performance.now()+seconds*1000+240;
  rest();
}
$(".log").onscroll=e=>e.currentTarget.classList.toggle("scrolled",e.currentTarget.scrollTop>14);
function follow(){
  const log=$(".log");
  if(!T.correction) log.scrollTop=log.scrollHeight;
}
const replay=(title,playIt)=>{
  const b=h("button",{class:"round","aria-label":title,onclick:()=>busy(b,playIt)},icon("play",20));
  return b;
};
async function turn(f32,hello=false,early){
  const id=++T.turn, row={mode:S.mode,r:null,sec:f32?f32.length/16000:0}, bufs=[], log=$("#log");
  const mine=h("div",{},h("strong",{},"Ты")), their=h("div",{},h("strong",{},"Репетитор"));
  const me=h("article","line me",mine), bot=h("article","line reply bot",their);
  let mt=h("p","wait","Слушаю запись…"), bt=h("p","text"), tr=h("p","translation tr"), shown="", said=false, nextFix=null;
  const lang=target(), audio=f32 && wav(f32);
  if(!hello){
    T.rows.push(row);
    mine.append(mt); me.append(replay("Послушать себя",async()=>play(await audio.arrayBuffer())));
    log.append(me);
  }
  their.append(bt,tr);
  const put=()=>{if(!bot.isConnected) log.append(bot)};
  state("think"); T.at=0; T.ends=[]; T.abort=new AbortController(); follow();
  const q={sid:T.sid,mode:S.mode,pick:S.pick,rate:S.rate,scene:S.scene,level:S.level,log:+S.log,stt:chosen("stt").id,
    guess:S.guess,talk:S.talk,["voice."+lang]:voice(),hello:hello?1:null,cut:T.cut};
  T.cut=null;
  let gotDone=false, netDrop=false, stall=0;
  const arm=()=>{clearTimeout(stall); stall=setTimeout(()=>{netDrop=true; T.abort?.abort()},25000)};
  const onOff=()=>{netDrop=true; T.abort?.abort()};
  addEventListener("offline",onOff); arm();
  try {
    const r=await give(at("api/turn",q),audio || new Blob([]),early,{signal:T.abort.signal});
    if(!r.ok) throw new Error(await r.text() || `Сервер ответил ${r.status}`);
    const rd=r.body.pipeThrough(new TextDecoderStream()).getReader();
    let buf="";
    for(;;){
      arm();
      const {value,done}=await rd.read();
      if(done) break;
      const lines=(buf+value).split("\n"); buf=lines.pop();
      for(const line of lines){
        if(id!==T.turn) return;
        if(!line.trim()) continue;
        const e=JSON.parse(line);
        if(e.t==="heard"){
          mt.className="text"; mt.lang=lang;
          fill(mt,...lit(e.text)); row.text=e.text; row.raw=e.raw;
          if(e.raw) mine.append(h("p","raw",`Услышал «${e.raw}»`));
        }
        if(e.t==="assess"){
          row.r=e.data;
          row.wave=spokenWave(f32,audio,e.data);
          mt.replaceWith(marked(e.data,row.text || e.data.text));
          const z=noticed(e.data).sort((a,b)=>b.rank-a.rank || b.bad-a.bad);
          nextFix=z[0];
          if(nextFix) mine.append(h("button",{class:"issue-link",onclick:()=>showFix(e.data,nextFix)},
            icon("ear",18),nextFix.word," · ",nextFix.text,z.length>1 && ` +${z.length-1}`));
          count();
        }
        if(e.t==="set") heed(e.set);
        if(e.t==="audio"){
          put();
          if(e.text && !said){bt.lang=target(); bt.textContent=shown=(shown+" "+e.text).trim()}
          chunk(e,bufs);
        }
        if(e.t==="say"){
          put(); said=true; bt.lang=target();
          const a=e.after || 0,z=a+(e.fix || 0);      // поправка бывает и посреди ответа
          fill(bt,...lit(e.text.slice(0,a)),z>a ? h("b",{},...lit(e.text.slice(a,z))) : "",...lit(e.text.slice(z)));
          if(e.fix && nextFix && ["fix","drill"].includes(row.mode)) showFix(row.r,nextFix);
        }
        if(e.t==="notes" && e.text){tr.textContent=e.text;tr.hidden=!S.tr;row.tr=true}
        if(e.t==="error"){
          gotDone=true; put(); if(!row.text) mt.remove();
          const parts=e.text.split(/(openrouter\.ai\/\S+)/).map(x=>x.startsWith("openrouter.ai/") ? h("a",{href:"https://"+x,target:"_blank",rel:"noopener"},x) : x);
          their.append(h("p","trouble",...parts));
          if(T.correction) hideFix();
        }
        if(e.t==="done"){
          gotDone=true;
          if(e.empty){me.remove(); if(!hello) T.rows.pop()}
          else if(e.ms){
            Object.assign(row,e); T.usd+=e.usd || 0; T.last=row;
            if(row.r && row.turn) row.r.turn=row.turn;
            put(); drawCost();
            if(bufs.length) bot.append(replay("Послушать ответ",()=>again(bufs)));
            their.append(tools(row,hello));
          }
        }
        follow();
      }
    }
    if(!gotDone && id===T.turn) { netDrop=true; throw new Error("Связь прервалась"); }
  } catch(e){
    if((e.name!=="AbortError" || netDrop) && id===T.turn){
      if(!row.text) mt.textContent="Запись не дошла";
      put();
      const msg=!navigator.onLine || netDrop || /Failed to fetch|network|Load failed|Нет связи/i.test(e.message)
        ? "Связь прервалась, ответ не дошёл." : "Нет ответа. "+e.message;
      const retry=h("button",{class:"outline retry-btn",onclick:()=>{
        me.remove(); bot.remove();
        const k=T.rows.indexOf(row); if(k>=0) T.rows.splice(k,1);
        turn(f32,hello);
      }},icon("repeat",18),"Ещё раз");
      their.append(h("p","trouble",msg),retry);
      hideFix();
    }
  } finally {
    clearTimeout(stall); removeEventListener("offline",onOff);
    if(id===T.turn){T.abort=null;afterSpeech()}
  }
}

/* Под ответом — перевод и кнопка подробностей. Все отметки привязаны к номеру реплики в журнале. */
function tools(row,hello) {
  const tr=h("button",{class:"translate",onclick:()=>{
    set({tr:!S.tr});
    $$("#log .tr").forEach(p=>p.hidden=!S.tr);
    $$("#log .translate").forEach(b=>b.setAttribute("aria-pressed",S.tr));
  },"aria-pressed":S.tr},"Перевод");
  return h("div","tools",row.tr && tr,h("button",{onclick:()=>detailsTalk(row,hello),"aria-label":"Время, цена и отметки"},icon("more",21),
    (row.ms["первый звук"] ? num(row.ms["первый звук"]/1000,1)+" с · " : "")+usd(row.usd || 0)));
}
function detailsTalk(row,hello) {
  const flag=(mark,word)=>api("api/mark/"+row.turn,{mark,word});
  const mark=(label,code)=>{
    const b=h("button",{class:"soft",onclick:()=>busy(b,async()=>{
      await flag(code); b.replaceWith(h("span","dim","Отмечено · "+label));
    })},label);
    return b;
  };
  const missed=h("button",{class:"soft",onclick:()=>{
    const box=sheet("Где пропустил ошибку?",h("p",{},"Выбери слово, которое ты произнёс неверно."));
    box.append(h("div","row",[...row.r.words.map(w=>w.text),"вся фраза"].map(w=>h("button",{onclick:e=>busy(e.currentTarget,async()=>{
      await flag("пропустил ошибку",w);
      missed.replaceWith(h("span","dim","Отмечено · "+w)); history.back();
    })},w))));
  }},"Пропустил ошибку");
  sheet("О реплике",row.wave,row.r && h("p",{},`Точность ${row.r.score} из 100`),
    row.turn && h("div","row",!hello && row.r && missed,row.r && noticed(row.r).length>0 && mark("Лишняя поправка","зря"),mark("Ответ не о том","не то")),
    typeof timeline==="function" && timeline(row,null),h("p","dim",`Ноль — миг, когда ты замолчал. Реплика стоила ${usd(row.usd || 0)}, весь разговор — ${usd(T.usd)}.`));
}
async function heed(d) {
  const {voice:v,end,lang,...x}=d;
  if(end) T.bye=true;
  if(v) x.voice=v;
  try {
    if(lang){
      await flush(); S.pair=native()+"-"+lang;
      await api("api/prefs",{user:{pair:S.pair}}); ME=await api("api/me");
      for(const k in FOLDER) if(!(k in x)) S[k]=ME.folder[k] ?? FOLDER[k];
    }
    set(x);
    if(!end) note(lang ? "Теперь "+tint(lang).toLowerCase() : "Настройки изменены");
  } catch(e){oops(e)}
}
function mistakes(rows=T.rows,max=S.pick) {
  const m=new Map();
  for(const t of rows) if(t.r) for(const q of noticed(t.r,max)){
    const k=t.r.lang+q.word.toLowerCase()+q.kind, x=m.get(k) || {q,r:t.r,n:0,src:t.src};
    x.n++;
    if(q.bad>x.q.bad) Object.assign(x,{q,r:t.r,src:t.src});
    m.set(k,x);
  }
  return [...m.values()].sort((a,b)=>b.n*30+b.q.bad-a.n*30-a.q.bad);
}
function count(){
  const n=mistakes().length,b=$("#fixes");
  b.hidden=!n; fill(b,icon("ear",20),String(n)); b.setAttribute("aria-label","Показать поправки · "+n);
}
function mistakeList(z){
  return h("ol","mistakes",z.map(({q,r,n,src})=>h("li",{},
    h("button",{class:"row-link",onclick:()=>wordSheet(r,q.i,Math.max(q.level,S.pick),src)},h("span","stack",
      h("strong",{lang:r.lang},q.word,n>1 && ` ×${n}`),h("small",{},q.text)),icon("next")),
    h("div","row",h("button",{class:"ear",onclick:()=>hear(r,r.words[q.i],src).catch(oops)},icon("play",17),"Я"),
      h("button",{class:"ear",onclick:()=>modelWord(r,r.words[q.i]).catch(oops)},icon("play",17),"Образец"),
      h("button",{class:"bare","aria-label":"В словарь",onclick:()=>addSheet(q.word,r.text,r.lang)},icon("save",20)),practice(r,q,"ear")))));
}
function summary(){
  const z=mistakes(),n=T.rows.length,ms=T.elapsed+(T.start ? Date.now()-T.start : 0), scores=T.rows.filter(t=>t.r).map(t=>t.r.score);
  const time=ms<60000 ? plural(Math.floor(ms/1000),"секунда","секунды","секунд") : plural(Math.round(ms/60000),"минута","минуты","минут");
  const box=sheet(T.active ? "Что поправить" : "Как поговорили",
    h("p","dim",`${plural(n,"реплика","реплики","реплик")} · ${time} · ${usd(T.usd)}`),
    scores.length>0 && h("p",{},`Точность в среднем ${Math.round(scores.reduce((a,b)=>a+b,0)/scores.length)} из 100. Придирчивость — «${C.picks[S.pick].name}».`),
    !T.active && h("button",{class:"primary",onclick:()=>closeAll(call)},icon("mic"),"Продолжить"),
    z.length ? mistakeList(z) : h("p",{},scores.length ? "На этой ступени всё чисто." : "Пока нет фраз для разбора."));
  if(!T.active) box.append(h("button",{class:"soft",onclick:()=>closeAll(()=>fresh())},"Начать с чистого листа"));
}
function pauseTalk(){
  T.paused=true; T.open++; T.bye=false;
  if(T.start){T.elapsed+=Date.now()-T.start; T.start=0}
  interrupt(); loud(0);
  const v=T.vad; T.vad=null;
  playId++; one?.stop();
  if(v) T.releasing=Promise.resolve(v.destroy()).catch(()=>{});
  if(T.active) {rest(); drawTalk()}
  return T.releasing;
}
function finish(quiet=false){
  T.active=false; T.returning=false;
  const wait=pauseTalk();
  hideFix(); state("off"); drawTalk(); loadToday();
  if(!quiet && T.rows.length) summary();
  if(document.body.dataset.page==="talk") $("#call").focus({preventScroll:true});
  return wait;
}
async function call(){
  if(T.active && !T.paused) return;
  if(!ME.keys.OPENROUTER_API_KEY) return jump("sounds");
  clearTimeout(T.bgTimer); T.bgPaused=false;
  const rev=++T.open;
  AC(); T.active=true; T.paused=false; T.muted=0; drawTalk(); state("mic");
  $("#stop").focus({preventScroll:true});
  const live=()=>rev===T.open && T.active && !T.paused && performance.now()>T.muted;
  let ignore=false;
  try {
    await T.releasing;
    if(rev!==T.open) return;
    const v=await vad.MicVAD.new(eager({
      redemptionMs:Math.max(400,S.pause*1000),startOnLoad:true,submitUserSpeechOnPause:false,
      onFrameProcessed:(p,frame)=>{if(live() && !T.speaking) loud(frame ? volume(frame) : p.isSpeech)},
      onSpeechStart:()=>{ignore=!live()},
      onSpeechRealStart:()=>{if(!ignore && live()){interrupt(); hideFix(); state("hear")}},
      onVADMisfire:()=>{if(live() && !T.speaking && !T.abort) rest()},
      onSpeechEnd:(a,early)=>{if(!ignore && live()){interrupt(); hideFix(); turn(a,false,early)}}
    },()=>!ignore && live() ? {stt:chosen("stt").id} : null));
    if(rev!==T.open) return v.destroy();
    T.vad=v; T.start=Date.now(); drawTalk();
    if($("#log").children.length) {rest(); follow()} else turn(null,true);
  } catch(e){
    if(rev!==T.open) return;
    finish(true); sheet("Микрофон",h("p",{},micError(e)),h("button",{class:"primary",onclick:()=>closeAll(call)},"Попробовать снова"));
  }
}
function fresh(quiet){
  api("api/reset?sid="+T.sid,{}).catch(()=>{});
  Object.assign(T,{sid:crypto.randomUUID(),rows:[],usd:0,start:0,elapsed:0,cut:null,last:null});
  fill($("#log")); count();
  if(!quiet){state("off"); draw()}
}
$("#log").addEventListener("click",e=>{
  if(!e.target.matches(".w")) return;
  const p=e.target.closest("p"); addSheet(e.target.textContent,p.textContent,p.lang);
});

/* Вкладка в фоне: отпускаем микрофон и сами не включаем при возврате. */
document.addEventListener("visibilitychange",()=>{
  if(document.hidden){
    if(T.active && !T.paused){
      clearTimeout(T.bgTimer);
      T.bgTimer=setTimeout(()=>{
        if(document.hidden && T.active && !T.paused){ T.bgPaused=true; pauseTalk(); }
      },T.bgMs);
    }
  } else {
    clearTimeout(T.bgTimer); T.bgTimer=0;
    if(T.bgPaused && T.active && T.paused){
      T.bgPaused=false;
      note("Микрофон выключен, пока вкладка была в фоне. Нажми «Продолжить».");
      if($("#hint")) $("#hint").textContent="Нажми «Продолжить», чтобы включить микрофон";
    } else if(T.active && !T.paused && ctx?.state==="suspended"){
      ctx.resume().catch(()=>{});
    }
  }
});
addEventListener("pagehide",()=>{ clearTimeout(T.bgTimer); if(T.vad) pauseTalk(); });

/* Главная и доступные в любой момент настройки. */
function settingsBar(root) {
  const mode=S.mode==="scene" ? "Сценка · "+C.scenes[S.scene].name : C.modes[S.mode][0];
  const add=(label,value,onclick)=>h("button",{class:"setting",onclick},h("span",{},label),h("b",{},value,icon("down",17)));
  if(root.children.length){
    root.firstElementChild.querySelector("b").firstChild.nodeValue=mode;
    root.lastElementChild.querySelector("b").firstChild.nodeValue=C.picks[S.pick].name;
  } else fill(root,add("Режим",mode,modeSheet),add("Придирчивость",C.picks[S.pick].name,pickSheet));
}
async function repeatToday(e){
  if(e.altKey || e.ctrlKey || e.metaKey || e.shiftKey) return;
  e.preventDefault();
  const link=e.currentTarget;
  if(link.classList.contains("busy")) return;
  await busy(link,async()=>{
    const due=(await api("api/words")).filter(w=>w.ready);
    if(!link.isConnected || $("#talk").hidden) return;
    if(!due.length) return jump("words");
    review(due);
    sheets.at(-1)?.addEventListener("gone",loadToday,{once:true});
  });
}
function shortcuts(data){
  const s=data?.sound, w=data?.words, paid=!!ME?.keys?.OPENROUTER_API_KEY;
  const ribbon=(color,href,art,title,subtitle,onclick)=>h("a",{class:"ribbon "+color,href,onclick},
    h("div",{},art,h("span","stack",h("strong",{},title),h("small",{},subtitle)),icon("right",25)));
  const coin=s && typeof letter==="function" ? letter(s.letter,s.level,{size:66,color:"mint"}) : drawing("cup");
  const cards=drawing("cards");
  cards.querySelector("text").textContent=({cs:"č",ru:"я",uk:"ї",en:"a",es:"ñ"})[target()] || "а";
  const first=paid
    ? ribbon("mint",s ? drillHref(s.id,s.word) : "#sounds",coin,s ? s.id==="stress" ? "Ударение" : `Тренировать «${s.letter}»` : "Тренировка звуков",
        s ? [s.word,s.tr || s.why].filter(Boolean).join(" · ") : "Выбери звук и скажи вслух")
    : ribbon("sky","#inside/models",drawing("gears"),"Модели и цены","Как устроен репетитор · от $0,11/ч");
  fill($(".shortcuts"),
    first,
    ribbon("lilac","#words",cards,w?.n ? "Повторить "+plural(w.n,"слово","слова","слов") : "Мои слова",
      w?.list?.length ? w.list.join(", ") : "Словарь и карточки", w?.n ? repeatToday : null));
}
let lastPair="", lastPaid=null, todayRequest=0, todayData=null;
async function loadToday(){
  if(!ME?.user || T.active) return;
  const i=++todayRequest;
  const data=await api("api/today").catch(()=>null);
  if(i===todayRequest && ME?.user && !T.active){ todayData=data; shortcuts(data); }
}
function drawCost(){
  const model=chosen("talk").name;
  fill($("#cost"),h("b",{},model),h("span",{},usd(T.usd)),icon("down",16));
}
function drawTalk(){
  if(!ME?.user || !C || !S.pair || !$(".home-top") || !C.langs?.[target()]) return;
  const live=T.active && document.body.dataset.page==="talk";
  if($("#talk-options")) updateSettings();
  document.body.classList.toggle("on",live);
  $("#session").hidden=!live; $("#hero").hidden=live;
  if(live) {
    drawCost(); count(); settingsBar($("#chips"));
    fill($("#pause"),icon(T.paused?"play":"pause",20),T.paused?"Продолжить":"Пауза");
    $("#pause").disabled=!T.paused && !T.vad;
    return;
  }
  const paid=!!ME.keys.OPENROUTER_API_KEY;
  if(lastPair!==S.pair){
    lastPair=S.pair; todayData=null;
    fill($(".postcard"),radio("home",{city:true}));
    shortcuts();
  }
  if(lastPaid!==paid){ lastPaid=paid; shortcuts(todayData); }
  const price=h("button",{class:"charge",onclick:talkSettings},h("span",{},h("b",{},chosen("talk").name),h("span",{},"≈ "+usd(hourly())+" / ч")),icon("tune",19));
  fill($(".home-top"),pairButton(),price);
  $("#home-settings").hidden=!paid;
  if(paid) settingsBar($("#home-settings"));
  const has=!!$("#log").children.length;
  fill($("#call"),icon(paid?"mic":"voice",25),paid ? has ? "Продолжить разговор" : "Начать разговор" : "Тренировать звуки");
  const kb=$("#key-bar");
  if(kb){
    kb.hidden=paid;
    if(!paid) fill(kb,h("span",{},"Для разговора нужен ключ OpenRouter"),h("button",{class:"key-link",onclick:()=>jump("me")},"Добавить ключ"));
  }
  $("#after-talk").hidden=!has;
  if(has) fill($("#after-talk"),h("button",{onclick:summary},"Итоги"),h("button",{onclick:()=>fresh()},"С чистого листа"));
  $(".home-grid h1").textContent=has ? "Продолжим?" : "Поговорим?";
}
function updateSettings(){
  const rows=$("#talk-options").querySelectorAll("b");
  const names=[chosen("talk").name,C.voices[target()][voice()].name,RATE[S.rate],`${S.level} · ${num(S.pause)} с · ${S.log?"сохранять":"не сохранять"}`];
  rows.forEach((b,i)=>b.textContent=names[i]);
  $("#talk-options").previousElementSibling.textContent=`Около ${usd(hourly())} в час`+(T.active ? `. Пока потрачено ${usd(T.usd)}` : "");
}
function talkSettings(){
  const entry=(ic,title,onclick)=>h("button",{class:"row-link",onclick},icon(ic,22),
    h("span","stack",h("small",{},title),h("b")),icon("next",19));
  sheet("Настроить разговор",
    h("p","dim"),h("div",{id:"talk-options"},
      entry("chat","Собеседник",brainSheet),entry("voice","Голос",voiceSheet),
      entry("clock","Темп",paceSheet),entry("tune","Уровень, пауза и записи",moreSheet)),
    h("p","say",icon("mic",22),"Можно голосом. Скажи «говори медленнее» или «не придирайся»."),
    h("button",{class:"soft",onclick:()=>jump("inside/models")},icon("coins",21),"Модели и цены"));
  updateSettings();
}
const RATE={"-3":"совсем медленно","-2":"медленно","-1":"чуть медленнее",0:"обычный",1:"чуть быстрее",2:"быстро"};
const soon=()=>T.active && h("p","dim","Со следующей реплики.");
function modeSheet(){
  const b=sheet("Режим");
  const paint=()=>fill(b,picks("Режим",Object.entries(C.modes).map(([k,[n,d]])=>[k,n,d]),S.mode,v=>{
    set({mode:v});
    if(v==="scene"){paint();refocus(b,"Режим")}
    else history.back();
  }), S.mode==="scene" && h("div",{},h("h3",{},"Сценка"),picks("Сценка",Object.entries(C.scenes).map(([k,v])=>[k,v.name,v.task]),S.scene,v=>{
    set({scene:v}); history.back();
  })),soon());
  paint();
}
function pickSheet() {
  const ex=Q[target()]?.exam?.picks;
  const D=["Только то, из-за чего могут не понять","Заметные ошибки, не чаще раза в две реплики","Всё, что ясно слышно","И сомнительное тоже. Возможны лишние поправки"];
  const opts=C.picks.map((p,i)=>[i,p.name[0].toUpperCase()+p.name.slice(1),D[i],`от ${p.at}`]);
  sheet("Придирчивость",picks("Придирчивость",opts,S.pick,v=>{set({pick:+v});count();history.back()}),
    h("p","dim","Справа — с какой серьёзности замечаю ошибку. Если она повторяется, замечу её раньше."),
    ex && h("details",{},h("summary",{},"Как проверяли"),table(["Ступень","Нашёл","Зря"],C.picks.map((p,i)=>[p.name,ex[i][0]+"%",ex[i][1]+"%"]))),soon());
}
function voiceSheet(){sheet("Голос",soon(),voiceList())}
function brainSheet(){sheet("Собеседник",soon(),h("p",{},"Кто придумывает ответы. На разбор звуков этот выбор не влияет."),modelList("talk"))}
function paceSheet(){
  const opts=Object.entries(RATE).sort((a,b)=>a[0]-b[0]).map(([k,v])=>[k,v[0].toUpperCase()+v.slice(1)]);
  sheet("Темп речи",soon(),picks("Темп",opts,S.rate,v=>{set({rate:+v});history.back()}));
}
function moreSheet(){
  sheet("Ещё о разговоре",native()!==target() && opt("Твой уровень",seg("Уровень",["A1","A2","B1","B2"].map(x=>[x,x]),S.level,v=>set({level:v}))),
    opt("Ждать после твоей фразы",seg("Пауза",[[.6,"0,6 с"],[.8,"0,8 с"],[1.2,"1,2 с"],[2,"2 с"]],S.pause,v=>set({pause:+v}))),
    opt("Сохранять беседы и записи",seg("Журнал",[[1,"да"],[0,"нет"]],+S.log,v=>set({log:!!+v}))),
    h("p","dim","Пауза сменится при следующем включении микрофона. Без записей не будет истории слов и статистики."),
    h("h3",{},"Другие модели"),h("div","row",[["stt","Кто слушает слова"],["guess","Кто угадывает смысл"]].map(([s,t])=>
      h("button",{onclick:()=>sheet(t,soon(),modelList(s))},`${t} · ${chosen(s).name}`))),
    h("button",{class:"link",onclick:()=>jump("inside")},"Как всё устроено"),h("button",{class:"link",onclick:()=>jump("inside/agents")},"Какие указания у моделей"));
}
function needKey(){
  sheet("Нужен ключ",h("p",{},"Разговор оплачивается твоим ключом OpenRouter. Час стоит около "+usd(hourly())+"."),
    h("p",{},"Заведи ключ в ",h("a",{href:"https://openrouter.ai/keys",target:"_blank",rel:"noopener"},"OpenRouter")," и поставь предел расходов, например $5."),
    h("button",{class:"primary",onclick:()=>jump("me")},"Добавить ключ"));
}
