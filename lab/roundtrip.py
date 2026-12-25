"""Круговой тест: запись → услышанные звуки + длительности → голос MBROLA → Microsoft Transcribe → сравнение текстов.   python lab/roundtrip.py cs

Если звуки и длины сняты верно, чужой голос должен быть понятен. Рядом — два контроля: сама запись и звуки из правил чтения.
Русского голоса у MBROLA нет, поэтому для русского — только точность распознавания слов.
"""
import random, re, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "lab")
from feats import fleurs
from report import save
from tutor import OUT, api, assess, audio, synth
c = sys.argv[1]; N = int(sys.argv[2]) if len(sys.argv) > 2 else 24
seen, T = set(), []
for f, t, _, n in fleurs(c, "dev", 4, 12):
    if n not in seen: seen.add(n); T.append((f, t))
random.seed(2); T = random.sample(T, N)
clean = lambda t: re.sub(r"[^\w ]", "", t.lower().replace("ё", "е")).split()
def dist(a, b):
    d = list(range(len(b) + 1))
    for p in a:
        q = d[:]; d[0] += 1
        for j, z in enumerate(b, 1): d[j] = min(q[j] + 1, d[j - 1] + 1, q[j - 1] + (p != z))
    return d[-1]
J = []
if c == "ru": J = [(t, dict(запись=audio.load(f))) for f, t in T]
else:
    a = assess.Assessor(c)
    for f, t in T:
        x = audio.load(f); w = [p for _, p in a.L.phonemize(t) if p]; e = a.evidence(x, w)
        def timed(seq, al):                                     # длительности записи + паузы между звуками
            out = []
            for i, (p, (s, z)) in enumerate(zip(seq, al)):
                if i and s - al[i - 1][1] > .06: out.append(("_", (s - al[i - 1][1]) * 1000))
                out.append((p, max(35, (z - s) * 1000)))
            return out
        heard = a.blind(e["lp"]).split(); al = [q for z in a.al(x, [heard]) for q in z]; v = dict(f0=125, f1=90)
        J.append((t, dict(запись=x, правила=synth.mbrola(timed(e["seq"], e["al"]), **v), услышанное=synth.mbrola(timed(heard, al), **v))))
def go(j): return {k: api.transcribe(audio.wav_bytes(v), c)["text"] for k, v in j[1].items()}
with ThreadPoolExecutor(12) as ex: R = list(ex.map(go, J))
out = []
for k, n in (("запись", "Сама запись носителя"), ("правила", "Звуки из правил чтения чужим голосом"), ("услышанное", "Услышанные звуки чужим голосом")):
    if k not in R[0]: continue
    W = sum(dist(clean(t), clean(r[k])) for (t, _), r in zip(J, R)) / sum(len(clean(t)) for t, _ in J); B = sum(dist(" ".join(clean(t)), " ".join(clean(r[k]))) for (t, _), r in zip(J, R)) / sum(len(" ".join(clean(t))) for t, _ in J)
    print(f"{n:38} слов верно {1-W:.0%}, букв {1-B:.0%}"); out.append([n, f"{1-W:.0%}", f"{1-B:.0%}"])
    if k == "запись": save(c, "stt", dict(words=round(100 * (1 - W)), letters=round(100 * (1 - B)), n=N))
if len(out) > 1: save(c, "round", out)
print("потрачено $", round(api.spent["usd"], 4))
