"""Обучение разметчика границ на носителях обоих полов: старт от раскладки слуха, дальше уточняет себя сам.   python lab/train_aligner.py ru"""
import pickle, random, sys, time
from concurrent.futures import ProcessPoolExecutor
import numpy as np
sys.path.insert(0, "lab")
from tutor import audio, lang, recognizers as R, score as S
from tutor.aligner import FOLD, GMM, Aligner, file, mfcc
def seg(a): g, x, w = a; return Aligner(g)(x, w)
if __name__ == "__main__":
    from feats import fleurs
    c = sys.argv[1]; L = lang(c); t0 = time.time(); random.seed(11)
    rows = fleurs(c, "train", hi=11); random.shuffle(rows); rows = [q for q in rows if q[2] == "FEMALE"][:110] + [q for q in rows if q[2] == "MALE"][:90]; X, W, A = [], [], []
    for f, t, *_ in rows:
        x = audio.load(f); w = [p for _, p in L.phonemize(t) if p]; ids = [L.PHONES.index(L.FOLD.get(p, p)) + 1 for q in w for p in q]
        m = [(a + b) / 2 * R.FRAME for a, b in S.align(R.hear(R.pxeus().layers(x), c), ids)]
        b = [max(0, m[0] - .05)] + [(p + q) / 2 for p, q in zip(m, m[1:])] + [m[-1] + .05]
        X.append(x); W.append(w); A.append([(max(s, k - .07), min(e, k + .07)) for s, e, k in zip(b, b[1:], m)])
    def collect(A, F):
        P = {}
        for f, w, a in zip(F, W, A):
            k = np.ones(len(f), bool)
            for p, (s, e) in zip([p for q in w for p in q], a):
                s, e = int(s * 100), max(int(e * 100), int(s * 100) + 1); P.setdefault(FOLD.get(p, p), []).append(f[s:e]); k[s:e] = False
            P.setdefault("sil", []).append(f[k & (f[:, 0] < -.5)])
        return {p: np.concatenate(z) for p, z in P.items()}
    with ProcessPoolExecutor(6) as ex:
        F = list(ex.map(mfcc, X, chunksize=8))
        for it in range(4):
            g = {p: GMM(8 if len(z) > 3000 else 4).fit(z) for p, z in collect(A, F).items() if len(z) > 30}
            if it == 3: break
            A = [[s for q in r for s in q] for r in ex.map(seg, [(g, x, w) for x, w in zip(X, W)], chunksize=6)]
    pickle.dump(g, open(file(c), "wb")); print(f"{c}: разметчик, {len(g)} звуков, {time.time()-t0:.0f} с")
