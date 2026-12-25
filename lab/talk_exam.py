"""Экзамен всего пути, как в разговоре: ожидаемый текст неизвестен — его дают распознавание и догадка по словарю.   python lab/talk_exam.py ru"""
import asyncio, collections, sys
import httpx
sys.path.insert(0, "lab")
from cases import VOICES, cases, path
from exam import blind, layers
from report import save
from tutor import assess, audio, coach, lexicon, speech
c = sys.argv[1]
async def main():
    J = [(s, v, k) for v in VOICES[c] for s in cases(c, v) for k in (1, 2) if len(s) < 7]; gate = asyncio.Semaphore(8)
    async with httpx.AsyncClient(timeout=60) as h:
        async def one(j):
            async with gate: p = path(*j[1], j[0][j[2]]); t = await speech.transcribe(h, audio.load(p), c); return j, p, t, await lexicon.restore(h, t, c)
        return await asyncio.gather(*map(one, J))
R = asyncio.run(main()); a = assess.Assessor(c); K = collections.defaultdict(list); G = []; miss = []; same = {}
for (s, v, k), x, t, w in R: same[(s[1], v, k)] = " ".join(blind(layers(x)))
for (s, v, k), x, t, w in R:
    r = a(audio.load(x), w, False, layers(x)); q = coach.issues(r, c)
    if k == 1: G.append((any(i["red"] for i in q), t != w)); continue
    if c == "ru" and same[(s[1], v, 1)] == same[(s[1], v, 2)]: continue            # голос сам исправил ошибку
    hit = any(i["word"].lower() == s[3].lower() for i in q); K[s[0]].append(hit)
    if not hit: miss.append(f"{s[2]} → «{t}»" + (f" → «{w}»" if w != t else ""))
n = sum(map(len, K.values())); ok = sum(map(sum, K.values())); red = sum(g for g, _ in G)
print(f"{c}, весь путь: нужное слово помечено {ok/n:.0%} из {n}; на верных фразах красная пометка {red/len(G):.0%} из {len(G)}, догадка зря меняла текст {sum(z for _, z in G)}")
for k, z in K.items(): print(f"   {k:24} {sum(z)/len(z):4.0%} ({len(z)})")
print("   пропущено:", *collections.Counter(miss).most_common(30), sep="\n      ")
save(c, "talk", dict(caught=round(100 * ok / n), n=n, falsered=round(100 * red / len(G)), kinds={k: round(100 * sum(z) / len(z)) for k, z in K.items()}))
