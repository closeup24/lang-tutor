"""Второй слух: помогает ли, если подозрение нашего разбора подтверждает модель, которая слушает запись.   python lab/second.py ru [модель]"""
import json, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "lab")
import numpy as np
import exam
from alive import CAND, SAY, file
from calm import SKIP
from cases import VOICES, path
from listeners import listen
from tutor import OUT, api, assess, audio, coach
c = sys.argv[1]; M = sys.argv[2] if len(sys.argv) > 2 else "google/gemini-3.8-flash"; K = OUT / f"second_{c}.json"; memo = json.load(open(K, encoding="utf8")) if K.exists() else {}
a = assess.Assessor(c); V = {v[1].split(":")[0]: v for v in VOICES[c][:2]}; worst = lambda r, w=None: max([(q["bad"], q["word"]) for q in coach.issues(r, c) if w in (None, q["word"])] or [(0, "")])
VOICES[c] = VOICES[c][:2]; E = [x for x in exam.run(c, a) if len(x[0]) < 7]
P = [("ошибка", path(*V[v], s[2]), s[1], b, s[3]) for s, v, _, b in E] + [("верная", path(*V[v], s[1]), s[1], g, None) for s, v, g, _ in E]
P += [("живая", f, SAY[c][i], a(audio.load(f), SAY[c][i], False, exam.layers(f)), None) for m in CAND if not m.startswith(SKIP) for i in range(3) if (f := file(m, c, i)).exists()]
def one(p):
    k = f"{M}|{p[1].name}"
    if k not in memo: t = time.time(); r = listen(M, c, p[2], p[1]); memo[k] = dict(r, sec=round(time.time() - t, 1))
    return memo[k]
with ThreadPoolExecutor(12) as ex: G = list(ex.map(one, P))
json.dump(memo, open(K, "w", encoding="utf8"), ensure_ascii=False); n = lambda x: "".join(q for q in x.replace("\u0301", "").lower() if q.isalnum()); sec = sorted(g["sec"] for g in G)
def rule(hi, lo):
    """Поправляем, если сами уверены (≥ hi) или подозреваем (≥ lo), а второй слух назвал то же слово."""
    f = lambda p, g: any(q["bad"] >= hi or q["bad"] >= lo and n(q["word"]) == n(g["word"]) for q in coach.issues(p[3], c) if p[4] in (None, q["word"]))
    return [round(100 * float(np.mean([f(p, g) for p, g in zip(P, G) if p[0] == k]))) for k in ("ошибка", "верная", "живая")]
print(f"{c} {M}: записей {len(P)}, ответ {sec[len(sec)//2]} с, 90% ≤ {sec[int(len(sec)*.9)]} с, ${api.spent['usd']:.3f}, без ответа {sum('error' in g for g in G)}"); print("   одна модель: слово названо у ошибок / что-то названо у верных / у живых:", [round(100 * float(np.mean([(n(g["word"]) == n(p[4]) if p[4] else bool(g["word"])) for p, g in zip(P, G) if p[0] == k]))) for k in ("ошибка", "верная", "живая")])
for hi in (75, 65, 55, 35): print(f"   сами с {hi}: {rule(hi, 999)}")
for hi in (999, 90, 80, 75): print(f"   сами с {hi}, со вторым слухом с 35: {rule(hi, 35)}, с 20: {rule(hi, 20)}")
