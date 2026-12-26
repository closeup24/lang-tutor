"""Пороги и мерка чистоты — на записях, которых не было в обучении: носители (м+ж), бессмысленные и отдельные слова.   python lab/calibrate.py ru [сколько носителей каждого пола]

Для фразы и для одного-двух слов числа свои (assess.limits): у отдельного слова гласные тянутся, а соседей, по которым слух поправляет себя, нет.
"""
import json, random, sys, time
import numpy as np
sys.path.insert(0, "lab")
from cases import path
from feats import fleurs, train_natives, words
from pseudo import items
from report import save
from tutor import assess as As, audio, drills
c = sys.argv[1]; K = int((sys.argv + [120])[2]); a = As.Assessor(c); L = a.L; random.seed(4); t0 = time.time(); qu = lambda z, p: float(np.quantile(z, p)); logit = lambda x: 1 / (1 + np.exp(-x))


AIM = [s for s in drills.book(c).values() if s["kind"] == "sound"]


def phrases():
    """[(вид, запись, звуки по словам, варианты ударения)]"""
    used = {x[0] for x in train_natives(c)}; rows = [r for p in ("train", "dev") for r in fleurs(c, p, hi=12) if r[0] not in used]; random.shuffle(rows)
    Z = [("носители", f, t) for s in ("FEMALE", "MALE") for f, t, *_ in [r for r in rows if r[2] == s][:K]] + [("бессмысленные", path(*v, s), t) for v, s, t in items(c, "tune")]
    for kind, f, t in Z:
        var = L.variants(t) if L.STRESS else None; w = L.phonemize(t); keep = [i for i, (_, p) in enumerate(w) if p]; yield kind, audio.load(f), [w[i][1] for i in keep], [var[i] for i in keep] if var else None


def singles(*parts):
    for kind, x, W, t in words(c, *parts):
        if len(W) <= As.SINGLE: yield kind, x, W, L.variants(t) if L.STRESS and len(W) == 1 and "концы" not in kind and len(L.variants(t)) == 1 else None


def measure(rows):
    """Каждый звук каждой записи: насколько вероятнее что-то другое. Те же числа, что считает разбор."""
    R = []
    for kind, x, W, var in rows:
        e = a.evidence(x, W); k = 0; r = dict(kind=kind, sound=[], gone=[], long=[], aim=[], stress=[max(d.values()) for d in a.stress_scores(e, var) if d] if var else [])
        for n, ps in enumerate(W):
            r["aim"] += [(s["id"], ps[i], As.other(e["m"][k + i][z])) for s in AIM for g in drills.spots(L, s, ps) for i in g if (z := a.swaps(ps[i], s["heard"]))]
            for i, p in enumerate(ps):
                m = a.masked(e, k, W, n, i); r["sound"].append((p, float(m[:-1].max()), As.other(m))); r["gone"].append(float(m[-1]))
                if p in L.PAIR: r["long"].append((a.length_features(e, k), p in L.LONG))
                k += 1
        R.append(r)
    return R


FOREIGN = {"en": .92}                                 # отдельные английские слова читают и не носители: самые далёкие замеры каждого звука — это их акцент


def aims(N, qs):
    """Мерка прицела тренировки: насколько похож на свои обычные подмены этот звук у носителей. Мало замеров — подтягиваем к мерке упражнения, а её — к общей."""
    by, one, far = {}, {}, {}
    for r in N:
        for s, p, x in r["aim"]: far.setdefault((s, "люди" in r["kind"]), []).append(x)
    far = {s: qu(z, FOREIGN.get(c, 1)) for (s, men), z in far.items() if men}
    for r in N:
        for s, p, x in r["aim"]:
            if "люди" not in r["kind"] or x <= far[s]: by.setdefault(s, []).append(x); one.setdefault((s, p), []).append(x)
    pull = lambda z, to: (len(z) * qs(z) + 60 * to) / (len(z) + 60); every = qs([x for z in by.values() for x in z])
    return {f"{s} {p}": pull(z, pull(by[s], every)).round(2).tolist() for (s, p), z in one.items()}


def fit(x, y):                                        # измеритель долготы: логистическая регрессия
    w = np.zeros(x.shape[1])
    for _ in range(25): p = logit(x @ w); w += np.linalg.solve(x.T @ (x * (p * (1 - p))[:, None]) + np.eye(len(w)), x.T @ (y - p) - w)
    return w


def auc(z, y): r = z.argsort().argsort() + 1.; n = y.sum(); return (r[y == 1].sum() - n * (n + 1) / 2) / n / (len(y) - n)


def limits(R, name):
    """Пороги, измеритель долготы и мерка чистоты по этим записям."""
    N = [r for r in R if r["kind"] != "бессмысленные"]; worst = [m for r in N for _, m, _ in r["sound"]]; miss = [g for r in N for g in r["gone"]]; S = np.array([s for r in N for s in r["stress"]])
    out = dict(th=dict(warn=max(0, qu(worst, .97)), err=qu(worst, .99), skip=max(0, qu(miss, .985)), skip_err=qu(miss, .995))); X = {}; qs = lambda z: np.quantile(z, As.SHARE)
    for r in N:
        for p, _, m in r["sound"]: X.setdefault(p, []).append(m)
    every = qs([m for z in X.values() for m in z])      # редкий звук подтягиваем к общей мерке
    lv = dict(any=every.round(2).tolist(), sound={p: ((len(z) * qs(z) + 60 * every) / (len(z) + 60)).round(2).tolist() for p, z in sorted(X.items())}, aim=aims(N, qs))
    if len(S):
        out["th"] |= dict(stress=max(0, qu(S, .97)), stress_err=qu(S, .99)); lv["stress"] = qs(S).round(2).tolist(); P = np.array([s for r in R if r["kind"] == "бессмысленные" for s in r["stress"]])
        print(f"{name}: ударение, слов {len(S)}, другой слог вероятнее у {np.mean(S > 0):.1%}" + (f"; в бессмысленных словах — у {np.mean(P > 0):.1%} из {len(P)}" if len(P) else ""))
        if name == "фраза": save(c, "stress", dict(natives=round(100 * float(np.mean(S <= 0)), 1), words=len(S), pseudo=round(100 * float(np.mean(P <= 0)), 1) if len(P) else None))
    Q = [(f, y, u, r["kind"]) for u, r in enumerate(R) for f, y in r["long"]]
    if Q:
        x, y, g, kd = np.array([q[0] for q in Q], float), np.array([q[1] for q in Q], float), np.array([q[2] for q in Q]), np.array([q[3] for q in Q]); m, s = x.mean(0), x.std(0) + 1e-9; x = np.c_[(x - m) / s, np.ones(len(x))]; z = np.zeros(len(y))
        for f in range(5): z[g % 5 == f] = x[g % 5 == f] @ fit(x[g % 5 != f], y[g % 5 != f])      # судим записи, на которых не подбирали
        own = kd != "бессмысленные"; q = lambda v: [qu(v, .04), qu(v, .01)]; lo, hi = q(z[y == 1]), q(-z[y == 0]); r = (float(np.mean(z[y == 0] < lo[0])), float(np.mean(-z[y == 1] < hi[0])))
        print(f"{name}: долгота, AUC", {k: f"{auc(z[kd == k], y[kd == k]):.3f}" for k in dict.fromkeys(kd)}, f"| при 4% ложных краткий вместо долгого замечен {r[0]:.0%}, долгий вместо краткого {r[1]:.0%}")
        out |= dict(w=fit(x, y).tolist(), mean=m.tolist(), std=s.tolist(), long=lo, short=hi); lv |= dict(long=qs(-z[(y == 1) & own]).round(2).tolist(), short=qs(z[(y == 0) & own]).round(2).tolist())
        if name == "фраза": save(c, "length", dict(short=round(100 * r[0]), long=round(100 * r[1])))
    out["levels"] = lv; print(f"{name}: записей {len(R)}, звуков {len(worst)}, пороги", {k: round(v, 2) for k, v in out["th"].items()}, "реже 30 раз:", [p for p, z in X.items() if len(z) < 30], f"{time.time() - t0:.0f} с", flush=True); return out


out = limits(measure(phrases()), "фраза"); R = measure(singles("tune")); rough = lambda r: float(np.mean([m for *_, m in r["sound"]]))
if R:
    cut = qu([rough(r) for r in R if "люди" in r["kind"]] or [0], .9); out["word"] = limits([r for r in R if "люди" not in r["kind"] or rough(r) < cut], "слово")      # десятая часть вырезок нарезана мимо слова
json.dump(out, open(As.limits_file(c), "w"))
if R:                                                 # проверка: голоса и люди, которых не было ни в обучении, ни в порогах
    a.lim = out; T = measure(singles("test")); by = {}
    for r in T:
        for p, _, m in r["sound"]: by.setdefault(r["kind"], []).append(As.level(out["word"]["levels"]["sound"].get(p, out["word"]["levels"]["any"]), m))
        for f, y in r["long"]: by.setdefault(r["kind"] + ", долгота", []).append(As.level(out["word"]["levels"]["long" if y else "short"], float(np.r_[(np.array(f) - out["word"]["mean"]) / out["word"]["std"], 1] @ np.array(out["word"]["w"])) * (-1 if y else 1)))
        for s in r["stress"]: by.setdefault(r["kind"] + ", ударение", []).append(As.level(out["word"]["levels"]["stress"], s))
    ok = {k.removeprefix("слова: "): round(100 * float(np.mean(np.array(z) >= As.CLEAN))) for k, z in by.items()}; save(c, "clean", ok); print("новые голоса, чисто (75 и выше), %:", ok, f"{time.time() - t0:.0f} с")
