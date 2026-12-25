"""Распознавание и голос Microsoft: напрямую через Azure, если в .env есть его ключ, иначе через OpenRouter. Модели одни и те же."""
import base64
import json
from xml.sax.saxutils import escape

from . import api, audio

LOCALE = {"ru": "ru-RU", "cs": "cs-CZ"}
PRICE = {"microsoft/mai-voice-2.1-flash": 15e-6, "microsoft/mai-voice-2.1": 22e-6, "elevenlabs/eleven-v4-turbo": 40e-6}      # $ за знак, OpenRouter, 26.12.2026: сам он цену озвучки в ответе не сообщает
AZURE_SCORES = {"ru"}                                # языки, где Azure умеет оценивать произношение (чешского нет, 25.12.2026)


def azure():
    """(ключ, регион) или None."""
    k, r = api.env("AZURE_SPEECH_KEY"), api.env("AZURE_SPEECH_REGION")
    return (k, r) if k and r else None


def route() -> str:
    return "Azure" if azure() else "OpenRouter"


async def transcribe(http, wav, code: str) -> str:
    b = audio.wav_bytes(wav)
    if az := azure():
        d = {"locales": [code], "enhancedMode": {"enabled": True, "model": "MAI-Transcribe-2.5"}}
        r = await http.post(f"https://{az[1]}.api.cognitive.microsoft.com/speechtotext/transcriptions:transcribe?api-version=2025-10-15", headers={"Ocp-Apim-Subscription-Key": az[0]},
                            files={"audio": ("a.wav", b, "audio/wav"), "definition": (None, json.dumps(d), "application/json")})
        if r.status_code != 200:
            raise RuntimeError(f"Azure, распознавание: {r.status_code} {r.text[:200]}")
        return " ".join(x["text"] for x in r.json().get("combinedPhrases", [])).strip()
    r = await http.post(api.URL + "/audio/transcriptions", headers=api.headers(), json={"model": api.STT, "language": code, "input_audio": {"data": base64.b64encode(b).decode(), "format": "wav"}})
    if r.status_code != 200:
        raise RuntimeError(f"Распознавание: {r.status_code} {r.text[:200]}")
    d = r.json(); api.count(d.get("usage"))
    return d["text"].strip()


async def speak(http, text: str, model: str, voice: str):
    """Озвучка потоком: (частота, кусок PCM 16 бит)."""
    az = azure() if model.startswith("microsoft/") else None
    if az:
        loc = voice[:5]
        q = dict(url=f"https://{az[1]}.tts.speech.microsoft.com/cognitiveservices/v1", headers={"Ocp-Apim-Subscription-Key": az[0], "Content-Type": "application/ssml+xml", "X-Microsoft-OutputFormat": "raw-24khz-16bit-mono-pcm", "User-Agent": "lang-tutor"},
                 content=f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{loc}"><voice name="{voice}">{escape(text)}</voice></speak>'.encode())
    else:
        q = dict(url=api.URL + "/audio/speech", headers=api.headers(), json={"model": model, "voice": voice, "input": text, "response_format": "pcm"})
    async with http.stream("POST", **q) as r:
        if r.status_code != 200:
            raise RuntimeError(f"Озвучка: {r.status_code} {(await r.aread())[:200]}")
        api.count({"cost": len(text) * PRICE.get(model, 0)})
        ct = r.headers.get("content-type", ""); sr = int(ct.split("rate=")[1].split(";")[0]) if "rate=" in ct else 24000; rest = b""
        async for c in r.aiter_bytes(9600):
            c = rest + c; n = len(c) // 2 * 2; rest = c[n:]
            if n:
                yield sr, c[:n]


async def azure_score(http, wav, text: str, code: str) -> dict:
    """Оценка произношения Azure: баллы слов и звуков. Для русского звуки приходят без названий, ударения он не судит."""
    az = azure()
    if not az or code not in AZURE_SCORES:
        raise RuntimeError("Нет ключа Azure" if not az else "Azure не оценивает произношение на этом языке")
    p = base64.b64encode(json.dumps({"ReferenceText": text, "GradingSystem": "HundredMark", "Granularity": "Phoneme", "Dimension": "Comprehensive"}).encode()).decode()
    r = await http.post(f"https://{az[1]}.stt.speech.microsoft.com/speech/recognition/conversation/cognitiveservices/v1", params={"language": LOCALE[code], "format": "detailed"},
                        headers={"Ocp-Apim-Subscription-Key": az[0], "Content-Type": "audio/wav; codecs=audio/pcm; samplerate=16000", "Accept": "application/json", "Pronunciation-Assessment": p}, content=audio.wav_bytes(wav))
    if r.status_code != 200:
        raise RuntimeError(f"Azure, произношение: {r.status_code} {r.text[:200]}")
    return r.json()
