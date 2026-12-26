"""Не придирается ли к живой речи: фразы, которые бегло и с чувством читают голоса разных фирм (lab/alive.py). Ошибок в них нет.   python lab/calm.py ru cs"""
import collections, sys
sys.path.insert(0, "lab")
from alive import CAND, SAY, file
from exam import layers
from tutor import assess, audio, coach
SKIP = ("x-ai/", "bytedance", "speechify", "assemblyai", "qwen/")      # эти говорят с заметным акцентом сами
for c in sys.argv[1:] or ["ru", "cs"]:
    a = assess.Assessor(c); R = [(m, i, a(audio.load(f), SAY[c][i], False, layers(f))) for m in CAND if not m.startswith(SKIP) for i in range(3) if (f := file(m, c, i)).exists()]
    for ease in (0, 10, 20, 30):
        coach.EASE = ease; Q = [coach.issues(r, c) for _, _, r in R]; n = [sum(any(q["level"] <= k for q in z) for z in Q) for k in range(4)]
        print(c, f"поблажка {ease}: задето верных фраз из {len(R)}:", "; ".join(f"{t} {100 * x / len(R):.0f}%" for t, x in zip(coach.PICKS, n)), "|", collections.Counter(q["word"].lower() + f" {q['want']}→{q['heard']}" for z in Q for q in z if q["level"] <= 1).most_common(8))
