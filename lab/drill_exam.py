"""Честна ли тренировка: верное слово должно пройти (уровень 75 и выше), подмена звука — нет.   python lab/drill_exam.py cs [--all]

Подмены — записанные пары «на слух»: просим «řeka», а звучит «reka». Их читают нейроголоса, поэтому это проверка чутья, а не доля ошибок у живых.
Верные слова — и голоса, и живые носители, которых не было ни в обучении, ни в порогах (lab/words.py).
"""
import collections, sys, time
import numpy as np, soundfile as sf, soxr
sys.path.insert(0, "lab")
from feats import words
from report import save
from tutor import assess, drills
c = sys.argv[1]; a = assess.Assessor(c); t0 = time.time(); R = collections.defaultdict(lambda: dict(good=[], bad=[], man=[], miss=[], slip=[])); rng = np.random.default_rng(3); FEW = 6 if "--all" not in sys.argv else 99


def sound(text, v):
    f = drills.sample(c, text, v)
    if not f.exists(): return None
    x, sr = sf.read(str(f), dtype="float32"); x = soxr.resample(x, sr, 16000).astype(np.float32); z = np.zeros(3200, np.float32); x = np.concatenate([z, x * .6, z]); return x + rng.normal(0, .001, len(x)).astype(np.float32)


def judge(s, asked, x, f=None): return drills.judge(c, s, asked, a(x, asked, False, f, drills.aim(c, s, asked)))


for s in drills.book(c).values():
    for e in s["ear"]:
        k = next((k for k in "ab" if drills.places(c, s, e[k]) and (s["kind"] != "stress" or len(a.L.variants(e[k])[0]) > 1)), None)
        if not k: continue                             # оба чтения законны («за́мок» и «замо́к»): такую пару только слушают
        for v in range(drills.VOICES):
            for said, key in ((e[k], "good"), (e["b" if k == "a" else "a"], "bad")):
                x = sound(said, v)
                if x is None: continue
                d = judge(s, e[k], x); q = R[s["id"]]
                if d["unsure"]: q["miss"].append(f"{e[k]}←{said} v{v}"); continue
                q[key].append(d["level"])
                if d["got"] != (key == "good"): q["slip"].append(f"{e[k]}←{said} v{v} {d['level']}{' «' + d['letter'] + '»' if d['letter'] else ''}")
for kind, x, W, t in words(c, "test"):                 # живые носители: чего зря не засчитали бы
    if "люди" not in kind or len(W) > assess.SINGLE: continue
    f = assess.R.pxeus().layers(x)
    for s in drills.book(c).values():
        if drills.places(c, s, t) and not (d := judge(s, t, x, f))["unsure"]: R[s["id"]]["man"].append(d["level"])
ok = lambda z: f"{np.mean(np.array(z) >= assess.CLEAN):4.0%}" if z else "   —"; pc = lambda z: round(100 * float(np.mean(np.array(z) >= assess.CLEAN)))
for k, q in R.items(): print(f"{k:4s} верное прошло: голоса {ok(q['good'])}, люди {ok(q['man'])} из {len(q['man']):3d}   подмена прошла {ok(q['bad'])} из {len(q['bad']):2d} (средний {np.mean(q['bad'] or [0]):.0f})  не разобрал {len(q['miss'])}", "|", *q["slip"][:FEW])
G, B, M = ([x for q in R.values() for x in q[k]] for k in ("good", "bad", "man"))
print(c, f"ИТОГО: верное прошло — голоса {pc(G)}% из {len(G)}, люди {pc(M)}% из {len(M)}; подмена не прошла {100 - pc(B)}% из {len(B)}; {time.time() - t0:.0f} с")
save(c, "drill", dict(right=pc(G), people=pc(M), wrong=100 - pc(B), n=len(G) + len(B)))
