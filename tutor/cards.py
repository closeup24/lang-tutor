"""Карточка слова или фразы: перевод, пример, картинка на выбор. Всё подбирается само, но каждое поле можно поправить."""
import asyncio
import hashlib
import json
import re
from urllib.parse import quote, urlparse

from . import api, coach, ipa, models, store

FILL = """Ученик учит {what} язык, его родной — {own}. Он добавил в словарик: «{t}»{ctx}.
Составь карточку. Ответь строго одним объектом JSON без пояснений:
{{"text": "то же слово или фраза без опечаток: существительное — в именительном падеже{art}, глагол — как сказал ученик; фразу не переделывай",
"translation": "{tr}",
"example": "короткий живой пример на изучаемом языке, до 9 слов, слово в нём стоит так, как его говорят",
"example_translation": "перевод примера на {own}",
"note": "одна мелочь до 12 слов, строго на {own} языке: род, если он не такой, как в родном, управление глагола или ложный друг; о произношении и ударении не пиши; не уверен полностью или сказать нечего — пустая строка",
"forms": ["если это одно слово — другие его формы, которые ученик может сказать: падежи, числа, времена, до 14 штук; для фразы — пустой список"],
"noun": "одно английское слово: что нарисовать, чтобы вспомнить это слово или фразу; предмет или действие, а не понятие",
"picture": "2–4 английских слова для поиска такой фотографии"}}"""


async def fill(http, text: str, native: str, target: str, context: str = "", model: str | None = None) -> dict:
    """Перевод, пример и подсказка для картинки одной дешёвой просьбой к модели."""
    S = coach.SPEAK; m = models.pick("guess", model)
    ask = FILL.format(what=S[target][3], own=S[native][3], t=text, ctx=f", он встретил это в реплике: «{context[:200]}»" if context else "", art=" с артиклем" if target == "es" else "", tr="короткое объяснение значения, до 6 слов" if native == target else f"перевод на {S[native][3]}: одно-два самых ходовых значения")
    r = await http.post(api.URL + "/chat/completions", headers=api.headers(), json={"messages": [{"role": "user", "content": ask}], "max_tokens": 900, "reasoning": models.quiet(m), "response_format": {"type": "json_object"}, "usage": {"include": True}, **api.terms(m)})
    if r.status_code != 200:
        raise api.failed("Карточка", models.OR, r.status_code, r.text)
    d = r.json(); api.count(d.get("usage"), "карточки"); t = d["choices"][0]["message"].get("content") or ""
    try:
        x = json.loads(t[t.index("{"):t.rindex("}") + 1])
    except ValueError:
        raise RuntimeError("Модель ответила не карточкой — попробуй ещё раз или впиши сам")
    out = {k: " ".join(str(x.get(k) or "").split())[:300] for k in ("text", "translation", "example", "example_translation", "note", "picture", "noun")}
    fs = x.get("forms") if isinstance(x.get("forms"), list) else []
    return out | dict(forms=[str(f)[:40] for f in fs[:16] if len(str(f).split()) == 1], ipa=ipa(out["text"] or text, target), same=native == target)


# ---------- картинки: только бесплатные источники; каждая помнит автора и лицензию ----------
AGENT = {"User-Agent": "vocabulary-cards/1.0 (personal study tool)"}
HOSTS = ("upload.wikimedia.org", "api.openverse.org", "cdn.pixabay.com", "pixabay.com", "images.pexels.com", "static.arasaac.org")


async def _json(http, url, **k):
    r = await http.get(url, timeout=8, headers=AGENT | k.pop("headers", {}), **k); r.raise_for_status(); return r.json()


async def _arasaac(http, q, code):
    """Пиктограммы ARASAAC: рисованные, понятные, есть почти для каждого бытового слова."""
    d = await _json(http, f"https://api.arasaac.org/v1/pictograms/{code}/search/{quote(q, safe='')}")
    return [dict(url=f"https://static.arasaac.org/pictograms/{x['_id']}/{x['_id']}_500.png", thumb=f"https://static.arasaac.org/pictograms/{x['_id']}/{x['_id']}_300.png", by="Sergio Palao, ARASAAC", license="CC BY-NC-SA", page=f"https://arasaac.org/pictograms/{code}/{x['_id']}") for x in d if not (x.get("sex") or x.get("violence") or {"obstetrics", "gynecology", "sexuality"} & set(x.get("tags") or []) or any(re.search(r"breast|nipple|naked", k.get("keyword") or "") for k in x.get("keywords", [])))][:6]


async def _pixabay(http, q, _):
    if not (k := api.env("PIXABAY_API_KEY")):
        return []
    d = await _json(http, "https://pixabay.com/api/", params=dict(q=q, per_page=12, safesearch="true", image_type="photo") | ({} if k.endswith(api.NETWORK) else {"key": k}))
    return [dict(url=x["webformatURL"], thumb=x["previewURL"], by=x["user"] + ", Pixabay", license="Pixabay", page=x["pageURL"]) for x in d["hits"]]


async def _pexels(http, q, _):
    if not (k := api.env("PEXELS_API_KEY")):
        return []
    d = await _json(http, "https://api.pexels.com/v1/search", params=dict(query=q, per_page=12), headers=api.auth("Authorization", k))
    return [dict(url=x["src"]["medium"], thumb=x["src"]["small"], by=x["photographer"] + ", Pexels", license="Pexels", page=x["url"]) for x in d["photos"]]


async def _openverse(http, q, _):
    d = await _json(http, "https://api.openverse.org/v1/images/", params=dict(q=q, page_size=12, mature="false"))
    return [dict(url=x["thumbnail"], thumb=x["thumbnail"], by=(x.get("creator") or "автор не указан")[:60], license=f"CC {x['license'].upper()}" if x["license"] not in ("cc0", "pdm") else "без ограничений", page=x["foreign_landing_url"]) for x in d["results"]]


async def _commons(http, q, _):
    d = await _json(http, "https://commons.wikimedia.org/w/api.php", params=dict(action="query", format="json", generator="search", gsrsearch=f"filetype:bitmap {q}", gsrnamespace=6, gsrlimit=12, prop="imageinfo", iiprop="url|extmetadata", iiurlwidth=480))
    out = []
    for x in sorted((d.get("query") or {}).get("pages", {}).values(), key=lambda x: x["index"]):
        i = x["imageinfo"][0]; m = i.get("extmetadata", {}); s = lambda k: re.sub("<[^>]+>", "", m.get(k, {}).get("value", "")).strip()[:60]
        out.append(dict(url=i["thumburl"], thumb=i["thumburl"], by=s("Artist") or "Wikimedia Commons", license=s("LicenseShortName"), page=i["descriptionurl"]))
    return out


async def pictures(http, query: str, text: str, code: str, noun: str = "") -> list[dict]:
    """До 20 картинок из всех источников вперемешку. Не ответил один — обойдёмся остальными."""
    q = " ".join(query.split())[:80] or text; one = text.split()[0] if len(text.split()) == 1 else ""
    jobs = [_pixabay(http, q, code), _pexels(http, q, code), _openverse(http, q, code), _commons(http, q, code), _arasaac(http, noun or q, "en")] + ([_arasaac(http, one, code)] if one and code in ("ru", "cs", "es") else [])
    got = [x for x in await asyncio.gather(*jobs, return_exceptions=True) if isinstance(x, list) and x]; out, seen = [], set()
    for k in range(12):
        for x in got:
            if k < len(x) and x[k]["url"] not in seen:
                seen.add(x[k]["url"]); out.append(x[k])
    return out[:20]


async def keep(http, p: dict) -> dict:
    """Выбранную картинку храним у себя: чужой адрес может пропасть. Качаем только с источников из списка."""
    u = urlparse(p["url"])
    if u.scheme != "https" or u.hostname not in HOSTS:
        raise store.Refused("Картинку можно взять только из найденных")
    async with http.stream("GET", p["url"], headers=AGENT, timeout=15) as r:
        kind = r.headers.get("content-type", "").split(";")[0]; b = b""
        if r.status_code != 200 or kind not in ("image/jpeg", "image/png", "image/webp"):
            raise store.Refused("Источник не отдал картинку — выбери другую")
        async for c in r.aiter_bytes():
            b += c
            if len(b) > 4 << 20:
                raise store.Refused("Картинка слишком большая — выбери другую")
    return save(b, kind.split("/")[1]) | {k: str(p.get(k) or "")[:200] for k in ("by", "license", "page")}


def save(b: bytes, kind: str) -> dict:
    d = store.HOME / "pictures"; d.mkdir(parents=True, exist_ok=True); n = f"{hashlib.sha256(b).hexdigest()[:24]}.{kind.replace('jpeg', 'jpg')}"
    (d / n).write_bytes(b); return dict(file=n)
