"""Граница «вышло» в тренировке — на живых учениках английского: каждый звук оценили эксперты, 0 — неверно, 2 — верно (speechocean762, проверочная часть).   python lab/aim_learners.py [сколько фраз]

Сколько верных по мнению экспертов звуков тренировка не засчитала бы и сколько неверных пропустила бы. По этим числам выбрано место границы в lab/calibrate.py.
"""
import collections, pickle, random, sys
import numpy as np, torch
from tutor import DATA, assess, audio, drills
a = assess.Assessor("en"); L = a.L; random.seed(1); B = [s for s in drills.book("en").values() if s["kind"] == "sound"]; Z = pickle.load(open(DATA / "ocean/test.pkl", "rb")); random.shuffle(Z); by = collections.defaultdict(lambda: ([], []))
for n, x in enumerate(Z[:int((sys.argv + [900])[1])]):
    W = [ps for _, ps in L.phonemize(x["text"].capitalize()) if ps]; k = 0
    if len(W) != len(x["words"]): continue
    e = a.evidence(audio.load(x["wav"]), W); lv = a.limits(W)["levels"]
    for ps, w in zip(W, x["words"]):
        mark = w["phones-accuracy"]
        for s in B if len(mark) == len(ps) else ():
            for i in (i for g in drills.spots(L, s, ps) for i in g):
                if (z := a.swaps(ps[i], s["heard"])) and (mark[i] >= 1.8 or mark[i] <= .5): by[s["id"]][mark[i] < 1].append(assess.level(lv["aim"].get(f"{s['id']} {ps[i]}", lv["any"]), assess.other(e["m"][k + i][z])) < assess.CLEAN)
        k += len(ps)
    if n % 40 == 39 and torch.cuda.is_available(): torch.cuda.empty_cache()      # соседям по видеокарте
for s, (g, b) in [*by.items(), ("все", [sum(z, []) for z in zip(*by.values())])]: print(f"{s:5s} верных {len(g):4d}, не засчитано {np.mean(g or [0]):4.0%}; неверных {len(b):3d}, пропущено {1 - np.mean(b or [1]):4.0%}")
