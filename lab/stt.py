"""Распознавание: кто точнее, быстрее и дешевле. Речь носителей FLEURS и фразы с нарочной ошибкой.   python lab/stt.py [модель …]

В фразе с ошибкой верны оба ответа: и то, что прозвучало, и то, что человек хотел сказать. Третье слово — промах."""
import asyncio, json, re, statistics as st, sys, time
sys.path.insert(0, "lab")
import httpx
import numpy as np
from cases import VOICES, cases, path
from feats import fleurs
from report import model
from tutor import OUT, api, audio, lang, lexicon, models, speech
N = 20
def right(want, got):
    """Сколько слов из want нашлось в got по порядку (наибольшая общая часть)."""
    d = [[0] * (len(got) + 1) for _ in range(len(want) + 1)]
    for i, a in enumerate(want, 1):
        for j, b in enumerate(got, 1): d[i][j] = max(d[i - 1][j], d[i][j - 1], d[i - 1][j - 1] + (a == b))
    return d[-1][-1]
norm = lambda t: re.sub(r"[^\w ]", " ", lexicon.plain(t.replace("\u0301", "")).replace("-", " ")).split()
async def main():
    J = {}
    for c in ("ru", "cs"):
        seen = set(); native = [(f, [t]) for f, t, _, n in fleurs(c, "dev", 4, 11) if not (n in seen or seen.add(n))][:N]
        J[c] = native + [(path(*v, s[2]), [s[1], s[2]]) for v in VOICES[c][:2] for s in cases(c, v) if s[4] != "*" and len(s) < 7][::3][:N]
    async with httpx.AsyncClient(timeout=60) as h:
        async def run(m):
            api.meter.set(cost := dict(usd=0.0)); gate = asyncio.Semaphore(5); S = []; W = {}; sec = 0
            for c, z in J.items():
                async def one(f, T):
                    nonlocal sec
                    async with gate:
                        w = audio.load(f); sec += len(w) / 16000; t0 = time.time(); t = await speech.transcribe(h, w, c, m); S.append(time.time() - t0); return max((right(norm(x), norm(t)), -len(norm(x))) for x in T), t, T
                r = await asyncio.gather(*(one(f, T) for f, T in z), return_exceptions=True); bad = [x for x in r if isinstance(x, BaseException)]; r = [x for x in r if not isinstance(x, BaseException)]
                if len(bad) > 3: print(m, c, "СБОЙ", len(bad), repr(bad[0])[:200], flush=True); return
                W[c] = round(100 * sum(x[0][0] for x in r) / sum(-x[0][1] for x in r), 1); json.dump([(x[1], x[2]) for x in r], open(OUT / f"stt_{m.split('/')[1]}_{c}.json", "w", encoding="utf8"), ensure_ascii=False)
            d = dict(W, sec=round(st.median(S), 1), usdhour=round(3600 * cost["usd"] / sec, 3)); print(m, d, "| у 10% дольше", round(sorted(S)[int(len(S) * .9)], 1), flush=True); model("stt", m, **d)
        for m in sys.argv[1:] or models.STT: await run(m)                    # по одной: иначе скорость мерила бы очередь
if __name__ == "__main__": asyncio.run(main()); print("потрачено $", round(api.spent["usd"], 3))
