"use strict";

const { icon, drawing, radio, scenery } = (() => {

// Все миниатюры нарисованы здесь. Штрих наследует цвет подписи.
const paths = {
  globe: '<circle cx="12" cy="12" r="9.4"/><ellipse cx="12" cy="12" rx="4.3" ry="9.4"/><path d="M3 12h18"/>',
  down:'<path d="m6 9 6 6 6-6"/>',
  right:'<path d="M4 12h16m-7-7 7 7-7 7"/>',
  back:'<path d="M20 12H4m7 7-7-7 7-7"/>',
  next:'<path d="m9 5 7 7-7 7"/>',
  close:'<path d="m5 5 14 14M5 19 19 5"/>',
  plus:'<path d="M4 12h16M12 4v16"/>',
  book:'<path d="M3 4c3-1 6 0 9 2 3-2 6-3 9-2v15c-3-1-6 0-9 2-3-2-6-3-9-2zM12 6v15"/>',
  cards:'<rect x="7" y="5" width="13" height="16" rx="2.5"/><path d="M3 16V5a3 3 0 0 1 3-3h9m-4 8h5m-5 4h3"/>',
  mic:'<rect x="8.5" y="2" width="7" height="13" rx="3.5"/><path d="M5 11a7 7 0 0 0 14 0m-7 7v4m-4 0h8"/>',
  talk:'<path d="M4 17a8 8 0 0 1-1.5-5C2.5 6.8 7 3 12 3s9.5 3.8 9.5 9-4.5 9-9.5 9a11 11 0 0 1-4-.9L3 21zM8 11v2m4-5v8m4-5v2"/>',
  progress:'<path d="M4 19h16M5 14l5-6 4 4 6-8m-5 0h5v5"/>',
  more:'<g fill="currentColor" stroke="none"><circle cx="4.5" cy="12" r="2.2"/><circle cx="12" cy="12" r="2.2"/><circle cx="19.5" cy="12" r="2.2"/></g>',
  tune:'<path d="M3 7h4m6 0h8M3 17h8m6 0h4"/><circle cx="10" cy="7" r="3"/><circle cx="14" cy="17" r="3"/>',
  pause:'<path stroke-width="4" d="M8 5v14M16 5v14"/>',
  stop:'<rect fill="currentColor" x="5" y="5" width="14" height="14" rx="2"/>',
  play:'<path fill="currentColor" d="M6 4.7c0-1 .7-1.6 1.7-1l12 7.3a1.2 1.2 0 0 1 0 2l-12 7.3c-1 .6-1.7 0-1.7-1z" stroke="none"/>',
  audio:'<path d="M3 9h4l5-5v16l-5-5H3zm13 0q3 3 0 6m3-9q6 6 0 12"/>',
  ear:'<path d="M5 10a7.5 7.5 0 1 1 15 0c0 4-5 5-6 9-1 4-7 4-8-1m3-8a3.6 3.6 0 0 1 7 0m-7 0c5 1 4 5 1 5"/>',
  share:'<path d="M12 15V3M7 8l5-5 5 5M4 13v5a3 3 0 0 0 3 3h10a3 3 0 0 0 3-3v-5"/>',
  clock:'<circle cx="12" cy="12" r="9"/><path d="M12 6v6l4 2"/>',
  save:'<path d="M6 21V5a2 2 0 0 1 2-2h8a2 2 0 0 1 2 2v16l-6-4z"/>',
  check:'<path d="m4 12 5 5L20 6" stroke-width="2.6"/>',
  undo:'<path d="m3 11 4-4m-4 4 4 4m-4-4h11a5 5 0 0 1 0 10M10 3h4a8 8 0 0 1 8 8"/>',
  repeat:'<path d="M4 11a8 8 0 1 1 1.2 6M4 4v7h7"/>',
  voice:'<path d="M3 10v4m4.5-7v10M12 3v18m4.5-14v10m4.5-7v4" stroke-width="2.5"/>',
  search:'<circle cx="10" cy="10" r="7"/><path d="m15 15 6 6"/>',
  key:'<circle cx="16" cy="8" r="5.5"/><path d="M11 11 3 19v3h4v-3h3v-3h2l3-3M17 7l.2-.2"/>',
  user:'<circle cx="12" cy="8" r="4.5"/><path d="M3.5 21c1-8 16-8 17 0"/>',
  coins:'<ellipse cx="12" cy="6" rx="8.5" ry="3.3"/><path d="M3.5 6v12c0 4.4 17 4.4 17 0V6m-17 6c0 4.4 17 4.4 17 0"/>',
  layers:'<path d="m2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M11 11h1v5m-1 0h2M12 7v.3"/>',
  eye:'<path d="M2 12Q12-3 22 12 12 27 2 12Z"/><circle cx="12" cy="12" r="3.2"/>',
  hidden:'<path d="M3 3l18 18M3 10l-1 2q5 8 13 7m-7-13q8-3 14 6l-2 3"/>',
  moon:'<path d="M20 15a9 9 0 0 1-11-12 9.4 9.4 0 1 0 11 12z"/>',
  history:'<path d="M3 10a9 9 0 1 1 2 8m-2-8h5m-5 0V5m9 2v6l3 1"/>',
  tip:'<path d="M9 18q0-2-3-5a7 7 0 1 1 12 0q-3 3-3 5zm1 4h4"/>',
  chat:'<path d="M21 11c0 5-4 8-9 8a11 11 0 0 1-4-1l-5 3 1-6c-4-6 1-12 8-12 5 0 9 3 9 8z"/>',
  scene:'<path d="M3 9h14v4a7 7 0 0 1-14 0zm14 1h2a3 3 0 0 1 0 6h-2M6 5V3m4 2V2m4 3V3"/>',
  pencil:'<path d="M4 16 17 3l4 4-13 13-5 1zm11-11 4 4"/>'
};
function iconMarkup(id, size=22) {
  return '<svg aria-hidden="true" width="'+size+'" height="'+size+'" viewBox="0 0 24 24" fill="none" stroke="currentColor" '+
    'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'+(Object.hasOwn(paths,id) ? paths[id] : paths.info)+'</svg>';
}

// Пражская открытка за микрофоном. Горизонт и вода приглушены.
// Город узнаётся по двум силуэтам у краёв. Посередине всегда остаётся место для микрофона.
function skyline(lang,roof){
  const row=(x,y,n)=>Array.from({length:n},(_,i)=>roof(x+i*27,y+[1,-6,4,-1][i%4],25,193-y,3)).join("");
  const tree=(x,y,k=1)=>`<g transform="translate(${x} ${y}) scale(${k})">
    <path d="M-2 0v-21q-23-3-12-25-8-10 4-20c2-14 17-17 21-1q13 9 5 19 10 21-13 27V0z"/>
    <path stroke="var(--field)" stroke-width="2" fill="none" d="M0 0v-57m-7 18 7 6 8-12m-9-2-6-6m8 26 9-8M0-14h3M0-9h-3"/></g>`;
  const bridge=`<path d="M-35 187h500v6H-35ZM3 193h6v13H3zm84 0h7v13h-7zm252 0h7v13h-7zm84 0h7v13h-7z"/>
    <path stroke="currentColor" stroke-width="4" fill="none" d="M-78 208q42-35 84 0 42-35 84 0 42-35 84 0 42-35 84 0 42-35 84 0 42-35 84 0"/>`;
  const river=`<path d="M-32 211h66m10-4h43m-19 10h61m-98 5h20m235-7h61m-33 8h75m-30-13h72M-9 230h46"
    fill="none" stroke="currentColor" stroke-width="2.1" opacity=".8" stroke-linecap="round"/>`;
  if(lang==="ru") return `
    <path d="M-35 165Q30 109 124 143T293 137T455 153v44H-35Z" opacity=".22"/>
    <g opacity=".36">${tree(9,192,.77)}${tree(86,191,.79)}${tree(120,194,.95)}${tree(289,188,.62)}${tree(383,190,.94)}${tree(403,193,.69)}</g>
    <g opacity=".8">${tree(35,197,1.18)}${tree(65,196,1.32)}${tree(99,196,.81)}${tree(398,198,.9)}
      <path d="M301 197v-34h-7l32-26h35l25 26h-6v34zm59-47v-20h7v23z"/>
      <path d="M302 164l25-22 25 22m-1-1v30m-40-17v9m9-9v9m17-15v20m24-14v9m10-9v9" fill="none" stroke="var(--field)" stroke-width="3"/>
      <path d="M-20 190q87-4 152 9l-36 4H-20ZM277 201q61-12 170-10v12H279Z"/>
      <path d="M39 158q-16 9-17 26m52-34q8 6 9 17" fill="none" stroke="currentColor" stroke-width="3"/>
    </g>${river}`;
  if(lang==="uk") return `
    <path d="M-37 140Q46 106 130 164T300 153Q378 125 453 132V199H-37z" opacity=".23"/>
    <path d="M-40 157Q45 120 103 165T303 169Q399 134 480 160V190H-40Z" opacity=".4"/>
    <g opacity=".8">
      <path d="M36 175v-47h4v-21h3V91h-3q0-5 8-11c3-2 2-6 6-8 3 2 3 6 6 8q8 6 8 11h-3v16h3v21h4v47z"/>
      <path d="M54 76V61m-4 5h8" stroke="currentColor" stroke-width="2"/>
      <path d="M32 131h45m-39-23h33M39 91h30m-14 14v-7m-7 27v-9m12 9v-9m-13 33v-11m16 11v-11M52 175v-10q2-10 5 0v10"
       fill="none" stroke="var(--field)" stroke-width="3"/>
      <path d="M-30 160q64-7 151 17l26 18H-30Z"/>
      ${tree(21,169,.4)}${tree(86,170,.46)}${tree(107,174,.36)}
      <path d="M264 186h202v6H264Zm73-71h5v86h-5zm69 72h5v15h-5z"/>
      <path stroke="currentColor" stroke-width="2" fill="none" d="M257 188l82-72 92 72m-146 0 54-61 63 61m-93 0 30-47 33 47m-50 0 17-36 21 36"/>
    </g>${river}`;
  if(lang==="en"){
    const pods=Array.from({length:14},(_,i)=>`<g transform="rotate(${360*i/14})">
      <path d="M0 0v-39" stroke="currentColor" stroke-width="1.5"/><ellipse cy="-42" rx="4.7" ry="3.2"/></g>`).join("");
    return `<g opacity=".32">${row(-19,152,7)}${row(270,160,8)}</g>
      <g opacity=".76">
        <path d="M32 186v-61h-3l6-21 4 4 7-30 7 30 4-4 6 21h-3v61Z"/>
        <path fill="none" d="M46 86V70M28 148h36m-35-27h34" stroke="currentColor" stroke-width="3"/>
        <circle cx="46" cy="134" r="10" fill="var(--field)"/><path d="M46 127v7l6 3" stroke="currentColor" fill="none" stroke-width="2.8"/>
        <path d="M38 151v28m8-28v28m8-28v28" stroke="var(--field)" stroke-width="3"/>
        <g transform="translate(356 135)"><circle r="39" fill="none" stroke="currentColor" stroke-width="3"/>${pods}
          <path d="M-14 52 0-1l14 53-14-39Z"/></g>
        ${row(-29,167,2)}${row(62,170,3)}${bridge}
      </g>${river}`;
  }
  if(lang==="es"){
    const palm=(x,y,k)=>`<g transform="translate(${x} ${y}) scale(${k})"><path d="M-4 0q-1-41 8-65Q-12-47-16-48q-1-13 16-22-22 2-25 8 1-19 25-13
      -13-14-20-12 17-10 25 9Q14-102 25-92L10-76q20-12 27 5-10-4-26 1 17 1 16 19-8-9-19-12Q1-22 4 0Z"/></g>`;
    return `<path d="M-26 172Q24 98 115 143T284 135T455 128v70H-26Z" opacity=".22"/>
      <g opacity=".48">${row(-20,145,6)}${row(299,151,7)}</g>
      <g opacity=".86">
        <path d="M34 184v-60h4v-19h3V91h7l4-15 5 15h7v14h3v19h4v60z"/>
        <path d="M36 126h32m-28-21h25m-13-4v-6m-7 25v-8m15 8v-8m-18 38v-9a4 4 0 0 1 8 0v9m5 0v-9a4 4 0 0 1 8 0v9" fill="none" stroke="var(--field)" stroke-width="3"/>
        ${row(-35,171,6)}${row(313,178,6)}${palm(350,196,1.1)}${palm(399,197,.77)}
        <path d="M-25 192h490v9H-25z"/>
      </g>${river}`;
  }
}

let sequence=0;
function town(lang){
  const n=++sequence;
  const roof = (x,y,w,h,n=2) => `<g transform="translate(${x} ${y})"><path d="M0 0 6 -10H${w-2}L${w+4} 0v${h}H0z"/>${
    Array.from({length:n},(_,i)=>`<path d="M${6+i*7} 6v5m0 5v5" stroke="var(--field)" stroke-width="3"/>`).join('')}</g>`;
  const tower = `<path d="M0 0v-58l4-17 2 9 5-31 5 31 2-9 4 17v58z"/><path d="M1-58h20M6-49v7m10-7v7" fill="none" stroke="var(--field)" stroke-width="2"/>
    <path d="M11-98v-9m-3 4h6" stroke="currentColor" stroke-width="1.2"/>`;
  return `<defs>
  <linearGradient id="horizon${n}" x1="0" y1="0" x2="1" y2="0"><stop offset="0" stop-color="black"/><stop offset=".12" stop-color="white"/><stop offset=".91" stop-color="white"/>
    <stop offset="1" stop-color="black"/></linearGradient>
  <mask id="haze${n}" maskUnits="userSpaceOnUse" x="-22" y="0" width="491" height="260"><rect x="-22" y="0" width="491" height="260" fill="url(#horizon${n})"/></mask></defs>
  <g class="town" style="--haze:url(#haze${n})" fill="currentColor">
  <g fill="#ffdf7b" class="night" transform="translate(-5 -12)">
  <path d="M67 30a18 18 0 1 0 19 24Q63 57 67 30z"/>
  <path d="M330 31l3 8 7 2-7 3-3 8-3-8-7-3 7-2zM290 8l2 5 5 2-5 1-2 6-2-6-4-1 4-2zM108 15l2 5 5 2-5 1-2 6-2-6-4-1 4-2Z"/>
  </g>
  <g class="cloud" fill="var(--cloud)"><path d="M7 62h77q-2-9-16-9-8-24-28-8-13-4-17 8Q10 52 7 62Z"/><path d="M318 83h112q-3-15-22-14c-6-13-13-17-26-14-17-23-39-4-37 12q-24-1-27 16Z"/></g>
  <g class="birds" fill="none" stroke="currentColor" stroke-linecap="round" stroke-width="2.4"><path d="M44 83q7-2 12 5 1-8 9-10M68 70q4 0 7 4 2-5 6-6M312 42q6-2 10 4 0-7 7-10"/></g>
  ${skyline(lang,roof) || `<path d="M-60 161Q30 123 105 163T266 166T480 136V199H-60Z" opacity=".22"/>
  <g opacity=".50">
    <g transform="translate(28 187) scale(.86)">${tower}</g>
    <g transform="translate(62 187) scale(.86)">${tower}</g>
    <path d="M42 152v-11l13-18 12 18v36H42zM51 133h7l-3-18z"/>
    <path d="M336 180v-41h-3q2-16 14-21v-9h7v9q13 5 13 21h-3v41z"/><path d="M350.5 112v-13m-3 6h6" stroke="currentColor" stroke-width="1.8"/>
    <path stroke="var(--field)" stroke-width="2.5" d="M331 139h37m-26 6v9m9-9v9m9-9v9"/>
    ${roof(-4,151,24,32)}${roof(88,151,27,32,3)}${roof(104,166,34,24,4)}${roof(292,163,28,22,3)}${roof(310,154,20,33)}${roof(390,139,40,46,4)}
  </g>
  <g opacity=".84">
    ${roof(-22,170,38,22,4)}${roof(17,164,23,30)}${roof(42,171,25,23)}${roof(69,162,25,32)}
    ${roof(93,176,29,14,3)}${roof(330,175,31,19,3)}${roof(388,166,28,25,3)}${roof(416,157,34,35,3)}
    <path d="M366 190v-53l2-20 3 14 7-25 8 25 2-14 2 20v53z"/>
    <path d="M366 138h24m-18 6v8m6-8v8m6-8v8" fill="none" stroke="var(--field)" stroke-width="2"/>
  </g>
  <g opacity=".86">
    <path d="M-40 187h520v19h-520z" />
    ${Array.from({length:11},(_,i)=>`<path d="M${-49+49*i} 207a21 14 0 0 1 42 0Z" fill="var(--field)"/>`).join('')}
    <path d="M-25 183h480M5 216h64m-23-6h61m-20 10h16m186-7h61m-33 6h75m-30-10h72M-15 227h46" fill="none" stroke="currentColor" stroke-width="2.1" stroke-linecap="round"/>
  </g>`}</g>`;
}

function bars(n=6,offset=86){
  return [1,-1].map(side=>`<g stroke="var(--sound)" fill="none" stroke-linecap="round" stroke-width="7" transform="translate(207 85) scale(${side} 1)">
    ${[10,24,36,15,22,6].slice(0,n).map((h,i)=>`<path class="voice-bar" style="animation-delay:-${i*0.13}s" d="M${offset+i*13} -${h}v${h*2}"/>`).join('')}</g>`).join('');
}
function signals(state) {
  if(state==='speak') return bars();
  if(state==='think') return `<g class="signal"><path d="M283 49c-4-21 12-36 43-36 33 0 47 14 47 33 0 22-19 35-48 35l-12-1-24 9 6-17q-12-8-12-23Z" fill="#FFFAE8" stroke="#162641" stroke-width="4"/>
    ${[309,328,347].map((x,i)=>`<circle class="dot s${i}" cx="${x}" cy="48" r="5.6" fill="#162641"/>`).join('')}</g>`;
  if(state==='fix') return `<g transform="translate(315 55) rotate(8)">
    <path d="M-38-1c0-21 15-35 39-35s39 14 39 35S24 35 1 35l-7-1-25 9 5-17Q-38 20-38-1Z" fill="#FFFAE8" stroke="#162641" stroke-width="4"/>
    <text x="0" y="16" fill="#162641" font-size="49" font-weight="750" text-anchor="middle">?</text></g>`;
  return [1,-1].map(sign => `<g transform="translate(207 84) scale(${sign} 1)" stroke="var(--sound)" stroke-width="6" stroke-linecap="round" fill="none">
    ${state==='home'?'<path class="ray" d="M79-17l14-13m-7 32 23-2M85 20l13 7"/>':
      [0,1,2].map(i=>`<path class="arc s${i}" transform="translate(${i*19+83} 0)" d="M0 -${16+i*10}q${13+i*8} ${16+i*10} 0 ${32+20*i}"/>`).join('')}
    </g>`).join('');
}

// Сигналы идут к решётке, когда слушаем, и от неё, когда звучит ответ.
function micMarkup(state, city=false, lang){
  const small = state!=='home';
  return `<svg aria-hidden="true" class="radio ${state}" viewBox="${small?'38 0 344 266':'0 0 420 266'}" xmlns="http://www.w3.org/2000/svg">
    ${city?town(lang):''}
    <ellipse cx="209" cy="242" rx="104" ry="10" fill="var(--shadow)"/>
    <g fill="none" stroke="#162641" stroke-linejoin="round" stroke-linecap="round">
      ${city?'<path d="M244 232C285 235 312 218 332 227c27 13-42 29-26 10 9-12 52 3 80 3S469 236 560 246" stroke-width="5"/>':''}
      <g stroke-width="4.8">
        <path fill="#14796f" d="M150 229c0-11 21-16 60-16s60 6 60 16v6c0 14-120 14-120 0z"/>
        <ellipse cx="210" cy="228" rx="60" ry="12" fill="#fff7dc"/>
        <path fill="#162641" d="M194 229q0-6 5-9v-34h22v34q5 2 5 9z"/>
        <path d="M205 196v19" stroke="#94dfc3" stroke-width="4"/>
        <path d="M136 109q0-8 8-8t8 8v7a58 58 0 0 0 116 0v-7q0-8 8-8t8 8v7a74 74 0 0 1-148 0z" fill="#fff7dc"/>
        <path d="M142 117a68 68 0 0 0 136 0" stroke="#87dacf" stroke-width="4"/>
        <path d="M144 110h132" stroke-width="12"/>
      </g>
      <g class="mic-head"><g transform="rotate(-9 210 109)">
      <rect x="155" y="15" width="110" height="149" rx="51" fill="#288d83" stroke-width="5"/>
      <rect x="155" y="15" width="101" height="144" rx="49" fill="#9ae3cf" stroke-width="4.4"/>
      <path d="M155 91V66c0-28 21-51 50-51 30 0 51 22 51 51v25q-49 21-101 0Z" fill="#fff7dc" stroke-width="4.5"/>
      <path d="M233 26q18 14 18 41v20" stroke="#efce90" stroke-width="5"/>
      <path d="M166 47q8-22 38-26" stroke="white" stroke-width="5"/>
      <g stroke-width="8.2">
        <path d="M184 38q18-11 37 0M174 55q8-5 22-6m15 0q12 1 21 6M171 71q11-4 25-4m15 0q11 0 24 4M174 86q12 3 22 3m15 0q12 0 22-3"/>
      </g>
      <path d="M161 102q46 16 89 0" stroke="#e7fff3" stroke-width="3.9"/>
      <g stroke-width="3.8"><path d="M164 110q4 21 20 31" stroke="#e7fff3"/>
        <circle cx="205" cy="128" r="13.5" fill="#258374"/>
        <circle class="light" cx="205" cy="125" r="10" fill="#ffce49"/><path d="M201 122l2-1" stroke="#fff7dc" stroke-width="3"/>
      </g>
      </g></g>
      ${[143,277].map(x=>`<g transform="translate(${x} 110)"><circle r="10.2" fill="#fed767" stroke-width="4"/><path d="M-2.5 2.5l5-5" stroke-width="3.2"/></g>`).join('')}
    </g>
    ${signals(state)}
  </svg>`;
}

// Небольшие натюрморты словаря. Толщина линий рассчитана на 50–80 пикселей.
function miniature(what){
  const white='#fff9e5', dark='#162641', blue='#8fccea', green='#7ad6ba', yellow='#ffce51', violet='#b3a4fa';
  const images={
    cup:`<ellipse cx="45" cy="68" rx="35" ry="8" fill="${blue}"/><ellipse cx="44" cy="65" rx="34" ry="7" fill="${white}"/><path d="M66 37q20-5 14 10-3 9-17 9" fill="${white}"/>
      <path fill="${yellow}" d="M18 35q0 30 24 30h5Q69 65 69 35z"/><path d="M25 44q2 10 8 13" stroke="${white}"/><ellipse cx="43.5" cy="35" rx="25.5" ry="8" fill="${white}"/>
      <ellipse cx="43.5" cy="37.5" rx="19" ry="4.6" fill="${dark}" stroke="none"/><g fill="none"><path class="steam" d="M33 20c5-5-5-6 0-11m11 11c9-9-8-9 1-18m10 19c6-6-5-8 1-13" /></g>`,
    cards:`<g transform="rotate(-14 39 46)"><rect fill="${green}" x="10" y="13" width="50" height="55" rx="6"/></g><g transform="rotate(10 53 47)">
      <rect fill="${yellow}" x="25" y="16" width="52" height="57" rx="6"/><rect fill="${white}" x="25" y="12" width="52" height="57" rx="6"/>
      <text x="51" y="54" text-anchor="middle" font-size="40" fill="${dark}" stroke="none" font-weight="750">č</text></g>`,
    yesterday:`<g transform="rotate(-8 45 42)">
      <rect x="13" y="16" width="64" height="57" rx="8" fill="${green}"/>
      <rect x="13" y="13" width="64" height="55" rx="8" fill="${white}"/>
      <path d="M21 13h48q8 0 8 8v8H13v-8q0-8 8-8Z" fill="${yellow}"/>
      <path d="M28 7v11M62 7v11M56 49H33m9-10L32 49l10 10" fill="none" stroke-width="5"/></g>`,
    ticket:`<g transform="rotate(-22 45 41)"><path fill="${yellow}" d="M9 21h71v15a6 6 0 0 0 0 12v14H9V48a6 6 0 0 0 0-12z"/><path stroke-dasharray="3 6" d="M59 22v38"/>
      <rect stroke-width="3" fill="${white}" x="23" y="29" width="22" height="19" rx="4"/><path d="M26 49l-3 5m19-5 3 5M24 39h20m-15 5h.1m10 0h.1"/></g>`,
    clock:`<circle cx="46" cy="43" r="32" fill="${green}"/><circle cx="43" cy="39" r="31" fill="${white}"/><path d="M43 20v19l14 8" fill="none"/><circle cx="43" cy="39" r="3" fill="${yellow}"/>`,
    movie:`<g transform="rotate(-6 45 42)"><rect x="10" y="32" width="68" height="40" rx="6" fill="${violet}"/><g transform="rotate(-12 10 33)">
      <rect x="10" y="19" width="68" height="14" rx="3" fill="${white}"/><path d="m19 20 8 12m9-12 8 12m9-12 8 12m8-12 7 12" stroke-width="7"/></g><path d="M39 44v17l14-8z" fill="${white}"/></g>`,
    river:`<path d="M6 46Q45 6 84 46v15h-8a31 23 0 0 0-62 0H6z" fill="${yellow}"/>
      <path d="M7 63q10 9 20 0 9 9 18 0 9 9 18 0 10 9 20 0M12 73q7 5 15 0 9 7 18 0 9 7 18 0 7 5 14 0" fill="none"/><path d="M10 42v-8m10 1v-8m49 8v-8m10 15v-8M7 33q38-34 76 0" fill="none"/>`,
    bread:`<g transform="rotate(-22 45 39)"><rect x="6" y="20" width="76" height="45" rx="22" fill="${yellow}"/><path d="m26 24 3 14m13-17 4 14m13-13 4 14" stroke="${white}" stroke-width="7"/></g>`,
    gears:`<g transform="rotate(-12 45 40)"><rect fill="${yellow}" x="10" y="13" width="70" height="58" rx="10"/><rect fill="${white}" x="10" y="8" width="70" height="58" rx="10"/>
      <path d="M22 28h45M22 47h45"/><circle fill="${green}" cx="34" cy="28" r="7"/><circle fill="${violet}" cx="55" cy="47" r="7"/></g>`,
    hill:`<path d="M7 68 34 23l13 23 12-18 24 40Z" fill="${green}"/><path d="m24 40 10-17 11 19-11-5z" fill="${white}"/><path d="M34 23V4l19 5-19 6" fill="${yellow}"/><path d="m47 46-7 11" fill="none"/>`,
    win:`<path fill="${yellow}" d="m45 6 12 22 25 4-18 18 4 25-23-12-23 12 4-25L8 32l25-4Z"/><path d="m31 41 10 10 18-20" fill="none" stroke-width="6"/>`
  };
  return `<svg viewBox="0 0 90 84" class="mini" stroke="${dark}" stroke-width="3.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">
    <ellipse cx="46" cy="74" rx="33" ry="5" fill="var(--shadow)" stroke="none"/>${Object.hasOwn(images,what)?images[what]:images.cards}</svg>`;
}
  // В разметку попадают только рисованные здесь детали и число, без текста от сервера.
  function svg(source) {
    const box = document.createElement("template");
    box.innerHTML = source;
    return box.content.firstElementChild;
  }
  return {
    icon: (id,size=22) => svg(iconMarkup(id,Number(size)||22)),
    drawing: name => svg(miniature(name)),
    scenery: lang => svg('<svg viewBox="0 0 420 266" aria-hidden="true">'+town(lang)+'</svg>'),
    radio: (state="home", {city=false,lang=typeof target==="function"?target():"cs"}={}) => svg(micMarkup(["listen","think","speak","fix"].includes(state)?state:"home", city,lang))
  };
})();
