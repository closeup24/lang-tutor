"""Как часто поправка достаётся носителю: длинные фразы FLEURS, которых слух не видел. Одна ступень придирчивости должна значить одно и то же в каждом языке, отсюда coach.EXTRA.   python lab/natives.py uk [сколько фраз]"""
import random, sys
sys.path.insert(0, "lab")
import torch
from feats import rows
from tutor import OUT, assess, audio, coach, recognizers
c, n = sys.argv[1], int((sys.argv + [70])[2]); f = OUT / f"feats_{c}_dev.pt"; R = rows(c, "dev"); H = [h for _, h, _ in torch.load(f)] if f.exists() else [None] * len(R)
Z = [(p, t, h) for (k, p, t), h in zip(R, H) if k == "носители"]; random.Random(1).shuffle(Z); a, B, W = assess.Assessor(c), [], 0
for p, t, h in Z[:n]:
    r = a(audio.load(p), t, False, None if h is None else h.float().to(recognizers.pxeus().dev)); W += len(r["words"]); B.append([q["bad"] for q in coach.issues(r, c)])
print(f"{c}: {len(B)} фраз, {W} слов.", "; ".join(f"{name} — {100 * sum(b >= t for x in B for b in x) / W:.1f}% слов" for name, t in zip(coach.PICKS, coach.PICK)))
