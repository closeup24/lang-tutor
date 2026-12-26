"""Замечает ли тренировка, что сказано другое слово, и не отвергает ли верное.   python lab/other_word.py cs

Свои — образцы упражнений и живые носители (lab/words.py), а ещё подмены звука из пар «на слух»: их надо судить, а не отвергать.
Чужие — соседнее слово того же упражнения (так бывает, когда человек повторил прежнее) и слова носителей не из упражнения. Сравниваем только слова, непохожие хотя бы наполовину.
"""
import random, sys, time
import numpy as np, soundfile as sf, soxr
sys.path.insert(0, "lab")
from feats import words
from report import save
from tutor import assess, drills
c = sys.argv[1]; a = assess.Assessor(c); t0 = time.time(); rnd = random.Random(5); rng = np.random.default_rng(3); B = drills.book(c); R = {k: [] for k in ("своё, голоса", "своё, люди", "подмена звука", "чужое из упражнения", "чужое со стороны")}; miss = []
bare = lambda t: a.bare([a.at[p] + 1 for _, ps in a.L.phonemize(t) for p in ps]); far = lambda x, y: assess.unlike(bare(x), bare(y)) >= .5


def sound(text, v):
    f = drills.sample(c, text, v)
    if not f.exists(): return None
    x, sr = sf.read(str(f), dtype="float32"); x = soxr.resample(x, sr, 16000).astype(np.float32); z = np.zeros(3200, np.float32); x = np.concatenate([z, x * .6, z]); return x + rng.normal(0, .001, len(x)).astype(np.float32)


def put(kind, s, asked, said, x, f):
    d = drills.judge(c, s, asked, a(x, asked, False, f, drills.aim(c, s, asked), [z["text"] for z in s["steps"]])); R[kind].append(bool(d["unsure"]))
    if d["unsure"] != kind.startswith("чужое"): miss.append(f"{kind}: {said}" + (f" вместо {asked}" if said != asked else ""))


hear = assess.R.pxeus().layers
for s in B.values():
    T = [x["text"] for x in s["steps"]]
    for i, t in enumerate(T):
        for v in (0, 1):
            if (x := sound(t, v)) is None: continue
            f = hear(x); put("своё, голоса", s, t, t, x, f); o = T[(i + 1) % len(T)]
            if far(t, o): put("чужое из упражнения", s, o, t, x, f)
    for e in s["ear"]:
        k = next((k for k in "ab" if drills.places(c, s, e[k])), None); o = k and e["b" if k == "a" else "a"]
        for v in (0, 1) if k else ():
            if (x := sound(o, v)) is not None: put("подмена звука", s, e[k], o, x, hear(x))
for kind, x, W, t in words(c, "test"):
    if "люди" not in kind or len(W) > assess.SINGLE or not (s := next((s for s in B.values() if drills.places(c, s, t)), None)): continue
    f = hear(x); put("своё, люди", s, t, t, x, f); o = rnd.choice(s["steps"])["text"]
    if far(t, o): put("чужое со стороны", s, o, t, x, f)
pc = lambda *k: round(100 * float(np.mean([v for q in k for v in R[q]])), 1)
print(c, *(f"{k} {pc(k)}% из {len(v)}" for k, v in R.items()), f"{time.time() - t0:.0f} с", sep="; "); print("  ", *miss[:12], sep=" | ")
save(c, "other", dict(caught=pc("чужое из упражнения", "чужое со стороны"), wrongly=pc("своё, голоса", "своё, люди", "подмена звука"), n=sum(map(len, R.values()))))
