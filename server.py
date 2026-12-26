"""Локальный сервер репетитора: http://127.0.0.1:8791. Слух и правила — на этом ПК; распознавание, собеседник и голос — в облаке."""
import asyncio
import base64
import json
import os
import re
import subprocess
import sys
import time
import uuid
from pathlib import Path

import httpx
import numpy as np
from aiohttp import web

from tutor import DATA, LANGS, ROOT, api, assess, audio, coach, commands, journal, lang, lexicon, models, recognizers, speech

PORT = int(os.environ.get("LT_PORT", 8791))
PHRASES = {"ru": ["Он звонит мне каждый день.", "Мышка бежит домой, а кошка спит.", "Жук сидит на большом жёлтом листе.", "Цапля стоит в холодной воде.", "Моя мать купила новую щётку.", "Город большой, но красивый.", "Включи, пожалуйста, свет в коридоре.",
                  "Мы забыли договор дома на столе.", "Хлеб и молоко лежат в холодильнике.", "Рыба сегодня очень свежая."],
           "cs": ["Dobrý den, jak se máte?", "Mám rád černou kávu.", "Bydlím v Praze už dva roky.", "Chtěl bych si koupit jízdenku do Brna.", "Řeka je hluboká a studená.", "Tři sta třicet tři stříbrných stříkaček.",
                  "Děti jsou venku na hřišti.", "Můj byt je malý, ale chci být doma.", "Prosím vás, kde je nejbližší nádraží?", "Včera jsme byli na dlouhé procházce."]}

A: dict[str, assess.Assessor] = {}
GPU = asyncio.Lock()
LAST: dict[str, dict] = {}
TALK: dict[str, coach.Lesson] = {}
HTTP: httpx.AsyncClient


async def run(f, *a):
    return await asyncio.get_running_loop().run_in_executor(None, f, *a)


def code_of(req) -> str:
    c = req.query.get("lang", LANGS[0])
    if c not in LANGS:
        raise web.HTTPBadRequest(text="Нет такого языка")
    return c


async def layers(wav):
    async with GPU:
        return await run(recognizers.pxeus().layers, wav)


async def analyse(wav, text, code, f=None):
    if f is None:
        f = await layers(wav)
    async with GPU:
        r = await run(lambda: A[code](wav, text, layers=f))
    r |= dict(id=uuid.uuid4().hex[:10], text=text, lang=code, issues=coach.issues(r, code))
    LAST[r["id"]] = dict(wav=wav, r=r)
    for k in list(LAST)[:-40]:
        del LAST[k]
    return r


async def body_wav(req) -> np.ndarray:
    b = await req.read()
    if b[:4] == b"RIFF":
        return audio.load(b)
    p = await asyncio.create_subprocess_exec("ffmpeg", "-loglevel", "error", "-i", "pipe:0", "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1", stdin=-1, stdout=-1, stderr=-1)
    o, e = await p.communicate(b)
    if not o:
        raise web.HTTPBadRequest(text="Не удалось прочитать звук: " + e.decode(errors="replace")[:200])
    return np.frombuffer(o, np.int16).astype(np.float32) / 32768


async def h_assess(req):
    code = code_of(req); wav = await body_wav(req); t = time.time(); text = req.query.get("text", "").strip()
    f, got = await asyncio.gather(layers(wav), speech.transcribe(HTTP, wav, code))
    r = await analyse(wav, text or await lexicon.restore(HTTP, got, code), code, f)
    return web.json_response(dict(r, transcript=got, ms=round((time.time() - t) * 1000)))


async def h_azure(req):
    """Та же запись глазами Azure — для сравнения с нашим разбором."""
    x = LAST.get(req.match_info["id"])
    if not x:
        raise web.HTTPNotFound(text="Запись уже забыта — запиши снова")
    d = (await speech.azure_score(HTTP, x["wav"], x["r"]["text"], x["r"]["lang"])).get("NBest", [{}])[0]
    return web.json_response(dict(score=d.get("PronScore", d.get("PronunciationAssessment", {}).get("PronScore")), words=[dict(text=w["Word"], score=w.get("AccuracyScore", w.get("PronunciationAssessment", {}).get("AccuracyScore"))) for w in d.get("Words", [])]))


SAY: dict[tuple, bytes] = {}


async def h_say(req):
    k = (req.query["text"][:400], *models.voice(code_of(req), req.query.get("voice"))[:2])
    if k not in SAY:
        SAY[k] = await sample(*k, code_of(req))
    return web.Response(body=SAY[k], content_type="audio/wav")


async def sample(text, model, voice, code):
    """Образец обязан быть верным: голос Microsoft иногда ошибается в ударении («свежа́я»). Наш разбор это слышит — тогда читает другой голос."""
    first = None
    for m, v in dict.fromkeys([(model, voice), (models.E4, "sarah")]):
        p = [(sr, c) async for sr, c in speech.speak(HTTP, text, m, v)]
        b = audio.wav_bytes(np.frombuffer(b"".join(c for _, c in p), np.int16).astype(np.float32) / 32768, p[0][0]); first = first or b
        f = await layers(w := audio.load(b))
        async with GPU:
            r = await run(lambda: A[code](w, text, False, f))
        if not any(q["red"] and q["kind"] in ("stress", "length") for q in coach.issues(r, code)):
            return b
    return first


def _resynth(x):
    from tutor import synth
    subprocess.run(["docker", "start", "lt-mbrola"], capture_output=True, timeout=30)
    out, last = [], None
    for w in x["r"]["words"]:
        for p in w["phones"]:
            if last is not None and p["start"] - last > .06:
                out.append(("_", (p["start"] - last) * 1000))
            if p["heard"] != "∅":
                out.append((p["heard"] if p["heard"] in synth.SAMPA or len(p["heard"]) == 1 else p["want"], max(35, (p["end"] - p["start"]) * 1000)))
            last = p["end"]
    return audio.wav_bytes(synth.mbrola(out, f0=125, f1=90))


async def h_resynth(req):
    x = LAST.get(req.match_info["id"])
    if not x or x["r"]["lang"] != "cs":            # русского голоса у MBROLA нет
        raise web.HTTPNotFound(text="Запись уже забыта — запиши снова")
    return web.Response(body=await run(_resynth, x), content_type="audio/wav")


async def h_wav(req):
    x = LAST.get(req.match_info["id"])
    if not x:
        raise web.HTTPNotFound()
    return web.Response(body=audio.wav_bytes(x["wav"]), content_type="audio/wav")


CUT, RUS = re.compile(r"(?<=[.!?…])\s+"), re.compile("[а-яё]", re.I)


async def h_turn(req):
    """Одна реплика разговора. Отвечает потоком строк JSON: услышанное → разбор → исправление и ответ со звуком → подсказки. С hello репетитор начинает сам."""
    q = req.query; code = code_of(req); hello = "hello" in q; wav = None if hello else await body_wav(req)
    now = dict(mode=q.get("mode", "fix"), pick=int(q.get("pick", 1)), rate=int(q.get("rate", 0)), lang=code, scene=q.get("scene") or "cafe"); me = models.voice(code, q.get("voice." + code)); model = models.pick("talk", q.get("talk")); lv = q.get("level", "A2")
    les = TALK.setdefault(q.get("sid", "x"), coach.Lesson(code)); les.code = code; les.turn = turn = les.turn + 1; t0 = time.time(); tm = {}; api.meter.set(cost := dict(usd=0.0))
    if q.get("cut") and les.hist and les.hist[-1]["role"] == "assistant":      # репетитора перебили: в память — только сказанное вслух
        s = CUT.split(les.hist[-1]["content"])[:int(q["cut"])]
        les.hist[-1]["content"] = (" ".join(s) + " …(перебит)") if s else "…(перебит)"
    res = web.StreamResponse(headers={"Content-Type": "application/x-ndjson", "Cache-Control": "no-store"}); await res.prepare(req)
    lock = asyncio.Lock(); jobs = []; lines = []; finished = asyncio.Event()

    async def send(**k):
        async with lock:
            await res.write((json.dumps(k, ensure_ascii=False) + "\n").encode())

    def mark(k, since=0.0):
        tm.setdefault(k, round((time.time() - t0 - since) * 1000))

    def job(c):
        jobs.append(asyncio.create_task(c)); return jobs[-1]

    async def voicer(s, out):
        try:
            async for x in speech.speak(HTTP, s, *me[:2], now["rate"]):
                await out.put(x)
        except Exception as e:
            await out.put(e)
        await out.put(None)

    def say(s):
        if s := s.strip():
            o = asyncio.Queue(); lines.append((s, o)); job(voicer(s, o))

    async def player():                                                # звук предложений — строго по порядку
        i = 0
        while True:
            while i >= len(lines):
                if finished.is_set():
                    return
                await asyncio.sleep(.01)
            s, o = lines[i]; first = True
            while (x := await o.get()) is not None:
                if isinstance(x, Exception):
                    await send(t="error", text=str(x)); continue
                mark("первый звук"); await send(t="audio", i=i, sr=x[0], text=s if first else None, pcm=base64.b64encode(x[1]).decode()); first = False
            i += 1

    async def think(msgs, out):
        """Ответ модели по предложениям в очередь; в конце — (перевод, None)."""
        full = ""; spoken = 0
        try:
            async for x in api.reply(HTTP, [model, models.SPARE], msgs, dear=lambda e: job(send(t="error", text=str(e)))):
                mark("собеседник"); full += x; talk = full.split("#")[0].replace(coach.EXIT, "")
                while m := CUT.search(talk, spoken):
                    await out.put(talk[spoken:m.start()]); spoken = m.end()
            talk, _, tail = full.partition("###")
            await out.put(talk.replace(coach.EXIT, "")[spoken:].replace("#", ""))
            if coach.EXIT in full:                     # сценка сыграна — дальше просто беседа
                await send(t="set", set=dict(mode="chat"))
            await out.put((tail.strip(), None))
        except Exception as e:
            await out.put(e)

    def ask(text, note=None):
        """Спросить собеседника; прежний, уже ненужный вопрос отменяем."""
        nonlocal mind, mj
        if mj:
            mj.cancel()
        mind = asyncio.Queue(); mj = job(think(les.messages(text, lv, me[2:], now["scene"] if now["mode"] == "scene" else None, note), mind))
    mind = mj = slot = None; new = {}; seen = {}; heard = text = fix = tail = ""; said = []

    def aloud():
        return " ".join(s.strip() for s in said if s.strip())

    async def record():
        """Журнал: всё об этой реплике, только на этом компьютере."""
        if q.get("log", "1") != "1":
            return {}
        les.talk, n = await run(journal.add, les.talk, q.get("sid", "x"), dict(lang=code, mode=now["mode"], pick=now["pick"], rate=now["rate"], level=lv, heard=heard, text=text, issues=seen.get("issues", []), result=seen, set=new, said=aloud(), fix=len(fix), notes=tail,
                                models=dict(stt=models.pick("stt", q.get("stt")), guess=models.pick("guess", q.get("guess")), talk=model, voice=me[0]), ms=tm, usd=round(cost["usd"], 6)), wav)
        return dict(talk=les.talk, n=n)
    try:
        pl = job(player()); stop = False; late = None
        if hello:
            ask("", coach.ENTER if now["mode"] == "scene" else coach.HELLO if not les.hist else coach.AFTER)
        else:
            f = job(layers(wav))                                       # слух не ждёт распознавания
            text = await speech.transcribe(HTTP, wav, code, q.get("stt")); mark("распознавание")
            if not text:
                await send(t="done", empty=True); return res
            await send(t="heard", text=text); heard = text; known = les.again(text); text = known or text; foreign = code == "cs" and bool(RUS.search(text))
            wish = job(commands.recognise(HTTP, heard)); asks = commands.NET.search(heard) or commands.find(heard)[0]
            if not asks:                                               # собеседнику разбор не нужен — думает сразу
                ask(text)
            if not known and not foreign and (text := await lexicon.restore(HTTP, text, code, lexicon.WAIT if now["mode"] in ("fix", "drill") else 1.5, q.get("guess"))) != heard and not asks:         # имел в виду другое слово — собеседник начинает заново
                ask(text)
            if text != heard:
                await send(t="heard", text=text, raw=heard)
            mark("догадка")
            if d := await wish:                                        # просьба: выполняем, подтверждаем и продолжаем
                new = commands.apply(d, now); old = dict(now); now |= {k: v for k, v in new.items() if k in now}
                if "lang" in new:
                    code = les.code = new["lang"]
                if "voice" in new:
                    names = list(models.VOICES[code]); k = q.get("voice." + code); new["voice"] = names[(names.index(k) if k in names else 0) + 1 - len(names)]
                me = models.voice(code, new.get("voice") or q.get("voice." + code))
                fix = "" if "end" in new else coach.done(code, new, old, me[3] == "ж")
                await send(t="set", set=new); ask(text, coach.BYE if "end" in new else coach.ENTER if new.get("mode") == "scene" or "scene" in new else coach.AFTER)
            elif asks:
                ask(text)
            if not d and not foreign:                                  # в просьбе и в чужом языке произношение не судим
                async def judge():
                    t1 = time.time() - t0; r = await analyse(wav, text, code, await f); mark("разбор", t1); seen.update(r); await send(t="assess", data=r)
                    return les.judge(r, r["issues"], now["mode"], now["pick"])
                if now["mode"] in ("fix", "drill"):
                    fix, stop = await judge()
                else:                                                  # поправок вслух не будет — ответ разбора не ждёт
                    late = job(judge())
        les.remember(text, ""); slot = les.hist[-1]    # запоминаем по ходу: перебить могут в любой миг
        for s in CUT.split(fix):
            say(s); said.append(s)
        while not stop:
            x = await mind.get()
            if les.turn != turn:
                raise ConnectionResetError
            if isinstance(x, Exception):
                raise x
            if isinstance(x, tuple):
                tail = x[0]; break
            say(x); said.append(x); slot["content"] = aloud().replace("\u0301", "")
        slot["content"] = aloud().replace("\u0301", "") or "…"
        await send(t="say", text=aloud(), fix=len(fix)); await send(t="notes", text=tail)
        finished.set(); await pl
        if late:
            await late
        mark("всё"); await send(t="done", ms=tm, usd=round(cost["usd"], 6), total=round(api.spent["usd"], 5), **await record())
    except ConnectionResetError:                       # репетитора перебили: страница закрыла ответ
        if slot:
            await record()
        return res
    except Exception as e:
        try:                                           # собеседник не ответил, но поправка уже готова — пусть прозвучит
            if fix:
                await send(t="say", text=fix, fix=len(fix)); finished.set(); await pl
            await send(t="error", text=str(e)[:400]); await send(t="done", ms=tm, usd=round(cost["usd"], 6))
        except ConnectionResetError:
            pass
    finally:
        for x in jobs:
            x.cancel()
    return res


async def h_config(_):
    q = json.loads((ROOT / "web" / "quality.json").read_text(encoding="utf8"))
    return web.json_response(dict(models.page(q), modes=coach.MODES, picks=coach.PICKS, scenes={k: dict(name=v["name"], task=v["task"]) for k, v in coach.SCENES.items()}, spent=api.spent, azure=[c for c in LANGS if api.env("AZURE_SPEECH_KEY") and c in speech.AZURE_SCORES],
                                  langs={c: dict(name=lang(c).NAME, rate=lang(c).RATE, phrases=PHRASES[c], letters=lang(c).LETTER, demo=[dict(i=i, text=d["text"], note=d["note"]) for i, d in enumerate(DEMO[c])]) for c in LANGS}))


PICK = {"ru": ((0, 0), (1, 1), (10, 2), (17, 3), (23, 2), (29, 3)), "cs": ((0, 1), (12, 0), (15, 1), (19, 0), (24, 1), (7, 0))}


def demo_items(c):
    """Готовые записи с нарочной ошибкой — попробовать без микрофона."""
    from cases import SETS, VOICES as V, path
    return [dict(text=s[1], note=f"{s[0]}: «{s[2]}»", file=str(path(*V[c][k], s[2]))) for i, k in PICK[c] if path(*V[c][k], (s := SETS[c][i])[2]).exists()]


async def h_demo(req):
    return web.FileResponse(DEMO[code_of(req)][int(req.match_info["i"])]["file"])


MARKS = Path(os.environ.get("LT_MARKS") or DATA / "marks")                                # отметки «верно / зря» вместе с записями; только на этом ПК


def marks():
    f = MARKS / "marks.jsonl"                         # последняя отметка о пометке важнее прежних
    return {(m["id"], m["word"], m["kind"]): m for m in map(json.loads, open(f, encoding="utf8"))} if f.exists() else {}


async def h_mark(req):
    m = await req.json(); x = LAST.get(m["id"])
    if not x:
        raise web.HTTPNotFound(text="Запись уже забыта")
    MARKS.mkdir(parents=True, exist_ok=True); w = MARKS / f"{x['r']['id']}.wav"
    if not w.exists():
        w.write_bytes(audio.wav_bytes(x["wav"]))
    with open(MARKS / "marks.jsonl", "a", encoding="utf8") as f:
        f.write(json.dumps({k: m.get(k) for k in ("id", "word", "kind", "text", "red", "ok")} | dict(lang=x["r"]["lang"], said=x["r"]["text"]), ensure_ascii=False) + "\n")
    return web.json_response({})


async def h_marks(req):
    z = [m for m in marks().values() if m["lang"] == code_of(req)]
    return web.json_response(dict(n=len(z), ok=sum(m["ok"] for m in z)))


async def h_try(req):
    """«Проверь сам»: один этап отдельно, с временем и ценой."""
    q = req.query; code = code_of(req); stage = req.match_info["stage"]; api.meter.set(cost := dict(usd=0.0)); t0 = time.time(); text = q.get("text", "")[:400]; done = lambda **k: web.json_response(dict(ms=round((time.time() - t0) * 1000), usd=round(cost["usd"], 6), **k))
    try:
        if stage == "stt":
            x = LAST.get(q.get("id", "")); return done(text=await speech.transcribe(HTTP, x["wav"] if x else await body_wav(req), code, q.get("model")))
        if stage == "guess":
            new = await lexicon.propose(HTTP, text, code, q.get("model")); got, why = lexicon.explain(text, new, code)
            return done(new=new, got=got, why=why, late=time.time() - t0 > lexicon.WAIT)
        if stage == "talk":
            full = ""; first = None
            async for x in api.reply(HTTP, [models.pick("talk", q.get("model"))], coach.Lesson(code).messages(text, q.get("level", "A2"), note=coach.MOVES["ответ" if "?" in text else "своё"]), wait=15):
                full += x; first = first or (round((time.time() - t0) * 1000) if CUT.search(full) or "#" in full else None)
            talk, _, tail = full.partition("###"); return done(text=talk.replace("#", "").strip(), notes=tail.strip(), first=first or round((time.time() - t0) * 1000))
        if stage == "voice":
            v = models.voice(code, q.get("voice")); first = None; p = []
            async for sr, c in speech.speak(HTTP, text, *v[:2]):
                first = first or round((time.time() - t0) * 1000); p.append(c)
            return done(first=first, wav=base64.b64encode(audio.wav_bytes(np.frombuffer(b"".join(p), np.int16).astype(np.float32) / 32768, sr)).decode())
    except Exception as e:
        raise web.HTTPBadGateway(text=str(e)[:300])
    raise web.HTTPNotFound()


async def h_keep(req):
    """Запись для «Проверь сам»: одна на все модели распознавания."""
    k = uuid.uuid4().hex[:10]; LAST[k] = dict(wav=await body_wav(req), r={}); return web.json_response(dict(id=k))


RATING = MARKS.parent / "rating.json"                 # чей ответ или голос понравился больше: личный выбор вслепую


async def h_rating(req):
    d = json.loads(RATING.read_text(encoding="utf8")) if RATING.exists() else {}
    if req.method == "POST":
        m = await req.json()
        for k, won in ((m["win"], 1), (m["lose"], 0)):
            x = d.setdefault(m["stage"], {}).setdefault(k, [0, 0]); x[0] += won; x[1] += 1
        RATING.parent.mkdir(parents=True, exist_ok=True); RATING.write_text(json.dumps(d, ensure_ascii=False), encoding="utf8")
    return web.json_response(d)


async def h_journal(req):
    t = req.match_info.get("talk"); f = req.match_info.get("file")
    try:
        if req.method == "DELETE":
            await run(journal.delete, t); return web.json_response({})
        if req.method == "POST":
            m = await req.json(); await run(journal.write, t, dict(mark=m["mark"][:40], n=int(m["n"]), word=(m.get("word") or "")[:60], on=bool(m.get("on", True)))); return web.json_response({})
        if f:
            if not re.fullmatch(r"\d{3}\.wav", f):
                raise FileNotFoundError(f)
            return web.FileResponse(journal.folder(t) / f)
        return web.json_response(await run(journal.read, t) if t else await run(journal.talks))
    except FileNotFoundError:
        raise web.HTTPNotFound(text="Такой беседы в журнале нет")


async def h_reset(req):
    TALK.pop(req.query.get("sid", "x"), None); return web.json_response({})


# Адреса, с которых можно открыть страницу: по умолчанию только этот компьютер. Свой адрес с HTTPS и входом — LT_ORIGINS=https://пример.cz
ORIGINS = {f"http://{h}:{PORT}" for h in ("127.0.0.1", "localhost")} | {o.strip().rstrip("/") for o in os.environ.get("LT_ORIGINS", "").split(",") if o.strip()}
HOSTS = {o.split("://")[1] for o in ORIGINS}


@web.middleware
async def guard(req, handler):
    # чужая страница в браузере не должна тратить ключ
    if req.host not in HOSTS or req.headers.get("Origin", next(iter(ORIGINS))) not in ORIGINS:
        raise web.HTTPForbidden(text="Этот адрес не разрешён")
    r = await handler(req)
    if not r.prepared:
        r.headers["Cache-Control"] = "no-store"
    return r


async def index(_):
    return web.FileResponse(ROOT / "web" / "index.html")


async def start(app):
    global HTTP
    HTTP = httpx.AsyncClient(timeout=httpx.Timeout(60, connect=10), limits=httpx.Limits(max_connections=20, keepalive_expiry=120))
    for c, t in (("ru", "да"), ("cs", "ano")):
        A[c] = await run(assess.Assessor, c)
        await analyse(np.random.default_rng(0).normal(0, .01, 32000).astype(np.float32), t, c)
    LAST.clear(); print(f"Готово: http://127.0.0.1:{PORT}", flush=True)


sys.path.insert(0, str(ROOT / "lab"))
DEMO = {c: demo_items(c) for c in LANGS}
app = web.Application(client_max_size=30 << 20, middlewares=[guard]); app.on_startup.append(start)
app.add_routes([web.get("/", index), web.get("/api/config", h_config), web.post("/api/assess", h_assess), web.get("/api/say", h_say), web.get("/api/resynth/{id}", h_resynth), web.get("/api/wav/{id}", h_wav), web.get("/api/azure/{id}", h_azure),
                web.get("/api/demo/{i}", h_demo), web.post("/api/turn", h_turn), web.post("/api/reset", h_reset), web.post("/api/keep", h_keep), web.post("/api/try/{stage}", h_try), web.get("/api/rating", h_rating), web.post("/api/rating", h_rating),
                web.get("/api/journal", h_journal), web.delete("/api/journal", h_journal), web.get("/api/journal/{talk}", h_journal), web.delete("/api/journal/{talk}", h_journal), web.post("/api/journal/{talk}", h_journal), web.get("/api/journal/{talk}/{file}", h_journal), web.get("/api/marks", h_marks), web.post("/api/marks", h_mark), web.static("/", ROOT / "web")])
if __name__ == "__main__":
    web.run_app(app, host="127.0.0.1", port=PORT, print=None)
