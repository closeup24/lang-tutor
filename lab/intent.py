"""Догадка «что ученик имел в виду»: сколько искажённых слов возвращает и не портит ли верные фразы.   python lab/intent.py ru [модель …]"""
import asyncio, json, os, re, statistics as st, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "lab")
import httpx
import numpy as np
from cases import VOICES, cases, path
from feats import fleurs
from report import model, save
from tutor import OUT, api, lexicon, models
# верные, но необычные фразы: их трогать нельзя
ODD = {"ru": ["Лис очень хитрый зверь.", "Мишка сидит в берлоге.", "Я варю суп.", "Дай мне лук и рыбу.", "Он бил по мячу.", "Мне надо брать зонт?", "Стул стоит у окна.", "Лука — мой друг.", "Это кора дерева.", "Моя мама любит мат в шахматах."],
       "cs": ["Máma koupila byt.", "Chce tu být sám.", "Lev je král zvířat.", "Pes má rád kost.", "Byl jsem u kosa v zahradě.", "To je pěkný pás.", "Dej mi ten hrach.", "Piva už nechci.", "Vada je v motoru.", "Žil tam starý král."]}
THINK = {"enabled": False} if "--plain" in sys.argv else {"effort": "low"}; empty = [0]; c = sys.argv[1]; M = [x for x in sys.argv[2:] if x[0] != "-"]; lexicon.LIMIT = int(os.environ.get("LIMIT", lexicon.LIMIT)); F = OUT / f"stt_{c}.json"
if not F.exists():
    J = [(s, v, k) for v in VOICES[c] for s in cases(c, v) for k in (1, 2) if len(s) < 7 and s[4] != "*"]
    with ThreadPoolExecutor(16) as ex: T = list(ex.map(lambda j: api.transcribe(path(*j[1], j[0][j[2]]).read_bytes(), c)["text"], J))
    json.dump([(s, k, t) for (s, v, k), t in zip(J, T)], open(F, "w", encoding="utf8"), ensure_ascii=False)
D = json.load(open(F, encoding="utf8")); norm = lambda t: lexicon.plain(re.sub(r"[^\w ]", "", t)).strip()
bad = sorted({(s[1], t) for s, k, t in D if k == 2 and norm(t) != norm(s[1])}); clean = sorted({t for s, k, t in D if k == 1 and norm(t) == norm(s[1])}) + [t for _, t, *_ in fleurs(c, "dev", hi=9)][:40] + ODD[c]
def ask(m, t):
    t0 = time.time()
    try: d = api.chat(m, [{"role": "user", "content": lexicon.ASK.format(t=t, s=lexicon.SAMPLES[c])}], max_tokens=lexicon.LIMIT, reasoning=THINK)
    except Exception: return t, 9
    empty[0] += not d["choices"][0]["message"].get("content")
    return lexicon.accept(t, (d["choices"][0]["message"].get("content") or "").strip(" «»\"\n"), c), time.time() - t0
async def live(T):
    """Как в разговоре: с ограничением по времени."""
    gate = asyncio.Semaphore(6)
    async with httpx.AsyncClient(timeout=60) as h:
        async def one(t):
            async with gate: t0 = time.time(); return await lexicon.restore(h, t, c), time.time() - t0
        return await asyncio.gather(*map(one, T))
if (OUT / "dialogs/after.json").exists() and "--live" in sys.argv: clean += [t["raw"] for d in json.load(open(OUT / "dialogs/after.json", encoding="utf8")) if d["lang"] == c for t in d["turns"]][::3]
for m in M or ["как в разговоре"]:
    T = [t for _, t in bad] + clean; c0 = api.spent["usd"]; empty[0] = 0
    if M:
        with ThreadPoolExecutor(12) as ex: Z = list(ex.map(lambda t: ask(m, t), T))
    else: Z = asyncio.run(live(T))
    B, G = Z[:len(bad)], Z[len(bad):]; usd = 1000 * (api.spent["usd"] - c0) / len(T)
    ok = [norm(r[0]) == norm(x[0]) for x, r in zip(bad, B)]; soon = np.mean([o and r[1] <= lexicon.WAIT for o, r in zip(ok, B)]); ch = [(t, r[0]) for t, r in zip(clean, G) if norm(t) != norm(r[0])]; lat = sorted(r[1] for r in Z)
    print(f"{c} {m}: вернула {np.mean(ok):.0%} из {len(ok)} (вовремя {soon:.0%}), испортила {len(ch)} из {len(clean)}, {st.median(lat):.1f} с, 90% ≤ {lat[int(len(lat) * .9)]:.1f}, ${usd:.2f} за 1000, пустых {empty[0]}", ch[:4])
    print("   не вернула:", [(x[1], r[0]) for x, r, o in zip(bad, B, ok) if not o][:14])
    if m in models.GUESS and "--plain" not in sys.argv: model("guess", m, **{c: round(100 * float(np.mean(ok)))}, sec=round(st.median(lat), 1), usd1000=round(usd, 3), **{"spoiled_" + c: len(ch)})
    if not M: save(c, "intent", dict(back=round(100 * float(np.mean(ok))), n=len(ok), spoiled=len(ch), clean=len(clean), sec=round(st.median(lat), 1), usd1000=round(usd, 2)))
