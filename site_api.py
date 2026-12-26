"""Всё, кроме разговора: вход и приглашения, ключи, словарик с карточками, записи голоса, статистика, журнал, указания моделей."""
import asyncio
import io
import json
import re
import time
import traceback

import numpy as np
import soundfile as sf
from aiohttp import web

from tutor import LANGS, NATIVE, api, cards, coach, commands, diary, drills, lexicon, models, scores, speech, store

R = web.RouteTableDef()
COOKIE = "lt"
OPEN = {"/api/me", "/api/login", "/api/join", "/api/invited"}      # можно без входа
FAILS: dict[str, list[float]] = {}                   # неудачные попытки входа: имя или адрес → когда


async def run(f, *a, **k):
    return await asyncio.get_running_loop().run_in_executor(None, lambda: f(*a, **k))


def ok(d=None, **k):
    return web.json_response(d if d is not None else k)


def slow_down(req, name: str = ""):
    """Подбор пароля: 8 неудач на имя и 30 с одного адреса за четверть часа."""
    now = time.time(); ip = (req.headers.get("X-Forwarded-For", "").split(",")[-1].strip() if store.SITE else "") or req.remote or "?"
    for k in list(FAILS):
        FAILS[k] = [t for t in FAILS[k] if now - t < 900]
        if not FAILS[k]:
            del FAILS[k]
    ks = [("ip:" + ip, 30)] + ([("n:" + name.lower(), 8)] if name else [])
    if any(len(FAILS.get(k, ())) >= n for k, n in ks):
        raise web.HTTPTooManyRequests(text="Слишком много попыток. Подожди четверть часа")
    return lambda: [FAILS.setdefault(k, []).append(now) for k, _ in ks]


def let_in(token: str):
    r = ok(); r.set_cookie(COOKIE, token, max_age=90 * store.DAY, httponly=True, secure=store.SITE, samesite="Strict", path="/"); return r


def pair(req) -> dict:
    """Папка из адреса (?pair=ru-cs), иначе последняя открытая."""
    u = req["user"]; a, _, b = (req.query.get("pair") or store.prefs("user", u["id"]).get("pair") or "ru-cs").partition("-"); return store.folder(u["id"], a, b)


@R.get("/api/me")
async def me(req):
    u = req["user"]
    if not u:
        return ok(site=True, user=None)
    f = pair(req); w = api.wallet.get() or {}; lent = api.lent.get()
    return ok(site=store.SITE, user=dict(id=u["id"], name=u["name"], admin=bool(u["admin"])), pair=f"{f['native']}-{f['target']}", folders=[dict(pair=f"{x['native']}-{x['target']}", words=x["words"], said=x["said"]) for x in store.folders(u["id"])],
              prefs=store.prefs("user", u["id"]), folder=store.prefs("folder", f["id"]), host=api.host.get(), keys={k: "хозяина" if k in lent else "свой" if k in w else "с компьютера" if api.env(k) else "" for k in store.KEYS})


@R.post("/api/login")
async def login(req):
    d = await req.json(); failed = slow_down(req, d.get("name", ""))
    try:
        return let_in(await run(store.login, d.get("name", ""), d.get("password", "")))
    except store.Refused:
        failed(); raise


@R.get("/api/invited")
async def invited(req):
    failed = slow_down(req)
    try:
        r = store.invited(req.query.get("token", "")); return ok(note=r["note"], paid=bool(r["payer"]))
    except store.Refused:
        failed(); raise


@R.post("/api/join")
async def join(req):
    d = await req.json(); failed = slow_down(req)
    try:
        return let_in(await run(store.join, d.get("token", ""), d.get("name", ""), d.get("password", "")))
    except store.Refused:
        failed(); raise


@R.post("/api/logout")
async def logout(req):
    store.logout(req.cookies.get(COOKIE, "")); r = ok(); r.del_cookie(COOKIE, path="/"); return r


@R.post("/api/password")
async def password(req):
    d = await req.json(); failed = slow_down(req, req["user"]["name"])
    try:
        return let_in(await run(store.repass, req["user"], d.get("old", ""), d.get("new", "")))
    except store.Refused:
        failed(); raise


def boss(req):
    if not req["user"]["admin"]:
        raise web.HTTPForbidden(text="Это может только хозяин сайта")
    return req["user"]


@R.get("/api/people")
async def people(req):
    """Люди и приглашения; usd — сколько человек потратил за 30 дней на ключах того, кто спрашивает."""
    u = boss(req); now = int(time.time())
    return ok(people=store.q("select id,name,admin,off,at,payer>0 paid,(select max(at) from session where user=user.id) seen,(select sum(usd) from spend where payer=? and user=user.id and day>?) usd from user order by at", u["id"], now // store.DAY - 30), invites=store.q("select substr(hash,1,12) id,note,till,payer>0 paid from invite where used is null and till>? order by at desc", now))


@R.post("/api/people")
async def people_do(req):
    u = boss(req); d = await req.json()
    if "invite" in d:
        return ok(token=store.invite(u["id"], str(d["invite"]), payer=u["id"] if d.get("paid") else 0))
    if "revoke" in d:
        store.put("delete from invite where substr(hash,1,12)=?", str(d["revoke"])); return ok()
    if "paid" in d:                                    # взять человека на свой счёт или вернуть его на свои ключи
        payer = u["id"] if d["paid"] else 0
        store.put("update invite set payer=? where substr(hash,1,12)=? and admin=0", payer, str(d["pending"])) if "pending" in d else store.put("update user set payer=? where id=? and admin=0", payer, int(d["user"])); return ok()
    if d.get("user") == u["id"]:
        raise store.Refused("Себя отключить нельзя")
    store.put("update user set off=? where id=?", int(bool(d["off"])), int(d["user"])); store.put("delete from session where user=?", int(d["user"])); return ok()


@R.post("/api/prefs")
async def prefs(req):
    """Настройки: user — общие, folder — этой пары языков."""
    d = await req.json(); f = pair(req)
    return ok(user=store.prefs("user", req["user"]["id"], d.get("user")), folder=store.prefs("folder", f["id"], d.get("folder")))


@R.post("/api/keys")
async def keys(req):
    d = await req.json(); store.set_key(req["user"]["id"], d.get("name", ""), d.get("value", "")); return ok()


@R.post("/api/scores")
async def fresh_scores(req):
    """Скачать свежие оценки Artificial Analysis ключом хозяина."""
    boss(req)
    try:
        return ok(await asyncio.to_thread(scores.update))
    except RuntimeError as e:
        raise store.Refused(str(e))


# ---------- словарик ----------
@R.get("/api/words")
async def words(req):
    return ok(await run(store.words, pair(req)))


@R.post("/api/words")
async def words_add(req):
    """Добавить слово или фразу; перевод, пример и подсказка для картинки подбираются сразу."""
    d = await req.json(); f = pair(req); w = store.add_word(f, str(d.get("text", "")))
    return ok(await fill(req, f, w, str(d.get("context", ""))) if not w["about"] else w)


async def fill(req, f, w, context=""):
    try:
        x = await cards.fill(req.app["http"], w["text"], f["native"], f["target"], context, store.prefs("user", req["user"]["id"]).get("guess"))
    except (RuntimeError, OSError, asyncio.TimeoutError) as e:
        return store.tell(f, w["id"], dict(ipa=cards.ipa(w["text"], f["target"]))) | dict(trouble=str(e) or "Карточка не заполнилась")
    t = x.pop("text")
    if t and store.norm(t) != w["key"] and not store.one("select 1 from word where folder=? and key=?", f["id"], store.norm(t)):
        store.put("update word set text=?, key=? where id=?", t, store.norm(t), w["id"])
    return store.tell(f, w["id"], x)


def card(req) -> tuple[dict, dict]:
    f = pair(req); return f, store.word(f, int(req.match_info["id"]))


@R.get(r"/api/words/{id:\d+}")
async def word(req):
    """Карточка со всеми разами, когда слово или фраза звучали вслух."""
    f, w = card(req); return ok(w | dict(history=[dict(turn=t, score=s, **x) for t, s, x in await run(store.said, f, w["text"], w["about"].get("forms", ()))]))


@R.post(r"/api/words/{id:\d+}")
async def word_edit(req):
    f, w = card(req); d = await req.json()
    if "know" in d:
        return ok(store.answer(f, w["id"], int(d["know"])))
    if "fill" in d:
        return ok(await fill(req, f, w))
    if "picture" in d:
        p = d["picture"]; return ok(store.tell(f, w["id"], dict(image=await cards.keep(req.app["http"], p) if p else None)))
    return ok(store.tell(f, w["id"], {k: str(d[k])[:300] for k in ("translation", "example", "example_translation", "note", "picture_query") if k in d}))


@R.delete(r"/api/words/{id:\d+}")
async def word_drop(req):
    f, w = card(req); store.drop_word(f, w["id"]); return ok()


@R.get("/api/said")
async def said(req):
    """Все разы, когда звучало любое слово или фраза, даже если их нет в словарике."""
    return ok([dict(turn=t, score=s, **x) for t, s, x in await run(store.said, pair(req), req.query.get("text", "")[:200])])


@R.get(r"/api/words/{id:\d+}/pictures")
async def pictures(req):
    f, w = card(req); q = req.query.get("q") or w["about"].get("picture") or w["text"]
    return ok(query=q, found=await cards.pictures(req.app["http"], q, w["text"], f["target"], "" if "q" in req.query else w["about"].get("noun", "")))


@R.post(r"/api/words/{id:\d+}/upload")
async def upload(req):
    """Своя картинка с телефона или компьютера: страница присылает её уже уменьшенной."""
    f, w = card(req); b = await req.read(); kind = "jpeg" if b[:3] == b"\xff\xd8\xff" else "png" if b[:8] == b"\x89PNG\r\n\x1a\n" else "webp" if b[8:12] == b"WEBP" else None
    if not kind or len(b) > 4 << 20:
        raise store.Refused("Нужна картинка JPEG, PNG или WebP до 4 МБ")
    return ok(store.tell(f, w["id"], dict(image=cards.save(b, kind))))


@R.get(r"/api/picture/{file:[0-9a-f]{24}\.(jpg|png|webp)}")
async def picture(req):
    p = store.HOME / "pictures" / req.match_info["file"]
    if not p.exists():
        raise FileNotFoundError(p)
    return web.FileResponse(p, headers={"Cache-Control": "private, max-age=31536000, immutable"})


@R.get(r"/api/voice/{turn:\d+}")
async def voice(req):
    """Запись реплики целиком или кусок: ?from=1.2&to=1.9."""
    p = store.path(pair(req), int(req.match_info["turn"]))
    def cut():
        x, sr = sf.read(str(p), dtype="float32"); a, b = (float(req.query.get(k, d)) for k, d in (("from", 0), ("to", len(x) / sr))); b_ = io.BytesIO()
        y = x[int(max(0, a) * sr):int(b * sr)]; sf.write(b_, y if len(y) else np.zeros(160, np.float32), sr, format="WAV", subtype="PCM_16"); return b_.getvalue()
    return web.Response(body=await run(cut), content_type="audio/wav")


@R.get("/api/stats")
async def stats(req):
    f = pair(req); L = coach.lang(f["target"]); d = await run(store.stats, f, int(req.query.get("days", 0)))
    for s in d["sounds"]:
        s["tip"] = coach.TIPS[f["target"]].get(s["want"], ""); s["want"], s["heard"] = L.LETTER.get(s["want"], s["want"]), "нет" if s["heard"] == "∅" else L.LETTER.get(s["heard"], s["heard"])
    return ok(d)


# ---------- тренировка звуков ----------
@R.get("/api/today")
async def today(req):
    return ok(await run(drills.today, pair(req)))


@R.get("/api/drill")
async def drill_board(req):
    return ok(clean=drills.CLEAN, sounds=await run(drills.board, pair(req)))


@R.get("/api/drill/{id}")
async def drill(req):
    return ok(await run(drills.details, pair(req), req.match_info["id"], req.query.get("word", "")[:60]))


@R.post("/api/drill/{id}/ear")
async def drill_ear(req):
    """«На слух»: угадал ли, какое из двух слов прозвучало."""
    f = pair(req); d = await req.json()
    if req.match_info["id"] not in drills.book(f["target"]):
        raise FileNotFoundError(req.match_info["id"])
    store.hear(f, req.match_info["id"], bool(d["right"])); return ok()


@R.get("/api/then")
async def then(req):
    return ok(await run(drills.then, pair(req)))


# ---------- журнал ----------
@R.get("/api/journal")
async def journal(req):
    return ok(await run(store.talks, pair(req)))


@R.delete("/api/journal")
async def journal_clear(req):
    await run(store.delete, pair(req), None); return ok()


@R.get("/api/journal/{talk}")
async def journal_read(req):
    return ok(await run(store.read, pair(req), req.match_info["talk"]))


@R.delete("/api/journal/{talk}")
async def journal_drop(req):
    await run(store.delete, pair(req), req.match_info["talk"]); return ok()


@R.get("/api/export")
async def export(req):
    """Свои беседы, тренировки и карточки одним текстом; ?talk= — одна беседа открытой папки."""
    t = req.query.get("talk", ""); return ok(await run(diary.export, req["user"]["id"], pair(req) if t else None, t, req.query.get("tz", "")))


@R.post(r"/api/mark/{turn:\d+}")
async def mark(req):
    d = await req.json(); store.mark(pair(req), int(req.match_info["turn"]), str(d["mark"]), str(d.get("word") or ""), bool(d.get("on", True))); return ok()


# ---------- модели и указания ----------
@R.get("/api/sellers")
async def sellers(req):
    s, m = req.query.get("stage"), req.query.get("model", "")
    if s not in models.TOKENS or not re.fullmatch(r"[\w.~-]+/[\w.:-]+", m):
        raise store.Refused("У этой модели поставщика не выбирают")
    return ok(await run(models.sellers, s, m))


@R.get("/api/market")
async def market(_):
    """Все текстовые модели OpenRouter с ценой часа — чтобы взять любую, а не только из нашего списка."""
    return ok([dict(id=k, name=n, hour=round(models.hour("talk", i, o, c), 4)) for k, (n, i, o, c) in (await run(models._market)).items() if o > 0 and ":" not in k and k[0] != "~"])


@R.get("/api/agents")
async def agents(req):
    """Настоящие указания, с которыми сейчас работают модели, — прямо из кода, а не пересказ."""
    f = pair(req); p = store.prefs("folder", f["id"]); u = store.prefs("user", req["user"]["id"]); les = coach.Lesson(f["target"], f["native"], p.get("own", "")); v = models.voice(f["target"], p.get("voice"))
    talk = les.messages("…", p.get("level", "A2"), v[2:], note=" ")[0]["content"]; scene = coach.Lesson(f["target"], f["native"]).messages("…", p.get("level", "A2"), v[2:], "cafe", " ")[0]["content"]
    return ok(talk=dict(model=models.pick("talk", u.get("talk")), prompt=talk, moves=coach.MOVES, round=coach.ROUND, short=coach.SHORT, scene=scene, own=p.get("own", ""), memory=80), guess=dict(model=models.pick("guess", u.get("guess")), prompt=lexicon.ASK.format(t="…", s=lexicon.SAMPLES[f["target"]]), wait=lexicon.WAIT),
              commands=dict(model=commands.MODEL, prompt=commands.ASK.format(t="…"), names=list(commands.KEYS)), cards=dict(model=models.pick("guess", u.get("guess")), prompt=cards.FILL.format(what=coach.SPEAK[f["target"]][3], own=coach.SPEAK[f["native"]][3], t="…", ctx="", art="", tr="…")),
              second=dict(model=speech.SECOND, prompt=speech.JUDGE.format(l=coach.SPEAK[f["target"]][1], t="…")),
              rules=dict(pick=[dict(name=n, from_=t) for n, t in zip(coach.PICKS, coach.PICK)], open=coach.OPEN[f["target"]], good=coach.GOOD[f["target"]], tips={coach.lang(f["target"]).LETTER.get(k, k): t for k, t in coach.TIPS[f["target"]].items()}))


@web.middleware
async def door(req, handler):
    """Кто пришёл и чьи ключи тратим. На сайте без входа открыта только страница."""
    if not req.path.startswith("/api/"):
        return await handler(req)
    u = store.who(req.cookies.get(COOKIE)) if store.SITE else store.owner(); req["user"] = u
    if not u and req.path not in OPEN:
        raise web.HTTPUnauthorized(text="Нужно войти")
    if u and req.query.get("me", str(u["id"])) != str(u["id"]):
        raise web.HTTPUnauthorized(text="В этом браузере вошёл другой человек — войди снова")
    keys, lent, host = store.purse(u) if u else ({}, frozenset(), "")
    api.wallet.set(keys); api.lent.set(lent); api.host.set(host)
    if u and store.SITE:
        api.tally.set(lambda usd, payer=u["payer"] if lent else u["id"], who=u["id"]: store.spend(payer, who, usd))
    try:
        return await handler(req)
    except store.Refused as e:
        raise web.HTTPBadRequest(text=str(e))
    except FileNotFoundError:
        raise web.HTTPNotFound(text="Такого здесь нет")
    except (json.JSONDecodeError, KeyError, ValueError, TypeError) as e:
        if req.method == "GET":
            raise
        traceback.print_exception(e); raise web.HTTPBadRequest(text="Запрос не разобрать")


assert set(coach.SPEAK) == set(LANGS) and set(NATIVE) <= set(LANGS)
