"""Какой балл слова и фразы лучше всего совпадает с мнением людей. Считает по готовому разбору lab/learners.py, без видеокарты.   python lab/formula.py

Английский: корреляция с баллом экспертов (1 — полностью вместе). Подбираем на половине train, судим по test: там другие ученики.
Чешский: как часто балл верно отличает носителя от ученика A2 (0,5 — наугад).
"""
import collections, sys
import numpy as np, torch
sys.path.insert(0, "lab")
from report import save
from tutor import OUT
r = lambda x, y: float(np.corrcoef(x, y)[0, 1]); auc = lambda p, n: float(np.mean([(np.array(n) < x).mean() + .5 * (np.array(n) == x).mean() for x in p]))


def marks(w):                                         # чистота всего, что слышно в слове: звуки, долгота, ударение
    return [min(p["level"], 100 if p["long"] is None else p["long"]) for p in w["phones"]] + ([w["beat"]] if w["beat"] is not None else [])


def low(z, k): z = sorted(z)[:k]; return sum(z) / len(z)


WORD = {"как было": lambda w: w["score"], "среднее": lambda w: np.mean(marks(w)), "худший звук": lambda w: min(marks(w)), "два худших": lambda w: low(marks(w), 2), "пополам среднее и худший": lambda w: .5 * np.mean(marks(w)) + .5 * min(marks(w)),
        "среднее 0,7": lambda w: .7 * np.mean(marks(w)) + .3 * min(marks(w)), "среднее 0,3": lambda w: .3 * np.mean(marks(w)) + .7 * min(marks(w)), "геометрическое": lambda w: np.exp(np.mean(np.log(np.maximum(marks(w), 3)))),
        "без ударения": lambda w: .5 * np.mean([p["level"] for p in w["phones"]]) + .5 * min(p["level"] for p in w["phones"]), "среднее без ударения": lambda w: np.mean([p["level"] for p in w["phones"]])}


def phrase(words, f): n = [len(w["phones"]) for w in words]; return float(np.average([f(w) for w in words], weights=n))


if __name__ == "__main__":
    if (f := OUT / "learners_en.pt").exists():
        Z = torch.load(f, weights_only=False); key = lambda t: "".join(c for c in t.lower() if c.isalpha()); D = collections.defaultdict(list); bad = 0
        for z in Z:
            W = z["r"]["words"]; T = z["truth"]["words"]
            if len(W) != len(T) or any(key(a["text"]) != key(b[0]) for a, b in zip(W, T)): bad += 1; continue
            D[z["part"]].append((W, T, z["truth"]))
        print("en: фраз", {k: len(v) for k, v in D.items()}, "не совпали слова:", bad)
        for n, g in WORD.items():
            out = []
            for part in ("train", "test"):
                x, y = zip(*[(g(w), t[1]) for W, T, _ in D[part] for w, t in zip(W, T)]); a, b = zip(*[(phrase(W, g), q["acc"]) for W, _, q in D[part]]); out += [r(x, y), r(a, b)]
            print(f"  {n:26s} слово {out[0]:.3f} / {out[2]:.3f}   фраза {out[1]:.3f} / {out[3]:.3f}")
            if n == "как было": P = dict(word=round(out[2], 2), phrase=round(out[3], 2), n=len(D["test"]))
        # чутьё к отдельному звуку: эксперты поставили 0–1 из 2
        for part in ("train", "test"):
            G, B = [], []
            for W, T, _ in D[part]:
                for w, t in zip(W, T):
                    if len(w["phones"]) == len(t[3]):
                        for p, v in zip(w["phones"], t[3]): (B if v < 1 else G if v > 1.7 else []).append(p["level"])
            print(f"  звук ({part}): верный {np.mean(G):.0f}, неверный {np.mean(B):.0f}, отличаем в {auc(G[:4000], B):.3f} случаев; чистых (75+) среди верных {np.mean(np.array(G) >= 75):.0%}, среди неверных {np.mean(np.array(B) >= 75):.0%} из {len(B)}")
        save("en", "people", P | dict(tell=round(100 * auc(G[:4000], B)), good=round(float(np.mean(G))), bad=round(float(np.mean(B)))))      # последняя часть — test: этих учеников подбор не видел
    if (f := OUT / "learners_cs.pt").exists():
        Z = [z for z in torch.load(f, weights_only=False) if z["r"]["words"]]
        for n, g in WORD.items():
            S = collections.defaultdict(lambda: collections.defaultdict(list))
            for z in Z: S[z["part"]][z["who"]].append(phrase(z["r"]["words"], g))
            all_, one = ({p: [np.mean(v) for v in s.values() if len(v) > 2] for p, s in S.items()}, {p: [x for v in s.values() for x in v] for p, s in S.items()})
            print(f"  cs {n:26s} по фразе {auc(one['носитель'], one['ученик']):.3f}, по человеку {auc(all_['носитель'], all_['ученик']):.3f}; носитель {np.mean(one['носитель']):.0f}, ученик {np.mean(one['ученик']):.0f}")
            if n == "как было": save("cs", "people", dict(tell=round(100 * auc(all_["носитель"], all_["ученик"])), good=round(float(np.mean(one["носитель"]))), bad=round(float(np.mean(one["ученик"]))), n=len(Z)))
