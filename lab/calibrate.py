"""Пороги — на записях, которых не было в обучении: носители (м+ж) и бессмысленные слова.   python lab/calibrate.py ru"""
import json, random, sys
import numpy as np
sys.path.insert(0, "lab")
from cases import path
from feats import fleurs, train_natives
from pseudo import items
from report import save
from tutor import assess as As, audio
c = sys.argv[1]; a = As.Assessor(c); L = a.L; random.seed(4)
used = {x[0] for x in train_natives(c)}; rows = [r for p in ("train", "dev") for r in fleurs(c, p, hi=12) if r[0] not in used]; random.shuffle(rows)
K = 70 if c in ("ru", "cs") else 45                                  # на процессоре фраза обходится в несколько секунд
N = [r[:3] for r in rows if r[2] == "FEMALE"][:K] + [r[:3] for r in rows if r[2] == "MALE"][:K]
P = [(path(*v, s), t, "pseudo") for v, s, t in items(c, "tune")]
X, Y, G, Kd, worst, miss, SW, SP = [], [], [], [], [], [], [], []
for u, (f, t, kind) in enumerate(N + P):
    var = L.variants(t) if L.STRESS else None; w = L.phonemize(t); keep = [i for i, (_, p) in enumerate(w) if p]; W = [w[i][1] for i in keep]
    e = a.evidence(audio.load(f), W); k = 0
    if var: (SP if kind == "pseudo" else SW).extend(max(d.values()) for d in a.stress_scores(e, [var[i] for i in keep]) if d)
    for n, ps in enumerate(W):
        for i, p in enumerate(ps):
            if p in L.PAIR: X.append(a.length_features(e, k)); Y.append(p in L.LONG); G.append(u); Kd.append(kind)
            if kind != "pseudo": m = a.masked(e, k, W, n, i); miss.append(m[-1]); worst.append(m[:-1].max())
            k += 1
qu = lambda z, p: float(np.quantile(z, p))
out = dict(th=dict(warn=max(0, qu(worst, .97)), err=qu(worst, .99), skip=max(0, qu(miss, .985)), skip_err=qu(miss, .995)))
if L.STRESS:
    out["th"] |= dict(stress=max(0, qu(SW, .97)), stress_err=qu(SW, .99)); S = np.array(SP)
    print(f"ударение: слов у носителей {len(SW)}, другой слог вероятнее у {np.mean(np.array(SW) > 0):.1%}; в бессмысленных словах — у {np.mean(S > 0):.1%} из {len(S)}")
    save(c, "stress", dict(natives=round(100 * float(np.mean(np.array(SW) <= 0)), 1), words=len(SW), pseudo=round(100 * float(np.mean(S <= 0)), 1) if len(S) else None))
if X:                                                                         # измеритель долготы: логистическая регрессия
    X, Y, G, Kd = np.array(X, float), np.array(Y, float), np.array(G), np.array(Kd); m, s = X.mean(0), X.std(0) + 1e-9; X = np.c_[(X - m) / s, np.ones(len(X))]
    def fit(x, y):
        w = np.zeros(x.shape[1])
        for _ in range(25): p = 1 / (1 + np.exp(-x @ w)); w += np.linalg.solve(x.T @ (x * (p * (1 - p))[:, None]) + np.eye(len(w)), x.T @ (y - p) - w)
        return w
    z = np.zeros(len(Y))
    for f in range(5): z[G % 5 == f] = X[G % 5 == f] @ fit(X[G % 5 != f], Y[G % 5 != f])
    def auc(z, y): r = z.argsort().argsort() + 1.; n = y.sum(); return (r[y == 1].sum() - n * (n + 1) / 2) / n / (len(y) - n)
    q = lambda z: [qu(z, .04), qu(z, .01)]; lo, hi = q(z[Y == 1]), q(-z[Y == 0]); r = (float(np.mean(z[Y == 0] < lo[0])), float(np.mean(-z[Y == 1] < hi[0])))
    print("долгота, AUC:", {k: f"{auc(z[Kd == v], Y[Kd == v]):.3f}" for k, v in (("жен", "FEMALE"), ("муж", "MALE"), ("бессмысленные", "pseudo"))}, f"| при 4% ложных: краткий вместо долгого замечен {r[0]:.0%}, долгий вместо краткого {r[1]:.0%}")
    out |= dict(w=fit(X, Y).tolist(), mean=m.tolist(), std=s.tolist(), long=lo, short=hi); save(c, "length", dict(short=round(100 * r[0]), long=round(100 * r[1])))
json.dump(out, open(As.limits_file(c), "w")); print("пороги", {k: round(v, 2) for k, v in out["th"].items()})
