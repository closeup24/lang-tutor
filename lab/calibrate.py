"""Пороги и мерка чистоты — на записях, которых не было в обучении: носители (м+ж), бессмысленные и отдельные слова.   python lab/calibrate.py ru [сколько носителей каждого пола]

Разбор беседы судит строго в пользу человека: замечание получает не больше трёх носителей из ста. В тренировке звук один, и промах в обе стороны одинаково плох — похвалить за чужой звук или не засчитать верный.
Поэтому граница «вышло» там стоит, где тех и других ошибок почти поровну. Подмены берём у тех же носителей: звучит «кіт», а мы будто просили «кит». У живых учеников звук чаще застревает посередине,
поэтому у ясных пар граница сдвинута к носителям: на живых учениках ошибки обоих видов сравнялись именно так (lab/aim_learners.py).

Для фразы и для одного-двух слов числа свои (assess.limits): у отдельного слова гласные тянутся, а соседей, по которым слух поправляет себя, нет.
"""
import json, random, sys, time
import numpy as np
sys.path.insert(0, "lab")
from cases import path
from feats import fleurs, train_natives, words
from pseudo import items
from report import save
from tutor import assess as As, audio, drills, score as S
c = sys.argv[1]; K = int((sys.argv + [120])[2]); a = As.Assessor(c); L = a.L; random.seed(4); t0 = time.time(); qu = lambda z, p: float(np.quantile(z, p)); logit = lambda x: 1 / (1 + np.exp(-x))


AIM = [s for s in drills.book(c).values() if s["kind"] == "sound"]
bare = lambda p: L.FOLD.get(p, p).lstrip("ˈ")
NEAR = {(s["id"], p): set() for s in AIM for p in s["phones"]}      # между какими звуками бывает наш: туда его и «просим», когда проверяем «звук пропал»
for s in AIM:
    if "∅" in s["heard"]:
        for x in [x["text"] for x in s["steps"]] + [e["a"] for e in s["ear"]]:
            for _, ps in L.phonemize(x):
                for g in drills.spots(L, s, ps):
                    for i in g: NEAR[s["id"], L.FOLD.get(ps[i], ps[i])].add((bare(ps[i - 1]) if i else "", bare(ps[i + 1]) if i + 1 < len(ps) else ""))


def swapped(e, W):
    """Будто просили звук из упражнения, а сказали его обычную подмену: [(упражнение, звук, насколько подмена вероятнее)]."""
    out, tasks, who, k = [], [], [], 0
    for ps in W:
        for s in AIM:
            at = {i for g in drills.spots(L, s, ps) for i in g}; heard = {h.lstrip("ˈ") for h in s["heard"]}
            for i, p in enumerate(ps):
                if i not in at and not s["seq"] and bare(p) in heard:
                    v = L.FOLD.get(p, p) in L.VOWELS; T = [q for q in s["phones"] if (q in L.VOWELS) == v and (not v or (q[0] == "ˈ") == (p[0] == "ˈ"))]; m = e["m"][k + i]
                    if T: q = max(T, key=lambda q: m[a.at[q]]); out.append((s["id"], q, As.other(m[a.swaps(q, s["heard"])] - m[a.at[q]])))
            for q in s["phones"] if "∅" in heard else ():
                for i in range(len(ps) + 1):
                    if (bare(ps[i - 1]) if i else "", bare(ps[i]) if i < len(ps) else "") in NEAR[s["id"], q]:
                        l, r = max(0, i - 1), min(len(ps) - 1, i); seg = [a.at[p] + 1 for p in ps[l:r + 1]]; j = i - l
                        tasks.append((k + l, k + r, [seg[:j] + [a.at[q] + 1] + seg[j:], seg] + [seg[:j] + [z + 1] + seg[j:] for z in a.swaps(q, s["heard"]) if a.names[z] != "∅"])); who.append((s["id"], q))
        k += len(ps)
    return out + [(*w, As.other(ll[1:] - ll[0])) for w, ll in zip(who, S.rescore(e["lp"], e["ids"], e["sp"], tasks) if tasks else ())]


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
        e = a.evidence(x, W); k = 0; D = [d for d in a.stress_scores(e, var) if d] if var else []
        r = dict(kind=kind, sound=[], gone=[], long=[], aim=[], swap=swapped(e, W), stress=[max(d.values()) for d in D], moved=[max(0, *(y for q, y in d.items() if q != j)) - d[j] if len(d) > 1 else -d[j] for d in D for j in [random.choice(list(d))]])
        for n, ps in enumerate(W):
            r["aim"] += [(s["id"], ps[i], As.other(e["m"][k + i][z])) for s in AIM for g in drills.spots(L, s, ps) for i in g if (z := a.swaps(ps[i], s["heard"]))]
            for i, p in enumerate(ps):
                m = a.masked(e, k, W, n, i); r["sound"].append((p, float(m[:-1].max()), As.other(m))); r["gone"].append(float(m[-1]))
                if p in L.PAIR: r["long"].append((a.length_features(e, k), p in L.LONG))
                k += 1
        R.append(r)
    return R


FOREIGN = {"en": .92}                                 # отдельные английские слова читают и не носители: самые далёкие замеры каждого звука — это их акцент


def edge(good, bad):
    """Граница «вышло»: (граница, доля отвергнутых верных, доля пропущенных подмен). Зря не засчитать — в полтора раза хуже: верных попыток больше, и обидно."""
    good, bad = np.sort(good), np.sort(bad); t = np.unique(np.r_[good, bad]); no = lambda t: 1 - np.searchsorted(good, t, "right") / len(good); miss = lambda t: np.searchsorted(bad, t, "right") / len(bad)
    e, q = float(t[np.argmin(np.maximum(1.5 * no(t), miss(t)))]), qu(good, .97); e = min(e, (e + q) / 2); return e, float(no(e)), float(miss(e))


def scale(good, bad, t):
    """Мерка из пяти чисел (assess.level): 97, 92 и 84 — у носителей, 75 — граница, 55 — на полпути к обычной подмене."""
    a = [qu(good, p) for p in (.5, .75, .9)]; top = t
    for i in (2, 1, 0): top = a[i] = min(a[i], top - .5)
    return [round(float(x), 2) for x in (*a, t, t + np.clip((np.median(bad) - t) / 2 if len(bad) else 4, 1, 4))]


def aims(N, name):
    """Мерка прицела тренировки. Мало замеров — границу подтягиваем к обычной для языка."""
    good, bad, far = {}, {}, {}
    for r in N:
        for s, p, x in r["aim"]: far.setdefault((s, "люди" in r["kind"]), []).append(x)
        for s, p, x in r["swap"]: bad.setdefault((s, p), []).append(x)
    far = {s: qu(z, FOREIGN.get(c, 1)) for (s, men), z in far.items() if men}
    for r in N:
        for s, p, x in r["aim"]:
            if "люди" not in r["kind"] or x <= far[s]: good.setdefault((s, p), []).append(x)
    few = {k: min(len(z), len(bad.get(k, ()))) for k, z in good.items()}; E = {k: edge(good[k], bad[k]) for k in good if few[k] > 7}; usual = float(np.median([E[k][0] for k in E if few[k] >= 40] or [0]))
    print(f"{name}: граница обычно {usual:.1f};", *(f"{s} {p} {t:.1f}: верных отвергнуто {no:.0%}, подмен пропущено {miss:.0%} ({few[s, p]})" for (s, p), (t, no, miss) in E.items()), sep="\n   ")
    return {f"{s} {p}": scale(z, bad.get((s, p), []), (few[s, p] * E.get((s, p), (usual,))[0] + 30 * usual) / (few[s, p] + 30)) for (s, p), z in good.items()}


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
    lv = dict(any=every.round(2).tolist(), sound={p: ((len(z) * qs(z) + 60 * every) / (len(z) + 60)).round(2).tolist() for p, z in sorted(X.items())}, aim=aims(N, name))
    if len(S):
        out["th"] |= dict(stress=max(0, qu(S, .97)), stress_err=qu(S, .99)); lv["stress"] = qs(S).round(2).tolist(); P = np.array([s for r in R if r["kind"] == "бессмысленные" for s in r["stress"]])
        print(f"{name}: ударение, слов {len(S)}, другой слог вероятнее у {np.mean(S > 0):.1%}" + (f"; в бессмысленных словах — у {np.mean(P > 0):.1%} из {len(P)}" if len(P) else ""))
        M = np.array([m for r in N for m in r["moved"]]); t, no, miss = edge(S, M); lv["stress"] = scale(S, M, t); print(f"{name}: ударение, граница {t:.1f}: верных отвергнуто {no:.0%}, сдвинутых пропущено {miss:.0%}")
        if name == "фраза": save(c, "stress", dict(natives=round(100 * float(np.mean(S <= 0)), 1), words=len(S), pseudo=round(100 * float(np.mean(P <= 0)), 1) if len(P) else None))
    Q = [(f, y, u, r["kind"]) for u, r in enumerate(R) for f, y in r["long"]]
    if Q:
        x, y, g, kd = np.array([q[0] for q in Q], float), np.array([q[1] for q in Q], float), np.array([q[2] for q in Q]), np.array([q[3] for q in Q]); m, s = x.mean(0), x.std(0) + 1e-9; x = np.c_[(x - m) / s, np.ones(len(x))]; z = np.zeros(len(y))
        for f in range(5): z[g % 5 == f] = x[g % 5 == f] @ fit(x[g % 5 != f], y[g % 5 != f])      # судим записи, на которых не подбирали
        own = kd != "бессмысленные"; q = lambda v: [qu(v, .04), qu(v, .01)]; lo, hi = q(z[y == 1]), q(-z[y == 0]); r = (float(np.mean(z[y == 0] < lo[0])), float(np.mean(-z[y == 1] < hi[0])))
        print(f"{name}: долгота, AUC", {k: f"{auc(z[kd == k], y[kd == k]):.3f}" for k in dict.fromkeys(kd)}, f"| при 4% ложных краткий вместо долгого замечен {r[0]:.0%}, долгий вместо краткого {r[1]:.0%}")
        out |= dict(w=fit(x, y).tolist(), mean=m.tolist(), std=s.tolist(), long=lo, short=hi); g, b = z[(y == 1) & own], z[(y == 0) & own]; t, no, miss = edge(-g, -b); lv |= dict(long=scale(-g, -b, t), short=scale(b, g, max(-t, qu(b, .97))));      # одинокое краткое слово тянут и носители: тут вдвойне осторожно
        print(f"{name}: долгота, граница {t:.2f}: долгих отвергнуто {no:.0%}, кратких вместо них пропущено {miss:.0%}")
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
