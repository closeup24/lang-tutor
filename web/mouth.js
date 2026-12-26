"use strict";
/* Разрез рта в профиль, губы слева. mouth("post", { was: "alveolar" }) → узел <svg>: язык там, где нужен, пунктир — где он был, стрелка — куда двигать.
   t — верх языка от кончика к корню, at — где он ближе всего к нёбу, jaw — насколько опущена челюсть, say — подпись для незрячих. */
window.mouth = (() => {
const POSES = {
  alveolar: { t: [[92, 63], [103, 71], [121, 80], [145, 89], [164, 112]], at: [93, 59], jaw: 3, say: "кончик языка у бугорков за верхними зубами" },
  lateral: { t: [[93, 63], [104, 74], [122, 86], [146, 91], [164, 112]], at: [93, 59], jaw: 5, say: "кончик языка у бугорков, воздух идёт по бокам" },
  post: { t: [[94, 70], [103, 54], [118, 60], [146, 82], [165, 110]], at: [103, 50], jaw: 4, lips: "round", say: "язык за бугорками, губы вперёд" },
  retro: { t: [[105, 58], [108, 74], [124, 85], [146, 89], [165, 112]], at: [105, 52], jaw: 4, lips: "round", say: "кончик языка поднят и отведён назад" },
  palatal: { t: [[92, 94], [104, 66], [122, 48], [146, 68], [165, 106]], at: [122, 44], jaw: 4, say: "середина языка прижата к нёбу, кончик внизу" },
  velar: { t: [[95, 102], [112, 88], [132, 67], [149, 57], [167, 98]], at: [148, 53], jaw: 6, say: "спинка языка поднята к мягкому нёбу" },
  uvular: { t: [[96, 104], [114, 94], [138, 80], [161, 73], [171, 106]], at: [162, 70], jaw: 7, say: "корень языка у самого язычка" },
  dental: { t: [[88, 78], [101, 85], [121, 88], [145, 94], [164, 114]], at: [89, 76], jaw: 3, say: "кончик языка упёрт в верхние зубы" },
  interdental: { t: [[66, 89], [86, 87], [112, 89], [144, 94], [164, 114]], at: [80, 84], jaw: 11, out: true, say: "кончик языка между зубами" },
  lips: { t: [[94, 104], [110, 96], [128, 92], [148, 94], [166, 116]], at: [62, 83], jaw: -3, lips: "shut", say: "губы сомкнуты" },
  labiodental: { t: [[94, 102], [110, 94], [128, 90], [148, 93], [166, 116]], at: [78, 84], jaw: -1, lips: "bite", say: "верхние зубы на нижней губе" },
  rounded: { t: [[95, 104], [112, 92], [132, 80], [150, 76], [168, 106]], at: [52, 82], jaw: 2, lips: "round", say: "губы вытянуты трубочкой" },
  trill: { t: [[93, 63], [101, 78], [120, 88], [145, 92], [164, 114]], at: [93, 59], jaw: 6, shake: true, say: "кончик языка дрожит у бугорков" },
  tap: { t: [[93, 63], [101, 78], [120, 88], [145, 92], [164, 114]], at: [93, 59], jaw: 6, tap: true, say: "кончик языка один раз ударяет у бугорков" },
  "open-front": { t: [[91, 112], [106, 104], [126, 100], [148, 103], [166, 122]], at: null, jaw: 16, say: "рот открыт, язык внизу и впереди" },
  "open-back": { t: [[98, 116], [114, 110], [134, 101], [154, 97], [171, 116]], at: null, jaw: 16, say: "рот открыт, язык внизу и отодвинут назад" },
  "close-front": { t: [[91, 90], [104, 68], [121, 57], [144, 74], [165, 106]], at: [120, 50], jaw: 2, say: "язык высоко впереди, губы растянуты" },
  "close-back": { t: [[96, 102], [113, 88], [132, 69], [150, 64], [168, 100]], at: [146, 56], jaw: 3, say: "язык высоко сзади" },
  glottal: { t: [[94, 102], [110, 94], [130, 91], [150, 95], [167, 118]], at: [178, 142], jaw: 8, say: "язык лежит, выдох идёт из горла" },
  nasal: { t: [[92, 63], [103, 71], [121, 80], [145, 89], [164, 112]], at: [93, 59], jaw: 2, nose: true, say: "язык у бугорков, воздух идёт через нос" } };
function smooth(p) {     // плавная линия через точки
  let d = ""; for (let i = 1; i < p.length; i++) { const a = p[i - 2] || p[i - 1], b = p[i - 1], c = p[i], e = p[i + 1] || c, n = x => +x.toFixed(1);
    d += `C${n(b[0] + (c[0] - a[0]) / 6)} ${n(b[1] + (c[1] - a[1]) / 6)} ${n(c[0] - (e[0] - b[0]) / 6)} ${n(c[1] - (e[1] - b[1]) / 6)} ${c[0]} ${c[1]}`; }
  return d;
}
const svg = html => { const t = document.createElement("template"); t.innerHTML = html.trim(); return t.content.firstElementChild; };
function mouth(pos, { was, voice } = {}) {
  const P = POSES[pos] || POSES.glottal, B = was && was !== pos ? POSES[was] : null, j = P.jaw, x = P.lips === "round" ? -8 : 0, shut = P.lips === "shut" ? 4 : 0, bite = P.lips === "bite",
    green = `stroke="#045549" stroke-width="4.5"`;
  const top = [[110, 136 + j * .6], [P.t[0][0] + 9, P.t[0][1] * .5 + 61 + j * .3], ...P.t, [170, 190]], a = B?.at, b = P.at, up = a && b && a[1] < 100 && b[1] < 100, far = up ? Math.hypot(b[0] - a[0], b[1] - a[1]) : 0;
  const arrow = () => {     // куда двигать язык: стрелка над нёбом
    const k = Math.atan2(b[1] - a[1], b[0] - a[0]), l = Math.max(30, far) / 2, cx = (a[0] + b[0]) / 2, cy = Math.min(a[1], b[1]) - 20,
      q = (s, c = 0, r = 0) => `${(cx + s * l * Math.cos(k) + r * Math.cos(c)).toFixed(1)} ${(cy + s * l * Math.sin(k) + r * Math.sin(c)).toFixed(1)}`;
    return `<path d="M${q(-1)}L${q(1)}M${q(1, k + 2.5, 11)}L${q(1)}L${q(1, k - 2.5, 11)}" ${green}/>`;
  };
  const tongue = `<path d="M${top[0]}${smooth(top)}L140 190Z" fill="#ff937d"/>`;
  const e = svg(`<svg viewBox="0 0 200 168" class="mouth" role="img" fill="none" stroke="#162641" stroke-width="3.8" stroke-linecap="round" stroke-linejoin="round">
    <path fill="#ffddad" stroke="none" d="M130-40 54 43Q45 54 58 57L70 58 62 74 90 84 160 60 170 200H260V-40Z"/>
      <path fill="#ffddad" stroke="none" transform="translate(0 ${j})" d="M64 94Q54 106 63 112 52 124 60 136 70 146 94 146L112 148 150 200H200V84L84 88Z"/>
    <path fill="#5e3648" stroke="none" d="M70 78 86 66Q96 46 124 44 152 46 165 74L178 86V190H150Q122 134 96 ${122 + j}L76 ${98 + j}Z"/>
    ${P.nose ? `<path d="M74 47Q112 22 150 34 172 42 174 84" stroke="#5e3648" stroke-width="11"/><path d="M168 78Q168 46 148 38 112 28 74 47L52 62M62 63 51 63 53 52" ${green}/>` : ""}
    <path d="M130-40 54 43Q45 54 58 57L70 58M88 66Q96 46 124 44 ${P.nose ? "144 45 152 60 156 70 150 80" : "152 46 165 74 169 82 164 88"}M178 86V190"/>
      <path transform="translate(0 ${j})" d="M64 102Q56 107 63 112 52 124 60 136 70 146 94 146L112 148 150 200"/>
    ${P.out ? "" : tongue}<path d="M76 62 89 63 86 80Q81 84 78 80Z" fill="#fffef9" stroke-width="3"/>
      <path transform="translate(0 ${j})" d="M78 92 87 89 91 105 81 106Z" fill="#fffef9" stroke-width="3"/>${P.out ? tongue : ""}
    ${B ? `<path d="M${B.t[0]}${smooth(B.t)}" stroke="#fff3dc" stroke-width="3.4" stroke-dasharray="1 7"/>` : ""}
    <path transform="translate(${x} ${shut})" d="M73 59Q61 62 58 72 60 81 71 78L80 73Z" fill="#ff967a" stroke-width="3"/>${P.out ? "" : `<path transform="translate(${bite ? 9 : x} ${bite ? -4 : j - shut * .6})" d="M61 97Q57 88 68 87L81 91 79 100Q67 107 61 97Z" fill="#ff967a" stroke-width="3"/>`}
    ${P.shake ? `<path class="shake" d="M104 84q5-4 10 0t10 0M108 94q5-4 10 0t10 0" stroke="#fff3dc" stroke-width="3.4"/>` : ""}${P.tap ? `<path d="M114 98V80M107 87L114 80L121 87" stroke="#fff3dc" stroke-width="4"/>` : ""}
    ${far > 6 ? arrow() : ""}${x && B && B.lips !== "round" ? `<path d="M42 82H22M30 74L22 82L30 90" ${green}/>` : ""}
    ${voice ? `<path class="shake" d="M150 146q5-5 10 0t10 0M150 156q5-5 10 0t10 0" stroke="#ffdb37" stroke-width="3.6"/>` : ""}
    ${b ? `<circle cx="${b[0]}" cy="${b[1]}" r="5.5" fill="#ffdb37" stroke-width="2.4"/>` : ""}</svg>`);
  e.setAttribute("aria-label", "Разрез рта: " + P.say + (voice ? ", горло дрожит" : "")); return e;
}
return mouth;
})();
