"""Пример для схемы «Как работает»: одна фраза с ошибкой проходит настоящий путь через работающий сервер.   python lab/example.py [языки]"""
import asyncio, json, sys, time
import httpx
sys.path.insert(0, "lab")
from cases import E, get
from report import save
from tutor import audio, lang, lexicon, ready
WHAT = {"ru": ("Собака громко лает.", "Сопака громко лает."), "cs": ("Praha je krásná.", "Praga je krásná."), "uk": ("Відчини, будь ласка, двері.", "Відчини, будь ласка, твері."), "en": ("I think it's cold.", "I sink it's cold."), "es": ("Tengo un perro negro.", "Tengo un pero negro.")}


async def main():
    async with httpx.AsyncClient(timeout=120) as h:
        for c, (right, wrong) in WHAT.items():
            if c not in (sys.argv[1:] or ready()): continue
            f = get((E, "george", wrong)); d = dict(text=right, say=wrong, sec=round(len(audio.load(f)) / 16000, 1)); t0 = time.time()
            async with h.stream("POST", "http://127.0.0.1:8791/api/turn", params=dict(pair=f"ru-{c}", sid=f"example{t0}", mode="fix", pick="2", log="0"), content=f.read_bytes()) as r:
                async for l in r.aiter_lines():
                    e = json.loads(l)
                    if e["t"] == "heard": d |= dict(heard=e.get("raw") or e["text"], text=e["text"])
                    if e["t"] == "audio": d.setdefault("first", round(time.time() - t0, 1))
                    if e["t"] == "assess": d |= dict(sounds=" ".join(lang(c).LETTER.get(p["heard"], p["heard"]) for w in e["data"]["words"] for p in w["phones"]), issue={k: e["data"]["issues"][0][k] for k in ("word", "text")} if e["data"]["issues"] else None)
                    if e["t"] == "say": d |= dict(fix=e["text"][:e["fix"]].strip(), answer=e["text"][e["fix"]:].strip())
                    if e["t"] == "notes": d["notes"] = e["text"]
                    if e["t"] == "done": d["ms"] = e["ms"]
                    if e["t"] == "error": print("СБОЙ", e["text"])
            why = lexicon.explain(d["heard"], d["text"], c)[1]; d["why"] = f"«{why[0][0]}» → «{why[0][1]}»: {why[0][3]}" if why else "менять нечего"
            print(json.dumps(d, ensure_ascii=False, indent=1)); save(c, "example", d)
asyncio.run(main())
