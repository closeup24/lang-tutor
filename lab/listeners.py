"""Заменит ли наш слух большая модель, которая слушает звук: те же записи экзамена, вопрос «что произнесено не так».   python lab/listeners.py ru [модель …]"""
import random, re, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "lab")
from cases import VOICES, cases, path
from report import model
from tutor import api, speech
def listen(m, c, text, f) -> dict:
    """Ответ модели на одну запись: слово с ошибкой (или пусто) и как прозвучало."""
    q = speech.judge(f.read_bytes(), text, c, m)
    try: return speech.verdict(api.chat(m, q["messages"], max_tokens=q["max_tokens"], reasoning=q["reasoning"]))
    except Exception as e: return dict(word="", error=str(e)[:160])
if __name__ == "__main__":
    c = sys.argv[1]; M = sys.argv[2:] or ["google/gemini-3.8-flash", "google/gemini-4-hydrogen", "qwen/qwen3.8-omni-flash", "xiaomi/mimo-v2.6-flash"]; n = lambda x: re.sub(r"[^\w]", "", x.replace("\u0301", "").lower())
    J = [(s, k, path(*v, s[k])) for v in VOICES[c][:2] for s in cases(c, v) if len(s) < 7 for k in (1, 2)]; random.Random(1).shuffle(J); J = J[:80]
    for m in M:
        c0 = api.spent["usd"]
        with ThreadPoolExecutor(12) as ex: R = list(zip(J, ex.map(lambda j: listen(m, c, j[0][1], j[2]), J)))
        ok = [(j, r) for j, r in R if "error" not in r]; bad = [n(r["word"]) == n(j[0][3]) for j, r in ok if j[1] == 2]; good = [bool(r["word"]) for j, r in ok if j[1] == 1]
        if not ok: print(m, "не отвечает:", R[0][1]["error"]); continue
        pc = lambda z: round(100 * sum(z) / len(z)); print(f"{c} {m}: нужное слово замечено {pc(bad)}% из {len(bad)}, верных фраз задето зря {pc(good)}% из {len(good)}, без ответа {len(R) - len(ok)}, ${api.spent['usd'] - c0:.3f}"); model("listen", m, **{c: [pc(bad), pc(good)]})
