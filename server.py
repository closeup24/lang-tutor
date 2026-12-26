"""Сервер репетитора: http://127.0.0.1:8791. Слух и правила считает этот компьютер (или сервер сайта); распознавание, собеседник и голос — в облаке."""
import asyncio
import base64
import hashlib
import io
import json
import os
import re
import shutil
import sys
import threading
import time
import uuid

import httpx
import numpy as np
import soundfile as sf
from aiohttp import web

import site_api
from tutor import NATIVE, ROOT, api, assess, audio, coach, commands, drills, lang, lexicon, models, ready, recognizers, speech, store, which

PORT = int(os.environ.get("LT_PORT", 8791))
A: dict[str, assess.Assessor] = {}
GPU = asyncio.Lock()
LAST: dict[str, dict] = {}
EARLY: dict[tuple, dict] = {}                         # человек и вкладка → фраза, отданная на паузе: её уже слушают
TALK: dict[str, coach.Lesson] = {}
HTTP: httpx.AsyncClient


async def run(f, *a):
    return await asyncio.get_running_loop().run_in_executor(None, f, *a)


def code_of(req) -> str:
    c = req.query.get("lang") or site_api.pair(req)["target"]
    if c not in A:
        raise web.HTTPBadRequest(text="Для этого языка не скачаны обученные слои: python tools/fetch.py")
    return c


def mine(req, k: str) -> dict:
    """Недавняя запись этого человека; чужую не отдаём."""
    x = LAST.get(k)
    if not x or x["who"] != req["user"]["id"]:
        raise web.HTTPNotFound(text="Запись уже забыта — запиши снова")
    return x


async def alone(f, *a):
    """Один расчёт за раз. Ждать результат можно бросить, а начатый счёт не прервать: замок держит он сам, иначе два счёта сошлись бы в памяти."""
    async def count():
        async with GPU:
            return await run(f, *a)
    t = asyncio.create_task(count()); t.add_done_callback(quiet); return await asyncio.shield(t)


def quiet(t):
    """Ошибку брошенной задачи никто не спросит — не пишем о ней в журнал сервера."""
    t.cancelled() or t.exception()


async def layers(wav, stop=None):
    return await alone(recognizers.pxeus().layers, wav, stop)


async def analyse(wav, text, code, f=None, folder=None, aim=None, others=None):
    if f is None:
        f = await layers(wav)
    r = await alone(lambda: A[code](wav, text, layers=f, aim=aim, others=others))
    r |= dict(id=uuid.uuid4().hex[:10], text=text, lang=code, issues=coach.personal(coach.issues(r, code), store.habits(folder) if folder else {}))
    for i in r["issues"]:
        if k := drills.of(code, i):
            i["drill"] = k
    remember(r["id"], wav, r, folder and folder["user"])
    return r


def remember(k, wav, r, who):
    """Последние записи держим в памяти — переслушать и разобрать ещё раз: не больше двухсот и не больше десяти минут звука."""
    LAST[k] = dict(wav=wav, r=r, who=who)
    while len(LAST) > 200 or len(LAST) > 1 and sum(len(x["wav"]) for x in LAST.values()) > 600 * audio.SR:
        del LAST[next(iter(LAST))]


LONGEST = 60                                          # секунд в одной записи


async def body_wav(req) -> np.ndarray:
    """Присланная запись. Не длиннее минуты: слуху на неё нужно до полугигабайта памяти, а на пять минут — уже больше, чем есть у сервера."""
    b = await req.read()
    if b[:4] == b"RIFF":
        x = audio.load(b)
    else:                                             # файлу из сети разрешаем только сам звук: ни других файлов, ни адресов
        if not shutil.which("ffmpeg"):
            raise web.HTTPBadRequest(text="Здесь читают только WAV: для других форматов нужна программа ffmpeg")
        p = await asyncio.create_subprocess_exec("ffmpeg", "-loglevel", "error", "-protocol_whitelist", "pipe", "-i", "pipe:0", "-t", str(LONGEST + 1), "-ac", "1", "-ar", "16000", "-f", "s16le", "pipe:1", stdin=-1, stdout=-1, stderr=-1)
        o, e = await p.communicate(b)
        if not o:
            raise web.HTTPBadRequest(text="Не удалось прочитать звук: " + e.decode(errors="replace")[:200])
        x = np.frombuffer(o, np.int16).astype(np.float32) / 32768
    if len(x) > LONGEST * 16000:
        raise web.HTTPBadRequest(text="Слишком длинно: за один раз — до минуты")
    return x


def begin(wav, usd=0.0, stt=None):
    """Слух начинает сразу. stop — бросить на полпути: человек заговорил дальше или ушёл."""
    stop = threading.Event(); a = dict(wav=wav, stop=stop, cost=dict(usd=usd), f=asyncio.create_task(layers(wav, stop)), text=stt and asyncio.create_task(stt))
    a["f"].add_done_callback(quiet); return a


def seat(req) -> tuple:
    """Чья это запись: у каждой вкладки своя, иначе две открытые страницы сбивали бы друг друга."""
    return req["user"]["id"], req.query.get("tab", "")[:40]


def claim(who) -> dict | None:
    if a := EARLY.pop(who, None):
        a["timer"].cancel()                            # не то запись с её памятью ждала бы своего срока
    return a


def drop(who) -> float:
    """Начатое на паузе не пригодилось. Отдаёт, сколько на него потрачено: это тоже цена следующей реплики."""
    if not (a := claim(who)):
        return 0.0
    a["stop"].set()
    if a["text"]:
        a["text"].cancel()
    return a["cost"]["usd"]


async def h_early(req):
    """Треть секунды тишины — скорее всего, фраза закончена. Начинаем слушать и распознавать, пока страница ждёт, не продолжит ли человек: ответ приходит на полсекунды раньше."""
    who = seat(req); code = code_of(req); wav = await body_wav(req); usd = drop(who); api.meter.set(cost := dict(usd=usd))
    a = EARLY[who] = begin(wav, stt=speech.transcribe(HTTP, wav, code, req.query["stt"] or None) if "stt" in req.query else None) | dict(id=req.query.get("id"), cost=cost)
    if a["text"]:
        a["text"].add_done_callback(quiet)
    a["timer"] = asyncio.get_running_loop().call_later(30, drop, who)      # за продолжением никто не пришёл
    while len(EARLY) > 12:
        drop(next(iter(EARLY)))
    return web.json_response({})


async def phrase(req) -> dict:
    """Реплика: прислана сейчас — или отдана раньше, на паузе, и уже разбирается."""
    who = seat(req); k = req.query.get("early")
    if not k:
        usd = drop(who); return begin(await body_wav(req), usd)
    if (EARLY.get(who) or {}).get("id") != k:
        raise web.HTTPConflict(text="Запись потерялась по дороге")      # страница пришлёт её целиком
    return claim(who)


async def h_assess(req):
    """Разбор одной фразы. С card — это произнесённая карточка: запись остаётся в её истории."""
    code = code_of(req); wav = await body_wav(req); t = time.time(); text = req.query.get("text", "").strip(); fo = site_api.pair(req)
    f, got = await asyncio.gather(layers(wav), speech.transcribe(HTTP, wav, code)) if not text else (await layers(wav), text)
    r = await analyse(wav, text or await lexicon.restore(HTTP, got, code), code, f, fo, others=() if "card" in req.query else None); r |= dict(transcript=got, ms=round((time.time() - t) * 1000))
    if "card" in req.query and (why := drills.off(r)):      # другое слово или тишина: судить нечего и в историю карточки не идёт
        return web.json_response(dict(words=[], why=why))
    if "card" in req.query and r["words"]:
        r["turn"] = (await run(store.add, fo, time.strftime("card-%Y-%m-%d"), dict(mode="card", heard=text, text=text, issues=r["issues"], result=r, said="", ms={}), wav))[2]
        await run(store.learn, fo, drills.levels(code, r))
    return web.json_response(r)


async def h_drill(req):
    """Попытка в тренировке: насколько чисто вышел один звук и что изменить. Облако не нужно."""
    code = code_of(req); fo = site_api.pair(req); s = drills.book(code).get(req.match_info["id"]); text = req.query.get("text", "").strip()[:200]; t0 = time.time()
    if not s or not text:
        raise web.HTTPNotFound(text="Такого упражнения нет")
    a = await phrase(req); r = await analyse(a["wav"], text, code, await a["f"], fo, drills.aim(code, s, text), [x["text"] for x in s["steps"]]); d = drills.judge(code, s, text, r)
    if not d["unsure"]:
        d |= dict(turn=(await run(store.add, fo, time.strftime("drill-%Y-%m-%d"), dict(mode="sound", drill=s["id"], level=d["level"], heard=text, text=text, issues=r["issues"], result=r, said="", ms={}), LAST[r["id"]]["wav"]))[2])
        await run(store.learn, fo, drills.levels(code, r) | {s["id"]: [d["level"]]}, s["id"])
    return web.json_response(d | dict(ms=round((time.time() - t0) * 1000)))


async def h_sample(req):
    """Готовый образец для тренировки: голоса записаны заранее, ключи не нужны."""
    F = [drills.sample(code_of(req), req.query.get("text", ""), v, "slow" in req.query and req.query["slow"] != "0") for v in (int(req.query.get("v", 0)), *range(drills.VOICES))]
    if not (f := next((f for f in F if f.exists()), None)):      # этим голосом чисто не вышло — прочтёт другой
        return web.Response(status=204)                # записаны только слова упражнений; остальные читает синтез
    x, sr = await run(sf.read, str(f), -1, 0, None, "float32")
    return web.Response(body=audio.wav_bytes(x, sr), content_type="audio/wav", headers={"Cache-Control": "private, max-age=604800"})


async def h_second(req):
    """Та же запись на слух другой модели: ?id= — недавняя, ?turn= — из прежних бесед."""
    q = req.query; wav = mine(req, q["id"])["wav"] if q.get("id") else await run(audio.load, str(store.path(site_api.pair(req), int(q["turn"]))))
    return web.json_response(await speech.second(HTTP, wav, q["text"][:400], code_of(req)))


async def h_azure(req):
    """Та же запись глазами Azure — для сравнения с нашим разбором."""
    x = mine(req, req.match_info["id"])
    d = (await speech.azure_score(HTTP, x["wav"], x["r"]["text"], x["r"]["lang"])).get("NBest", [{}])[0]
    return web.json_response(dict(score=d.get("PronScore", d.get("PronunciationAssessment", {}).get("PronScore")), words=[dict(text=w["Word"], score=w.get("AccuracyScore", w.get("PronunciationAssessment", {}).get("AccuracyScore"))) for w in d.get("Words", [])]))


async def h_say(req):
    """Образец произношения. Готовый хранится на диске: второй раз за него не платим."""
    code = code_of(req); text, m, v = req.query["text"][:400], *models.voice(code, req.query.get("voice"))[:2]; slow = int(req.query.get("rate", 0))
    f = store.HOME / "say" / f"{hashlib.sha256(f'{code}|{text}|{m}|{v}|{slow}'.encode()).hexdigest()[:24]}.ogg"
    if not f.exists():
        b = await sample(text, m, v, code, slow); f.parent.mkdir(parents=True, exist_ok=True); x, sr = sf.read(io.BytesIO(b), dtype="float32"); f.write_bytes(audio.opus(x, sr))
    x, sr = await run(sf.read, str(f), -1, 0, None, "float32")
    return web.Response(body=audio.wav_bytes(x, sr), content_type="audio/wav")


async def sample(text, model, voice, code, rate=0):
    """Образец обязан быть верным: голос Microsoft иногда ошибается в ударении («свежа́я»). Наш разбор это слышит — тогда читает другой голос."""
    first = None
    for m, v in dict.fromkeys([(model, voice), (models.E4, "sarah")]):
        p = [(sr, c) async for sr, c in speech.speak(HTTP, text, m, v, rate)]
        b = audio.wav_bytes(np.frombuffer(b"".join(c for _, c in p), np.int16).astype(np.float32) / 32768, p[0][0]); first = first or b
        f = await layers(w := audio.load(b)); r = await alone(lambda: A[code](w, text, False, f))
        if not any(q["red"] and q["kind"] in ("stress", "length") for q in coach.issues(r, code)):
            return b
    return first


async def h_wav(req):
    return web.Response(body=audio.wav_bytes(mine(req, req.match_info["id"])["wav"]), content_type="audio/wav")


CUT = re.compile(r"(?<=[.!?…])\s+")


async def h_turn(req):
    """Одна реплика разговора. Отвечает потоком строк JSON: услышанное → разбор → исправление и ответ со звуком → подсказки. С hello репетитор начинает сам."""
    q = req.query; fo = site_api.pair(req); code = code_of(req); native = fo["native"]; hello = "hello" in q; a = None if hello else await phrase(req); wav = a and a["wav"]
    now = dict(mode=q.get("mode", "fix"), pick=int(q.get("pick", 1)), rate=int(q.get("rate", 0)), lang=code, scene=q.get("scene") or "cafe"); me = models.voice(code, q.get("voice." + code)); model = models.pick("talk", q.get("talk")); lv = q.get("level", "A2")
    les = TALK.setdefault((fo["user"], q.get("sid", "x")), coach.Lesson(code)); les.code, les.native, les.own = code, native, store.prefs("folder", fo["id"]).get("own", ""); les.turn = turn = les.turn + 1; t0 = time.time(); tm = {}; api.meter.set(cost := dict(usd=0.0))
    if q.get("cut") and les.hist and les.hist[-1]["role"] == "assistant":      # репетитора перебили: в память — только сказанное вслух
        s = CUT.split(les.hist[-1]["content"])[:int(q["cut"])]
        les.hist[-1]["content"] = (" ".join(s) + " …(перебит)") if s else "…(перебит)"
    res = web.StreamResponse(headers={"Content-Type": "application/x-ndjson", "Cache-Control": "no-store"}); await res.prepare(req)
    lock = asyncio.Lock(); jobs = []; lines = asyncio.Queue(); bad = []      # bad — сбои, о которых узнал ученик

    async def send(**k):
        if k["t"] == "error":
            bad.append(k["text"])
        async with lock:
            await res.write((json.dumps(k, ensure_ascii=False) + "\n").encode())

    def mark(k):                                                       # через сколько после конца реплики готов шаг
        tm.setdefault(k, round((time.time() - t0) * 1000))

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
            o = asyncio.Queue(); lines.put_nowait((s, o)); job(voicer(s, o))

    async def player():                                                # звук предложений — строго по порядку; None — предложений больше не будет
        i = 0
        while line := await lines.get():
            s, o = line; first = True
            while (x := await o.get()) is not None:
                if isinstance(x, Exception):
                    await send(t="error", text=api.plain(x)); continue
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
    mind = mj = slot = None; new = {}; seen = {}; heard = text = fix = tail = ""; said = []; after = 0; kept = None      # after — сколько знаков речи звучит до поправки

    def aloud():
        return " ".join(s.strip() for s in said if s.strip())

    async def record():
        """Журнал: всё об этой реплике вместе с записью голоса. Один раз: связь могла оборваться уже после записи."""
        nonlocal kept
        if kept is not None or q.get("log", "1") != "1":
            return kept or {}
        kept = {}
        les.talk, n, k = await run(store.add, fo, les.talk, dict(lang=code, mode=now["mode"], pick=now["pick"], rate=now["rate"], level=lv, heard=heard, text=text, issues=seen.get("issues", []), result=seen, set=new, said=aloud(), fix=len(fix), after=after, notes=tail,
                                models=dict(stt=models.pick("stt", q.get("stt")), guess=models.pick("guess", q.get("guess")), talk=model, voice=me[0]), ms=tm, usd=round(cost["usd"], 6)) | (dict(errors=bad) if bad else {}) | (dict(cut=int(q["cut"])) if q.get("cut") else {}) | (dict(scene=now["scene"]) if now["mode"] == "scene" else {}), wav if heard else None, q.get("sid", "x"))
        if seen.get("words"):
            await run(store.learn, fo, drills.levels(code, seen))
        kept = dict(talk=les.talk, n=n, turn=k); return kept
    try:
        pl = job(player()); stop = False; late = None
        if hello:
            ask("", coach.ENTER if now["mode"] == "scene" else coach.HELLO if not les.hist else coach.AFTER)
        else:
            f = a["f"]; f.add_done_callback(lambda _: mark("слух"))      # слух не ждёт распознавания
            text = await (a["text"] or speech.transcribe(HTTP, wav, code, q.get("stt"))); mark("распознавание"); cost["usd"] += a["cost"]["usd"]
            if not text:
                await send(t="done", empty=True); return res
            await send(t="heard", text=text); heard = text; known = les.again(text); text = known or text; foreign = which(text, native, code) != code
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
                if "lang" in new and new["lang"] not in A:
                    del new["lang"]
                if "lang" in new:                                      # другая папка: слова и записи — там
                    code = les.code = new["lang"]; fo = store.folder(fo["user"], native, code); les.talk = None
                if "voice" in new:
                    names = [k for k, v in models.VOICES[code].items() if speech.route(v[0], "voice")] or list(models.VOICES[code]); k = q.get("voice." + code); new["voice"] = names[(names.index(k) if k in names else 0) + 1 - len(names)]
                me = models.voice(code, new.get("voice") or q.get("voice." + code))
                fix = "" if "end" in new else coach.done(code, new, old, me[3] == "ж")
                await send(t="set", set=new); ask(text, coach.BYE if "end" in new else coach.ENTER if new.get("mode") == "scene" or "scene" in new else coach.AFTER)
            elif asks:
                ask(text)
            if not d and not foreign:                                  # в просьбе и в чужом языке произношение не судим
                async def judge():
                    try:
                        r = await analyse(wav, text, code, await f, fo)
                    except Exception as e:                     # без разбора беседа всё равно идёт дальше
                        await send(t="error", text="Разбор не вышел. " + api.plain(e)); return "", False
                    mark("разбор"); seen.update(r); await send(t="assess", data=r)
                    return les.judge(r, r["issues"], now["mode"], now["pick"]) if les.turn == turn else ("", True)
                late = job(judge())
        les.remember(text, ""); slot = les.hist[-1]; head = None      # запоминаем по ходу: перебить могут в любой миг

        def speak(s):
            say(s); said.append(s); slot["content"] = aloud().replace("\u0301", "")

        async def correct():
            """Поправка — на своё место в речи."""
            nonlocal fix, stop, late, after
            v, late = late, None; got = await v
            if les.turn != turn:                       # пока слушали, человек заговорил снова: этот ответ уже прошлый
                raise ConnectionResetError
            fix, stop = got; after = len(aloud()) + bool(aloud())
            for s in CUT.split(fix):
                speak(s)
        for s in CUT.split(fix):                       # просьба выполнена — подтверждаем
            speak(s)
        if late and now["mode"] == "drill":            # повторять или идти дальше, без разбора не решить
            await correct()
        elif late and now["mode"] == "fix":            # разбор успел к первой фразе собеседника — поправка звучит первой
            head = job(mind.get()); await asyncio.wait({late, head}, return_when=asyncio.FIRST_COMPLETED)
            if not late.done():
                await asyncio.wait({late}, timeout=.3)
            if late.done():
                await correct()
        while not stop:
            x = await (head or mind.get()); head = None
            if les.turn != turn:
                raise ConnectionResetError
            if isinstance(x, Exception):               # собеседник не ответил, но поправка пусть прозвучит
                if late and now["mode"] == "fix":
                    await correct()
                raise x
            if isinstance(x, tuple):
                tail = x[0]; break
            if late and now["mode"] == "fix" and (late.done() or len(aloud()) > 30 or x.rstrip().endswith("?")):      # не успел (сервер без видеокарты) — сначала отклик на смысл, потом поправка, вопрос последним
                await correct()
            speak(x)
        if late and now["mode"] == "fix":
            await correct()
        slot["content"] = aloud().replace("\u0301", "") or "…"
        await send(t="say", text=aloud(), fix=len(fix), after=after); await send(t="notes", text=tail)
        lines.put_nowait(None); await pl
        if late:
            await late
        mark("всё"); await send(t="done", ms=tm, usd=round(cost["usd"], 6), total=round(api.spent["usd"], 5), **await record())
    except ConnectionResetError:                       # репетитора перебили: страница закрыла ответ
        if slot:
            await record()
        return res
    except Exception as e:
        try:
            if said:
                await send(t="say", text=aloud(), fix=len(fix), after=after); lines.put_nowait(None); await pl
            await send(t="error", text=api.plain(e)); await send(t="done", ms=tm, usd=round(cost["usd"], 6), **await record())      # и без ответа: по журналу потом видно, что случилось
        except ConnectionResetError:
            if slot:
                await record()
    finally:
        for x in jobs:
            x.cancel()
        if a:
            a["stop"].set()
    return res


async def h_config(req):
    q = json.loads((ROOT / "web" / "quality.json").read_text(encoding="utf8"))
    return web.json_response(dict(models.page(q), second=speech.SECOND, modes=coach.MODES, picks=[dict(name=n, at=t) for n, t in zip(coach.PICKS, coach.PICK)], scenes={k: dict(name=v["name"], task=v["task"]) for k, v in coach.SCENES.items()}, spent=api.spent["usd"], azure=[c for c in A if api.env("AZURE_SPEECH_KEY") and c in speech.AZURE_SCORES],
                                  native={c: lang(c).NAME for c in NATIVE}, langs={c: dict(name=lang(c).NAME, by=coach.SPEAK[c][0], rate=lang(c).RATE, phrases=lexicon.PHRASES[c], letters=lang(c).LETTER, demo=[dict(i=i, text=d["text"], note=d["note"]) for i, d in enumerate(DEMO[c])]) for c in A}))


PICK = {"ru": ((0, 0), (1, 1), (10, 2), (17, 3), (23, 2), (29, 3)), "cs": ((0, 1), (12, 0), (15, 1), (19, 0), (24, 1), (7, 0))}


def demo_items(c):
    """Готовые записи с нарочной ошибкой — попробовать без микрофона."""
    from cases import SETS, VOICES as V, path
    return [dict(text=s[1], note=f"{s[0]}: «{s[2]}»", file=str(path(*V[c][k], s[2]))) for i, k in PICK.get(c, ()) if path(*V[c][k], (s := SETS[c][i])[2]).exists()]


async def h_demo(req):
    return web.FileResponse(DEMO[code_of(req)][int(req.match_info["i"])]["file"])


async def h_try(req):
    """«Проверь сам»: один этап отдельно, с временем и ценой."""
    q = req.query; code = code_of(req); stage = req.match_info["stage"]; api.meter.set(cost := dict(usd=0.0)); t0 = time.time(); text = q.get("text", "")[:400]; done = lambda **k: web.json_response(dict(ms=round((time.time() - t0) * 1000), usd=round(cost["usd"], 6), **k))
    try:
        if stage == "stt":
            return done(text=await speech.transcribe(HTTP, mine(req, q["id"])["wav"] if q.get("id") else await body_wav(req), code, q.get("model")))
        if stage == "guess":
            new = await lexicon.propose(HTTP, text, code, q.get("model")); got, why = lexicon.explain(text, new, code)
            return done(new=new, got=got, why=why, late=time.time() - t0 > lexicon.WAIT)
        if stage == "talk":
            full = ""; first = None
            async for x in api.reply(HTTP, [models.pick("talk", q.get("model"))], coach.Lesson(code, site_api.pair(req)["native"]).messages(text, q.get("level", "A2"), note=coach.MOVES["ответ" if "?" in text else "своё"]), wait=15):
                full += x; first = first or (round((time.time() - t0) * 1000) if CUT.search(full) or "#" in full else None)
            talk, _, tail = full.partition("###"); return done(text=talk.replace("#", "").strip(), notes=tail.strip(), first=first or round((time.time() - t0) * 1000))
        if stage == "voice":
            v = models.voice(code, q.get("voice")); first = None; p = []
            async for sr, c in speech.speak(HTTP, text, *v[:2]):
                first = first or round((time.time() - t0) * 1000); p.append(c)
            return done(first=first, wav=base64.b64encode(audio.wav_bytes(np.frombuffer(b"".join(p), np.int16).astype(np.float32) / 32768, sr)).decode())
    except Exception as e:
        raise web.HTTPBadGateway(text=api.plain(e))
    raise web.HTTPNotFound()


async def h_keep(req):
    """Запись для «Проверь сам»: одна на все модели распознавания."""
    k = uuid.uuid4().hex[:10]; remember(k, await body_wav(req), {}, req["user"]["id"]); return web.json_response(dict(id=k))


async def h_rating(req):
    """Чей ответ или голос понравился больше: личный выбор вслепую."""
    u = req["user"]["id"]; d = store.prefs("user", u).get("rating", {})
    if req.method == "POST":
        m = await req.json()
        for k, won in ((m["win"], 1), (m["lose"], 0)):
            x = d.setdefault(str(m["stage"])[:10], {}).setdefault(str(k)[:80], [0, 0]); x[0] += won; x[1] += 1
        store.prefs("user", u, dict(rating=d))
    return web.json_response(d)


async def h_reset(req):
    TALK.pop((req["user"]["id"], req.query.get("sid", "x")), None); return web.json_response({})


# Адреса, с которых можно открыть страницу: по умолчанию только этот компьютер. Свой адрес с HTTPS и входом — LT_ORIGINS=https://пример.cz
ORIGINS = {f"http://{h}:{PORT}" for h in ("127.0.0.1", "localhost")} | {o.strip().rstrip("/") for o in os.environ.get("LT_ORIGINS", "").split(",") if o.strip()}
HOSTS = {o.split("://")[1] for o in ORIGINS}


PICTURES = "https://static.arasaac.org https://api.openverse.org https://upload.wikimedia.org https://pixabay.com https://cdn.pixabay.com https://images.pexels.com"      # миниатюры при выборе картинки
SAFE = {"Content-Security-Policy": f"default-src 'self'; script-src 'self' 'wasm-unsafe-eval' blob:; worker-src 'self' blob:; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: {PICTURES}; media-src 'self' blob:; connect-src 'self' data: blob:; frame-ancestors 'none'; base-uri 'none'; form-action 'self'",
        "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer", "Permissions-Policy": "microphone=(self), camera=(), geolocation=()"}


@web.middleware
async def guard(req, handler):
    # чужая страница в браузере не должна тратить ключ
    if req.host not in HOSTS or req.headers.get("Origin", next(iter(ORIGINS))) not in ORIGINS:
        raise web.HTTPForbidden(text="Этот адрес не разрешён")
    r = await handler(req)
    if not r.prepared:
        r.headers.update(SAFE); r.headers["Cache-Control"] = "public, max-age=2592000" if req.path.startswith("/vendor/") else "no-cache" if not req.path.startswith("/api/") else "private, max-age=31536000" if req.path.startswith("/api/picture/") else "no-store"
    return r


async def healthz(_):
    """Жив ли сайт и что на нём запущено: смотрит Docker и hosting/release.sh."""
    return web.json_response(dict(ok=set(A) == set(ready()), langs=list(A), commit=os.environ.get("LT_COMMIT", "")))


async def index(_):
    return web.FileResponse(ROOT / "web" / "index.html")


async def start(app):
    global HTTP
    HTTP = app["http"] = httpx.AsyncClient(timeout=httpx.Timeout(60, connect=10), limits=httpx.Limits(max_connections=40, keepalive_expiry=120))
    if n := await run(store.adopt):
        print(f"Прежний журнал перенесён: реплик {n}", flush=True)
    for c in ready():
        a = await run(assess.Assessor, c); await run(a, np.random.default_rng(0).normal(0, .01, 32000).astype(np.float32), lexicon.PHRASES[c][0]); A[c] = a
    print(f"Готово: http://127.0.0.1:{PORT}, языки: {', '.join(A)}", flush=True)


sys.path.insert(0, str(ROOT / "lab"))
DEMO = {c: demo_items(c) for c in ready()}
app = web.Application(client_max_size=30 << 20, middlewares=[guard, site_api.door]); app.on_startup.append(start)
app.add_routes([web.get("/", index), web.get("/healthz", healthz), web.get("/api/config", h_config), web.post("/api/assess", h_assess), web.get("/api/say", h_say), web.get("/api/sample", h_sample), web.post("/api/drill/{id}", h_drill), web.post("/api/early", h_early), web.get("/api/wav/{id}", h_wav), web.get("/api/azure/{id}", h_azure), web.post("/api/second", h_second), web.get("/api/demo/{i}", h_demo), web.post("/api/turn", h_turn), web.post("/api/reset", h_reset),
                web.post("/api/keep", h_keep), web.post("/api/try/{stage}", h_try), web.get("/api/rating", h_rating), web.post("/api/rating", h_rating), *site_api.R, web.static("/", ROOT / "web")])
if __name__ == "__main__":
    web.run_app(app, host=os.environ.get("LT_HOST", "127.0.0.1"), port=PORT, print=None)
