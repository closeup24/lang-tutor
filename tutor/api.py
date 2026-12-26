"""OpenRouter: распознавание, озвучка, репетитор. Один ключ из .env, цена каждого запроса копится в spent."""
import asyncio
import atexit
import base64
import contextvars
import json
import os
import re
import sys
import threading
import time
import traceback

import httpx

from . import OUT, ROOT

URL = "https://openrouter.ai/api/v1"
STT = "microsoft/mai-transcribe-2.5"
spent = {"usd": 0.0, "calls": 0, "by": {}}
_lock = threading.Lock()
meter = contextvars.ContextVar("meter", default=None)       # сколько стоил один запрос страницы: {"usd": …}, общий для всех его задач


wallet = contextvars.ContextVar("wallet", default=None)     # ключи того, чей это запрос; на сайте других и не берём
lent = contextvars.ContextVar("lent", default=frozenset())  # какие из них чужие: человек работает за счёт хозяина сайта
host = contextvars.ContextVar("host", default="")           # кто за него платит
tally = contextvars.ContextVar("tally", default=None)       # куда записать расход этого человека


def env(name: str) -> str | None:
    """Ключ этого человека, иначе — из среды или из .env (только на своём компьютере)."""
    own = wallet.get() or {}
    if own.get(name) or os.environ.get("LT_SITE") == "1":
        return own.get(name)
    if os.environ.get(name):
        return os.environ[name]
    f = ROOT / ".env"
    for l in open(f, encoding="utf8") if f.exists() else ():
        if l.startswith(name + "="):
            return l.split("=", 1)[1].strip().strip("\"'") or None


def plain(e: BaseException) -> str:
    """Сбой — словами для ученика. Свои сообщения мы пишем по-русски, их отдаём как есть; остальное — сеть или ошибка в программе: след — в журнал сервера."""
    if re.search("[а-яё]", s := str(e)):
        return s[:400]
    traceback.print_exception(e)
    return "Связь с моделью прервалась. Попробуй ещё раз" if isinstance(e, (httpx.HTTPError, OSError)) else "Сбой внутри программы. Попробуй ещё раз"


def key() -> str:
    if k := env("OPENROUTER_API_KEY"):
        return k
    raise RuntimeError(f"Ключей ещё нет: разговор заработает, когда их добавит {host.get()}" if host.get() else "Нет ключа OpenRouter: добавь его в разделе «Ключи»")


NETWORK = "network"                                  # вместо ключа: его добавит сама сеть (облачная сессия, Network secrets), заголовок не шлём


def auth(name: str, value: str) -> dict:
    return {} if value.endswith(NETWORK) else {name: value}


def headers():
    return auth("Authorization", "Bearer " + key()) | {"Content-Type": "application/json"}


def failed(what: str, who: str | None, status: int, text: str) -> RuntimeError:
    """Отказ сервиса человеческими словами: что случилось и что сделать."""
    if status == 404 and "max price" in text:
        return TooDear(f"{what}: модель подорожала выше потолка, отвечает запасная. Сверь цены: python -m tutor.models")
    from . import models
    if status == 402 and "in_flight" in text:          # денег хватает, но слишком много сразу
        status = 429
    limit = status == 403 and "limit" in text.lower(); router = who == models.OR
    say = {401: "ключ не подошёл", 402: "на счету кончились деньги" + " — пополни: openrouter.ai/settings/credits" * router, 403: ("ключ дошёл до своего предела расходов" + " — подними его: openrouter.ai/settings/keys" * router) if limit else "ключу не хватает прав"}.get(status)
    if say and lent.get() & set(models.NEED.get(who, ())):      # ключ чужой: сам человек тут ничего не исправит
        say = say.split(" — ")[0] + f". Скажи об этом тому, кто платит: {host.get()}"
    return RuntimeError(f"{what}, {who or 'нет ключа'}: {say or ('слишком много запросов, подожди минуту' if status == 429 else f'сбой {status}. {text[:200]}')}")


def count(usage: dict | None, who: str = "прочее"):
    with _lock:
        x = float((usage or {}).get("cost") or 0); spent["usd"] += x; spent["calls"] += 1; spent["by"][who] = spent["by"].get(who, 0) + x
        if (m := meter.get()) is not None:
            m["usd"] += x
    if x and (t := tally.get()):
        t(x)


@atexit.register
def _ledger():
    """Расходы всех запусков: out/spent.jsonl."""
    if spent["usd"]:
        with open(OUT / "spent.jsonl", "a", encoding="utf8") as f:
            f.write(json.dumps(dict(at=time.strftime("%Y-%m-%d %H:%M"), what=" ".join(map(os.path.basename, sys.argv[:3])), usd=round(spent["usd"], 5), calls=spent["calls"]), ensure_ascii=False) + "\n")


_c = httpx.Client(timeout=90, http2=False, limits=httpx.Limits(max_connections=40))


def post(path: str, body: dict, tries: int = 3) -> httpx.Response:
    for k in range(tries):
        r = _c.post(URL + path, headers=headers(), json=body)
        if r.status_code not in (408, 429, 500, 502, 503, 504) or k == tries - 1:
            break
    if r.status_code != 200:
        raise failed(f"{path} {body.get('model')}", "OpenRouter", r.status_code, r.text)
    return r


def get(path: str, **q) -> dict:
    """Открытые сведения OpenRouter (список моделей и цен); ключ не нужен."""
    r = _c.get(URL + path, params=q); r.raise_for_status(); return r.json()


def transcribe(wav: bytes, lang: str | None = "cs", model: str = STT) -> dict:
    b = {"model": model, "response_format": "verbose_json", "timestamp_granularities": ["segment", "word"],
         "input_audio": {"data": base64.b64encode(wav).decode(), "format": "wav"}}
    if lang:
        b["language"] = lang
    d = post("/audio/transcriptions", b).json(); count(d.get("usage"))
    return d


def speak(text: str, model: str, voice: str | None, **kw) -> tuple[bytes, int]:
    """→ (PCM 16 бит, частота)"""
    b = {"model": model, "input": text, "response_format": "pcm", **kw}
    if voice:
        b["voice"] = voice
    r = post("/audio/speech", b); ct = r.headers.get("content-type", ""); count(None)
    return r.content, int(ct.split("rate=")[1].split(";")[0]) if "rate=" in ct else 24000


def terms(name: str) -> dict:
    """Кого и на каких условиях спросить у OpenRouter: обычный тариф, не дороже потолка; поставщик — выбранный («модель@поставщик») или самый быстрый."""
    from . import models
    model, by = models.split(name); cap = models.cap(name)
    return {"model": model, "service_tier": "default", "provider": ({"only": [by]} if by else {"sort": "latency"}) | ({"max_price": {"prompt": round(cap[0] * 1e6, 4), "completion": round(cap[1] * 1e6, 4)}} if cap else {})}


def chat(model: str, messages: list, **kw) -> dict:
    d = post("/chat/completions", {"model": model, "messages": messages, "usage": {"include": True}, **terms(model), **kw}).json(); count(d.get("usage"))
    return d


def cached(model: str, messages: list) -> list:
    """Claude берёт за уже прочитанное вдесятеро меньше, если отметить, где кончается неизменное: указание и прошлые реплики."""
    if not model.startswith("anthropic/"):
        return messages
    mark = {0, max(0, len(messages) - 2)}
    return [m | {"content": [{"type": "text", "text": m["content"], "cache_control": {"type": "ephemeral"}}]} if i in mark else m for i, m in enumerate(messages)]


class TooDear(RuntimeError):
    """Все поставщики модели дороже нашего потолка."""


async def reply(http, models: list[str], messages: list, wait: float = 4, dear=lambda e: None):
    """Ответ собеседника по кусочкам. Модель молчит дольше wait секунд, ответила пустотой или ошибкой — сразу спрашиваем следующую."""
    said, err = False, None
    for m in models:
        try:
            async with asyncio.timeout(wait) as limit, http.stream("POST", URL + "/chat/completions", headers=headers(), json={"model": m, "messages": cached(m, messages), "stream": True, "reasoning": {"effort": "low"}, "max_tokens": 700, "usage": {"include": True}, **terms(m)}) as g:
                if g.status_code != 200:
                    raise failed("Собеседник", "OpenRouter", g.status_code, (await g.aread()).decode(errors="replace"))
                async for l in g.aiter_lines():
                    if not l.startswith("data: {"):
                        continue
                    d = json.loads(l[6:])
                    if d.get("usage"):
                        count(d["usage"], m)
                    if d.get("error"):
                        raise RuntimeError(str(d["error"])[:200])
                    if x := (d["choices"][0]["delta"].get("content") or "") if d.get("choices") else "":
                        limit.reschedule(None); said = said or bool(x.strip())
                        yield x
        except (RuntimeError, TimeoutError, httpx.HTTPError) as e:
            err = e
            if isinstance(e, TooDear):
                dear(e)
        if said:                                      # начатый ответ другой моделью не продолжаем
            return
    raise err if isinstance(err, RuntimeError) else RuntimeError(f"Собеседник не ответил: {'слишком долго молчит' if isinstance(err, TimeoutError) else err or 'пустой ответ'}")


async def soonest(ask, wait: float) -> str:
    """Один вопрос сразу дважды: с размышлением — точнее, без него — за полсекунды.
    Первый ответ в каждом пятом случае опаздывает или обрывается пустым, тогда берём второй. Не успели оба — пустая строка."""
    quick = asyncio.create_task(ask(False)); got = ""
    try:
        got = await asyncio.wait_for(ask(True), wait)
    except Exception:
        pass
    try:
        return got or await asyncio.wait_for(quick, .3)
    except Exception:
        return ""
    finally:
        quick.cancel()
