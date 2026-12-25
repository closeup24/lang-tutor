"""OpenRouter: распознавание, озвучка, репетитор. Один ключ из .env, цена каждого запроса копится в spent."""
import asyncio
import base64
import json
import os
import threading

import httpx

from . import ROOT

URL = "https://openrouter.ai/api/v1"
STT = "microsoft/mai-transcribe-2.5"
spent = {"usd": 0.0, "calls": 0}
_lock = threading.Lock()


def env(name: str) -> str | None:
    """Ключ из среды или из lang-tutor/.env."""
    if os.environ.get(name):
        return os.environ[name]
    f = ROOT / ".env"
    for l in open(f, encoding="utf8") if f.exists() else ():
        if l.startswith(name + "="):
            return l.split("=", 1)[1].strip().strip("\"'") or None


def key() -> str:
    if k := env("OPENROUTER_API_KEY"):
        return k
    raise RuntimeError("Нет OPENROUTER_API_KEY в lang-tutor/.env")


NETWORK = "network"                                  # вместо ключа: его добавит сама сеть (облачная сессия, Network secrets), заголовок не шлём


def auth(name: str, value: str) -> dict:
    return {} if value.endswith(NETWORK) else {name: value}


def headers():
    return auth("Authorization", "Bearer " + key()) | {"Content-Type": "application/json"}


def count(usage: dict | None):
    with _lock:
        spent["usd"] += float((usage or {}).get("cost") or 0); spent["calls"] += 1


_c = httpx.Client(timeout=90, http2=False, limits=httpx.Limits(max_connections=40))


def post(path: str, body: dict, tries: int = 3) -> httpx.Response:
    for k in range(tries):
        r = _c.post(URL + path, headers=headers(), json=body)
        if r.status_code not in (408, 429, 500, 502, 503, 504) or k == tries - 1:
            break
    if r.status_code != 200:
        raise RuntimeError(f"{path} {body.get('model')}: {r.status_code} {r.text[:300]}")
    return r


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


def chat(model: str, messages: list, **kw) -> dict:
    d = post("/chat/completions", {"model": model, "messages": messages, "usage": {"include": True}, **kw}).json(); count(d.get("usage"))
    return d


async def reply(http, models: list[str], messages: list, wait: float = 4):
    """Ответ собеседника по кусочкам. Модель молчит дольше wait секунд, ответила пустотой или ошибкой — сразу спрашиваем следующую."""
    said, err = False, None
    for m in models:
        try:
            async with asyncio.timeout(wait) as limit, http.stream("POST", URL + "/chat/completions", headers=headers(), json={"model": m, "messages": messages, "stream": True, "reasoning": {"effort": "low"}, "max_tokens": 700, "usage": {"include": True}, "provider": {"sort": "latency"}}) as g:
                if g.status_code != 200:
                    raise RuntimeError(f"{g.status_code} {(await g.aread())[:200]}")
                async for l in g.aiter_lines():
                    if not l.startswith("data: {"):
                        continue
                    d = json.loads(l[6:])
                    if d.get("usage"):
                        count(d["usage"])
                    if d.get("error"):
                        raise RuntimeError(str(d["error"])[:200])
                    if x := (d["choices"][0]["delta"].get("content") or "") if d.get("choices") else "":
                        limit.reschedule(None); said = said or bool(x.strip())
                        yield x
        except (RuntimeError, TimeoutError, httpx.HTTPError) as e:
            err = e
        if said:                                      # начатый ответ другой моделью не продолжаем
            return
    raise RuntimeError(f"Собеседник не ответил: {err or 'пустой ответ'}")
