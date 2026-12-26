"""Границы звуков с шагом 10 мс: маленькая модель «звук = смесь гауссиан по MFCC», обученная на речи носителей.

Нужна для длительностей: большие модели точно слышат, какой звук, но не знают, где он начался и кончился.
Краткий и долгий гласный — одна модель, чтобы раскладка не подсказывала ответ о долготе.
"""
import pickle
from collections import deque

import numpy as np

from . import MODELS

HOP = 0.01
FOLD = {"aː": "a", "ɛː": "ɛ", "iː": "ɪ", "oː": "o", "uː": "u", "r̝̊": "r̝"}
file = lambda code: MODELS / f"{code}_aligner.pkl"


def mfcc(x: np.ndarray) -> np.ndarray:
    import kaldi_native_fbank as k
    o = k.MfccOptions()
    o.frame_opts.dither, o.frame_opts.snip_edges, o.frame_opts.frame_length_ms, o.frame_opts.frame_shift_ms = 0.0, False, 20, 10
    o.num_ceps, o.mel_opts.num_bins, o.use_energy = 13, 26, False
    f = k.OnlineMfcc(o)
    f.accept_waveform(16000, (x * 32768).tolist())
    f.input_finished()
    c = np.stack([f.get_frame(i) for i in range(f.num_frames_ready)])
    d = lambda a: (np.roll(a, -2, 0) * 2 + np.roll(a, -1, 0) - np.roll(a, 1, 0) - np.roll(a, 2, 0) * 2) / 10
    d1 = d(c)
    y = np.c_[c, d1, d(d1)]
    e = c[:, 0]
    loud = e > np.quantile(e, .3)
    return (y - y[loud].mean(0)) / (y[loud].std(0) + 1e-6)


class GMM:
    def __init__(self, k=4):
        self.k = k

    def fit(self, x, it=6, seed=0):
        r = np.random.default_rng(seed)
        k = min(self.k, max(1, len(x) // 60))
        self.mu = x[r.choice(len(x), k, replace=False)]; self.var = np.tile(x.var(0) + .05, (k, 1)); self.w = np.full(k, 1 / k)
        for _ in range(it):
            g = self._c(x); g = np.exp(g - np.logaddexp.reduce(g, 1, keepdims=True)); n = g.sum(0) + 1e-3
            self.w = n / n.sum(); self.mu = g.T @ x / n[:, None]; self.var = g.T @ x ** 2 / n[:, None] - self.mu ** 2 + .05
        return self

    def _c(self, x):
        return np.log(self.w) - .5 * (((x[:, None] - self.mu) ** 2 / self.var).sum(2) + np.log(self.var).sum(1))

    def ll(self, x):
        return np.logaddexp.reduce(self._c(x), 1)


def viterbi(em: np.ndarray, optional: np.ndarray, mind: int = 2):
    """em [кадр × состояние] → границы. optional — паузы, их можно пропустить. Каждый звук не короче mind кадров."""
    T, S = em.shape
    gone = np.full(S, -np.inf); hop = np.r_[False, False, optional[1:-1]][:S]; J = np.arange(S)      # hop: перед звуком стоит пауза, её можно перескочить
    # состояние раздваиваем: «вход» длиной mind кадров и «продолжение» — так держим минимум длины.
    # D — счёт за последние mind кадров: вся таблица на минуту речи заняла бы сотню мегабайт
    D = deque([gone] * mind, mind); st = np.zeros((T + 1, S), np.int32); src = np.full((T + 1, S), -1, np.int16)
    for t in range(mind, T + 1):
        t0 = t - mind
        if t0 == 0:
            ent = gone.copy(); fr = np.full(S, -1); ent[0] = 0
            if S > 1 and optional[0]: ent[1] = 0
        else:
            a = np.r_[-np.inf, D[0][:-1]]; b = np.where(hop, np.r_[-np.inf, -np.inf, D[0][:-2]][:S], -np.inf); two = b > a
            ent = np.where(two, b, a); fr = np.where(np.isfinite(ent), J - 1 - two, -1)
        new = ent + em[t0:t].sum(0); stay = D[-1] + em[t - 1]
        k = new > stay
        D.append(np.where(k, new, stay)); st[t] = np.where(k, t0, st[t - 1]); src[t] = np.where(k, fr, src[t - 1])
    j = S - 1 if not optional[-1] or D[-1][S - 1] >= D[-1][S - 2] else S - 2
    out, t = [None] * S, T
    while j >= 0 and t > 0:
        s, f = int(st[t, j]), int(src[t, j]); out[j] = (s, t); t, j = s, f
    return out


class Aligner:
    def __init__(self, gmm=None):
        self.g = gmm

    @staticmethod
    def states(words):
        """Слова → состояния с необязательной паузой между словами: [(звук, номер слова, номер звука) | пауза]."""
        s = [("sil", -1, -1)]
        for i, ps in enumerate(words):
            s += [(p, i, j) for j, p in enumerate(ps)] + [("sil", -1, -1)]
        return s

    def __call__(self, x, words):
        """→ [[(начало с, конец с) по звукам] по словам]"""
        f = mfcc(x); st = self.states(words)
        names = [FOLD.get(p, p) for p, *_ in st]
        ll = {n: self.g[n].ll(f) if n in self.g else np.full(len(f), -80.0) for n in set(names)}
        seg = viterbi(np.stack([ll[n] for n in names], 1), np.array([i < 0 for _, i, _ in st]))
        out = [[None] * len(w) for w in words]
        for (p, i, j), g in zip(st, seg):
            if i >= 0:
                out[i][j] = (g[0] * HOP, g[1] * HOP) if g else (0.0, 0.0)
        return out

    @classmethod
    def load(cls, code):
        return cls(pickle.load(open(file(code), "rb")))
