"""Кто из поставщиков модели лучше для нас: одинаковые настоящие запросы каждому.   python lab/providers.py guess|talk [поставщик …]

Прайс обманчив: у одного дешевле вход, у другого кэш, третий дольше «думает». Поэтому смотрим, сколько списано, как быстро и верно ли.
"""
import asyncio, collections, json, random, re, statistics as st, sys, time
sys.path.insert(0, "lab")
import httpx
from tutor import OUT, api, coach, lexicon, models
what, only = sys.argv[1], sys.argv[2:]; M = models.EAR["guess"]; cap = api.terms(M)["provider"]["max_price"]; norm = lambda t: re.sub(r"[\W_]+", " ", t.lower()).strip(); random.seed(3)
P = {e["tag"]: e["pricing"] for e in api.get(f"/models/{M}/endpoints")["data"]["endpoints"] if (e["tag"] in only if only else e.get("service_tier") in (None, "", "default") and all(float(e["pricing"][k]) * 1e6 <= cap[k] for k in cap))}
AUTO = "как в программе"; P[AUTO] = {}                 # поставщика выбирает OpenRouter по нашим условиям: с этим и сравниваем
LIMIT = lexicon.WAIT if what == "guess" else 4         # дольше разговор не ждёт
J = []                                                 # беседа: указания с прошлыми репликами, по порядку; догадка: (язык, фраза, что должно выйти)
if what == "guess":
    for c in ("ru", "cs"):
        D = json.load(open(OUT / f"stt_{c}.json", encoding="utf8")); n = 3 if only else 1
        J += [[x] for x in random.sample(sorted({(c, t, s[1]) for s, k, t in D if k == 2 and norm(t) != norm(s[1])}), 7 * n) + random.sample(sorted({(c, t, s[1]) for s, k, t in D if k == 1 and norm(t) == norm(s[1])}), 3 * n)]
else:
    for d in json.load(open(OUT / "dialogs/after.json", encoding="utf8"))[::2 if only else 8]:
        les = coach.Lesson(d["lang"]); J.append([])
        for t in d["turns"][:8]: J[-1].append(les.messages(t["text"])); les.remember(t["text"], t["answer"])


async def ask(h, tag, x):
    """→ (верно, испортил верное, секунд, списано, токенов на входе, из них из кэша)"""
    msgs = [{"role": "user", "content": lexicon.ASK.format(t=x[1], s=lexicon.SAMPLES[x[0]])}] if what == "guess" else x
    q = {"model": M, "messages": msgs, "stream": True, "max_tokens": 500 if what == "guess" else 700, "reasoning": {"effort": "low"}, "usage": {"include": True}, **api.terms(M)}
    if tag != AUTO: q["provider"] = {"only": [tag], "allow_fallbacks": False}
    t0, first, full, u = time.time(), None, "", {}
    async with h.stream("POST", api.URL + "/chat/completions", headers=api.headers(), json=q) as r:
        async for l in r.aiter_lines():
            if l.startswith("data: {"):
                d = json.loads(l[6:]); u = d.get("usage") or u; full += (d["choices"][0]["delta"].get("content") or "") if d.get("choices") else ""
                first = first or (time.time() - t0 if re.search(r"[.!?…]\s|#", full) else None)
    api.count(u, tag); sec = time.time() - t0; sec = sec if what == "guess" else first or sec; full = full.strip(" «»\"\n")
    if what == "guess":
        out = norm(lexicon.accept(x[1], full, x[0])); clean = norm(x[1]) == norm(x[2]); good, spoiled = None if clean else out == norm(x[2]), clean and out != norm(x[2])
    else:
        good, spoiled = "###" in full if "по-чешски" in str(msgs[0]) else None, False      # по-чешски после ответа нужен перевод
    return good, spoiled, sec if full else 99, u.get("cost") or 0, u.get("prompt_tokens") or 0, (u.get("prompt_tokens_details") or {}).get("cached_tokens") or 0


async def main():
    R = collections.defaultdict(list); gate = asyncio.Semaphore(12); jobs = [(t, j) for t in P for j in J]; random.shuffle(jobs)      # вперемешку: минута затишья или спешки достанется всем
    async with httpx.AsyncClient(timeout=15) as h:
        async def run(tag, j):
            async with gate:
                for x in j:
                    try: R[tag].append(await ask(h, tag, x))
                    except httpx.HTTPError: R[tag].append((False, False, 99, 0, 0, 0))
        await asyncio.gather(*(run(*x) for x in jobs))
    print(f"{'поставщик':24} {'списано за 1000':>15} {'середина':>9} {'у 10% дольше':>13} {'не успел':>9} {'сбоев':>6} {'верно':>6} {'портит':>7} {'из кэша':>8}   прайс: вход / выход / кэш за млн")
    for t, r in sorted(R.items(), key=lambda x: (sum(y[2] > LIMIT for y in x[1]) / len(x[1]) > .05, st.mean(y[3] for y in x[1]))):
        g, sp, sec, usd, inp, hit = zip(*r); sec = sorted(sec); good = [x for x in g if x is not None]
        print(f"{t:24} {'$' + format(1000 * st.mean(usd), '.3f'):>15} {st.median(sec):>7.2f} с {min(sec[int(len(sec) * .9)], 99):>11.2f} с {f'{sum(s > LIMIT for s in sec)} из {len(sec)}':>9} {sec.count(99):>6} {100 * st.mean(good or [0]):>5.0f}% {sum(sp):>7} {100 * sum(hit) / max(1, sum(inp)):>7.0f}%   " + " / ".join(f"{1e6 * float(P[t].get(k) or 0):.3g}" for k in ("prompt", "completion", "input_cache_read")))
    print(f"запросов {sum(map(len, R.values()))}, потрачено ${api.spent['usd']:.3f}")


asyncio.run(main())
