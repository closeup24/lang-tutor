"""Главная функция проекта: запись + текст → что с каждым звуком, ударением, словом и фразой.

Источники: слух с настройкой на язык (какой звук, долгота, ударение), свой разметчик (границы), Praat (тон).
"""
import json
from dataclasses import dataclass, field

import numpy as np

from . import MODELS, lang, recognizers as R, score as S
from .aligner import Aligner

limits_file = lambda code: MODELS / f"{code}_limits.json"


def greedy(lp) -> list[int]:
    """Что слышно без подсказки: самый вероятный звук каждого кадра, повторы склеены."""
    b = lp.argmax(-1); return [int(i) for i, q in zip(b, np.r_[-1, b[:-1]]) if i and i != q]


def unlike(a, b) -> float:
    """Насколько разные две цепочки звуков: 0 — одно и то же, 1 — ничего общего."""
    d = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        p, d[0] = d[0], i
        for j, y in enumerate(b, 1):
            p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (x != y))
    return d[-1] / max(len(a), len(b), 1)


OFF = -99.0
CLEAN = 75                                             # уровень, с которого звук считаем чистым: так его говорят 97 носителей из 100
SHARE, GRADE = (.5, .75, .9, .97, .99), (97, 92, 84, CLEAN, 55, 30, 5)
SINGLE = 2                                             # до двух слов — это уже не фраза: гласные тянутся, соседей нет, и мерка своя


def other(m) -> float:
    """Насколько вероятнее, что звук не тот: не одна лучшая замена, а все вместе — на живых учениках так видно больше ошибок (lab/learners.py)."""
    return float(2 * np.log(np.exp(np.maximum(m, -30) / 2).sum()))


def level(q, x: float) -> int:
    """Насколько чисто, 0–100. x — насколько вероятнее что-то другое, q — каким это число бывает у носителей (доли SHARE): lab/calibrate.py."""
    at = np.maximum.accumulate([*q, q[-1] + 4, q[-1] + 9]) + np.arange(7) * 1e-3
    return round(float(np.interp(x, at, GRADE)))


def mark(levels: list[int]) -> int:
    """Балл слова 0–100 по чистоте звуков, долготы и ударения: пополам среднее и худшее место. Так он ближе всего к оценкам экспертов и при этом падает от одной явной ошибки (lab/formula.py)."""
    return round(float(np.interp((min(levels) + sum(levels) / len(levels)) / 2, (5, 30, 55, 75, 90), (0, 30, 60, 85, 100))))


def severity(score: float, verdict: str, stress: bool = False) -> int:
    """Серьёзность 0–100: насколько ясно слышно другое. 50 — так говорит один носитель из ста, 80 — спутать уже нельзя. Сдвиг ударения слышат все, он не ниже 80."""
    x = float(np.interp(score, [0, 4, 8, 14], [20, 65, 80, 100]))
    return 0 if verdict == "ok" else round(min(49, max(35, x)) if verdict == "maybe" else max(80 if stress else 50, x))


@dataclass
class Phone:
    want: str
    heard: str
    verdict: str = "ok"  # ok | maybe | error
    kind: str = ""       # sound | length | missing
    score: float = 0.0   # насколько услышанное вероятнее ожидаемого (логарифм)
    start: float = 0.0
    end: float = 0.0
    bad: int = 0         # серьёзность 0–100
    level: int = 0       # чистота 0–100 по меркам носителей: звук
    long: int | None = None  # то же про долготу


@dataclass
class Word:
    text: str
    phones: list = field(default_factory=list)
    stress: dict | None = None  # только при ошибке: {want, heard — номера слогов, verdict, score}
    beat: int | None = None     # чистота ударения 0–100; None — судить не о чем

    @property
    def verdict(self):
        v = [p.verdict for p in self.phones] + ([self.stress["verdict"]] if self.stress else [])
        return "error" if "error" in v else "maybe" if "maybe" in v else "ok"

    @property
    def score(self):
        return mark([p.level if p.long is None else min(p.level, p.long) for p in self.phones] + ([] if self.beat is None else [self.beat]))


class Assessor:
    def __init__(self, code: str):
        self.L = lang(code)
        self.al = Aligner.load(code)
        self.names = self.L.PHONES + ["∅"]
        self.at = {p: i for i, p in enumerate(self.names)} | {p: self.L.PHONES.index(q) for p, q in self.L.FOLD.items()}
        f = limits_file(code)
        self.lim = json.load(open(f)) if f.exists() else None

    def limits(self, words) -> dict:
        """Пороги и мерка чистоты: для фразы свои, для одного-двух слов свои (lab/calibrate.py)."""
        return self.lim["word"] if len(words) <= SINGLE and "word" in self.lim else self.lim

    def evidence(self, wav, words, layers=None) -> dict:
        """Всё, что слух думает об этой записи при таком ожидаемом тексте. words — [[звуки] по словам]."""
        seq = [p for ps in words for p in ps]
        ids = [self.at[p] + 1 for p in seq]
        f = R.pxeus().layers(wav) if layers is None else layers
        lp = R.hear(f, self.L.CODE)
        sp = S.align(lp, ids)
        second = {}                                   # звуки, о которых спрашиваем исходную модель
        if at := [k for k, p in enumerate(seq) if p in self.L.ASK]:
            raw = R.pxeus().raw(f)
            for k in at:
                a, b = sp[k - 1][1] - 1 if k else 0, sp[k + 1][0] + 1 if k + 1 < len(sp) else len(lp)
                second[k] = R.pxeus().ask(raw, max(0, min(a, sp[k][0] - 1)), max(b, sp[k][1] + 1), *self.L.ASK[seq[k]][1:])
        al = [q for w in self.al(wav, words) for q in w]; vow = [i for i, p in enumerate(seq) if p in self.L.VOWELS]
        # последний слог перед паузой носители тянут — и краткий, и долгий
        tail = {i for i, n in zip(vow, vow[1:] + [len(seq)]) if n == len(seq) or any(al[j + 1][0] - al[j][1] > .15 for j in range(i, n))}
        return dict(second=second, seq=seq, ids=ids, lp=lp, sp=sp, m=S.margins(lp, ids, sp), al=al, tail=tail, dur=np.array([b - a for a, b in al]), fin=[j == len(ps) - 1 for ps in words for j in range(len(ps))])

    def swaps(self, p, to) -> list[int]:
        """Номера звуков, на которые p могут подменить: гласный — и с ударением, и без; он сам — не подмена."""
        bare = dict.fromkeys(q.lstrip("ˈ") for q in to); return [self.at[x] for q in bare if q != p.lstrip("ˈ") for x in (q, "ˈ" + q) if x in self.at]

    def masked(self, e, k, words, w, i) -> np.ndarray:
        """Замены звука k, за которые можно ругать: законные варианты вычеркнуты."""
        m = e["m"][k].copy()
        for q in self.L.allowed(words, w, i):
            m[self.at[q]] = OFF
        return m

    def length_features(self, e, i):
        """Признаки долготы: мнение слуха, длительность к темпу вокруг, длительность в мс, конец слова, слог перед паузой, какой гласный."""
        p = e["seq"][i]; s = p if p in self.L.SHORT else self.L.PAIR[p]; l = self.L.PAIR[s]
        ld = np.log(np.maximum(e["dur"], .02)); m = e["m"][i]
        return [float(np.clip(m[self.at[l]] - m[self.at[s]], -12, 12)), ld[i] - np.mean(ld[max(0, i - 8):i + 9]), ld[i], float(e["fin"][i]), float(i in e["tail"]), *(float(s == x) for x in self.L.SHORT)]

    def length(self, e, i, lim) -> float:
        """Насколько гласный похож на долгий: больше нуля — долгий."""
        return float(np.r_[(np.array(self.length_features(e, i)) - lim["mean"]) / lim["std"], 1] @ np.array(lim["w"]))

    def stress_scores(self, e, variants) -> list[dict[int, float]]:
        """Для каждого слова: насколько ударение на другом слоге вероятнее верного, {номер слога: логарифм}."""
        tasks, who, k = [], [], 0
        out = [{} for _ in variants]
        for n, d in enumerate(variants):
            if len(d) > 1:
                tasks.append((k, k + len(d[0]) - 1, [[self.at[p] + 1 for p in ps] for ps in d.values()])); who.append((n, list(d)))
            k += len(d[0])
        if tasks:
            for (n, ks), ll in zip(who, S.rescore(e["lp"], e["ids"], e["sp"], tasks)):
                out[n] = {q: float(x - ll[0]) for q, x in zip(ks[1:], ll[1:])}
        return out

    def fit(self, lp, ids, others) -> dict:
        """То ли слово сказано. gap — насколько запись похожа на что угодно больше, чем на ожидаемое (на звук); rival — на самое похожее из других слов others."""
        seqs = [[self.at[p] + 1 for _, ps in self.L.phonemize(t) for p in ps] for t in others]; mine = self.bare(ids)
        me, best, *rest = S.whole(lp, [ids, greedy(lp), *(z for z in seqs if z and unlike(mine, self.bare(z)) >= .5)]); return dict(gap=round(float(best - me) / len(ids), 1), rival=round(float(max(rest) - me), 1) if rest else -99.0)

    def bare(self, ids) -> list[str]:
        """Звуки без ударения и долготы: слова, которые отличаются только ими, — одно и то же слово."""
        return [self.L.FOLD.get(p, p).lstrip("ˈ").rstrip("ː") for p in (self.names[i - 1] for i in ids)]

    def __call__(self, wav, text, melody=True, layers=None, aim=None, others=None) -> dict:
        """aim — прицел тренировки (drills.aim): эти места ещё и сравниваем только с обычными подменами звука. Мест мало, замен мало, поэтому и шума меньше: ту же ошибку слышно лучше.
        others — какие ещё слова тут могли прозвучать: тогда в ответе есть, похоже ли сказанное на то, что просили (fit)."""
        L = self.L
        var = L.variants(text) if L.STRESS else None
        pw = L.phonemize(text); yo = L.yo(text) if hasattr(L, "yo") else [False] * len(pw)
        keep = [i for i, (_, ps) in enumerate(pw) if ps]
        pw, var, yo = [pw[i] for i in keep], [var[i] for i in keep] if var else None, [yo[i] for i in keep]
        words = [ps for _, ps in pw]
        if not words or len(wav) < 1600:
            return dict(words=[], score=0)
        lim = self.limits(words); th, lv = lim["th"], lim.get("levels")
        wav = np.asarray(wav, np.float32)
        e, out, k, near = self.evidence(wav, words, layers), [], 0, []
        stress = self.stress_scores(e, var) if var else [{}] * len(words)
        for n, (w, ps) in enumerate(pw):
            W = Word(w)
            if stress[n]:
                h, s = max(stress[n].items(), key=lambda x: x[1]); W.beat = level(lv["stress"], s) if lv else None
                if s > th["stress"]:
                    v = [i for i, p in enumerate(ps) if p in L.VOWELS]
                    want = next(j for j, i in enumerate(v) if ps[i].startswith("ˈ")) + 1
                    W.stress = dict(want=want, heard=h, verdict="error" if s > th["stress_err"] else "maybe", score=round(s, 2)); W.stress["bad"] = severity(s, W.stress["verdict"], True)
            for i, p in enumerate(ps):
                m = self.masked(e, k, words, n, i)
                if yo[n] and p in ("ˈo", "ˈɛ"):
                    m[self.at["ˈo"]] = m[self.at["ˈɛ"]] = OFF   # все и всё
                far, gone, m[-1] = other(m), float(m[-1]), OFF
                b = int(m.argmax()); s = float(m[b]); q = e["second"].get(k, 0)
                ph = Phone(p, p, score=round(s, 2), start=round(e["al"][k][0], 3), end=round(e["al"][k][1], 3))
                if lv:
                    ph.level = level(lv["sound"].get(p, lv["any"]), far)
                    if k in e["second"]:                 # похожий звук, который наш слух не различает («г» с придыханием): решает исходная модель
                        ph.level = min(ph.level, round(float(np.interp(q, [-6, 0, 2, 4, 8], [97, 84, 75, 55, 5]))))
                if aim and lv and (n, i) in aim["at"] and (z := self.swaps(p, aim["to"])):
                    x = e["m"][k][z]; near.append([n, i, level(lv["aim"].get(f"{aim['id']} {p}", lv["any"]), other(x)), self.names[z[int(x.argmax())]]])
                if W.stress and p in L.VOWELS:
                    pass                              # гласный другой, потому что ударение не там: это уже сказано
                elif q > 2:
                    ph.heard, ph.verdict, ph.kind, ph.score = L.ASK[p][0], "error" if q > 4 else "maybe", "sound", round(q, 2)
                elif s > th["warn"]:
                    ph.heard, ph.verdict, ph.kind = self.names[b], "error" if s > th["err"] else "maybe", "sound"
                elif gone > th["skip"]:              # «звук пропал»: носители так делают чаще, порог строже
                    ph.heard, ph.verdict, ph.kind, ph.score = "∅", "error" if gone > th["skip_err"] else "maybe", "missing", round(gone, 2)
                if p in L.PAIR and ph.verdict != "error":
                    long = p in L.LONG; z = self.length(e, k, lim) * (1 if long else -1)      # >0 — длина такая, как надо
                    t = lim["long" if long else "short"]
                    if lv:
                        ph.long = level(lv["long" if long else "short"], -z)
                    if z < t[1] or z < t[0] and (long or ph.end - ph.start >= .05):  # сомнение снимаем, если звук и правда короткий
                        ph.heard, ph.verdict, ph.kind, ph.score = L.PAIR[p], "error" if z < t[1] else "maybe", "length", round(-z, 2)
                ph.bad = severity(ph.score, ph.verdict); W.phones.append(ph); k += 1
            out.append(W)
        return dict(words=[dict(text=w.text, verdict=w.verdict, score=w.score, stress=w.stress, beat=w.beat, phones=[vars(p) for p in w.phones]) for w in out],
                    score=round(sum(w.score * len(w.phones) for w in out) / sum(len(w.phones) for w in out)), **(prosody(wav, out, L.VOWELS) if melody else {}), **(dict(aim=near) if aim else {}), **({} if others is None else self.fit(e["lp"], e["ids"], others)), heard=self.blind(e["lp"]))

    def blind(self, lp) -> str:
        return " ".join(self.names[i - 1] for i in greedy(lp))


def prosody(wav, words, vowels) -> dict:
    """Темп, паузы и движение тона."""
    import parselmouth
    pit = parselmouth.Sound(wav.astype(np.float64), 16000).to_pitch_ac(time_step=.01, pitch_floor=65, pitch_ceiling=450)
    f0, tf = pit.selected_array["frequency"], pit.xs()
    vo = f0[f0 > 0]
    ph = [p for w in words for p in w.phones if p.end > p.start]
    if not ph:
        return {}
    gaps = [round(b.phones[0].start - a.phones[-1].end, 2) for a, b in zip(words, words[1:])]
    speech = ph[-1].end - ph[0].start - sum(g for g in gaps if g > .15)
    last = f0[(tf > ph[-1].end - .45) & (tf < ph[-1].end + .05)]; last = last[last > 0]
    return dict(rate=round(sum(p.want in vowels for p in ph) / max(speech, .2), 1), pauses=[dict(after=words[i].text, sec=g) for i, g in enumerate(gaps) if g > .3],
                pitch_range=round(float(12 * np.log2(np.quantile(vo, .95) / np.quantile(vo, .05))), 1) if len(vo) > 5 else 0,
                ending="вверх" if len(last) > 8 and 12 * np.log2(np.mean(last[-5:]) / np.mean(last[:5])) > 1.5 else "вниз или ровно")
