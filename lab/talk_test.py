"""Разговор целиком через работающий сервер: реплики вслух → ответы, просьбы, задержки, цена.   python lab/talk_test.py ru [режим]"""
import asyncio, json, sys, time
import httpx
sys.path.insert(0, "lab")
from cases import E, get
code, mode = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "fix"
SAY = {"ru": ["Привет! Он звони́т мне каждый день.", "Говори помедленнее, пожалуйста.", "Вчера я весь день чинил старый велосипед.", "Давай сыграем сценку в кафе.", "Здравствуйте, мне борщ и чай.", "Давай по-чешски."],
       "cs": ["Dobrý den, mám rád černou kávu.", "Mluv prosím pomaleji.", "Včera jsem byl na hřišti s dětmi.", "Neopravuj mě, prosím.", "Mám malého psa a dva kocoury.", "Pro dnešek stačí."]}[code]


async def main():
    now = dict(lang=code, mode=mode, pick=1, rate=0, sid="test%d" % time.time()); usd = 0
    async with httpx.AsyncClient(timeout=120) as h:
        for t in [None, *SAY]:
            q = {k: str(v) for k, v in now.items()} | ({} if t else {"hello": "1"}); t0 = time.time(); first = None
            async with h.stream("POST", "http://127.0.0.1:8791/api/turn", params=q, content=open(get((E, "george", t)), "rb").read() if t else b"") as r:
                async for l in r.aiter_lines():
                    e = json.loads(l)
                    if e["t"] == "audio": first = first or time.time() - t0
                    if e["t"] == "heard": print("\nУЧЕНИК:", e["text"], f"(дословно: {e['raw']})" if e.get("raw") else "")
                    if e["t"] == "set": print("   изменилось:", e["set"]); now |= {k: v for k, v in e["set"].items() if k in now}; now |= {"voice." + now["lang"]: e["set"]["voice"]} if "voice" in e["set"] else {}
                    if e["t"] == "assess": print("   пометки:", "; ".join(f"[{i['level']}] {i['word']}: {i['text']}" for i in e["data"]["issues"]) or "нет")
                    if e["t"] == "say": print("РЕПЕТИТОР:", e["text"][:e["fix"]].upper() + e["text"][e["fix"]:])
                    if e["t"] == "notes" and e["text"]: print("   (", e["text"], ")")
                    if e["t"] == "error": print("СБОЙ", e["text"])
                    if e["t"] == "done" and e.get("ms"): usd += e.get("usd", 0); print("   ", {k: round(v / 1000, 1) for k, v in e["ms"].items()}, f"первый звук {first or 0:.1f} с, ${e.get('usd', 0):.4f}")
    print(f"\nвсего ${usd:.4f} за {len(SAY) + 1} ответов")
asyncio.run(main())
