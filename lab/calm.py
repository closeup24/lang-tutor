"""Не придирается ли к живой речи: фразы, которые бегло и с чувством читают голоса разных фирм (lab/alive.py). Ошибок в них нет. Записи делает lab/alive.py; живых людей меряет lab/natives.py.   python lab/calm.py ru cs"""
import sys
sys.path.insert(0, "lab")
from alive import CAND, SAY, file
import exam
from exam import layers
from tutor import assess, audio, coach
SKIP = ("x-ai/", "bytedance", "speechify", "assemblyai", "qwen/")      # эти говорят с заметным акцентом сами
if __name__ == "__main__":
    for c in sys.argv[1:] or ["ru", "cs"]:
        a = assess.Assessor(c); R = [(m, i, a(audio.load(f), SAY[c][i], False, layers(f))) for m in CAND if not m.startswith(SKIP) for i in range(3) if (f := file(m, c, i)).exists()]
        E = exam.run(c, a); worst = lambda r, w=None: max([q["bad"] for q in coach.issues(r, c) if w in (None, q["word"])] or [0]); share = lambda z, t: round(100 * sum(x >= t for x in z) / max(1, len(z)))
        for ease in (0, 20):
            coach.EASE = ease; live = [worst(r) for _, _, r in R]; slow = [worst(g) for _, _, g, _ in E]; hit = [worst(b, s[3]) for s, _, _, b in E]
            print(c, f"поблажка {ease}. С какой серьёзности поправлять: замечено нарочных ошибок из {len(hit)} / задето верных фраз — спокойных из {len(slow)}, живых из {len(live)}"); print("   ", "; ".join(f"{t}: {share(hit, t)}/{share(slow, t)}/{share(live, t)}%" for t in range(35, 95, 5)))
