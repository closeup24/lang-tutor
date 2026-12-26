"""Распознавание и голос. Одну и ту же модель берём у того поставщика, чей ключ есть: напрямую (Azure, ElevenLabs) быстрее, иначе через OpenRouter."""
import base64
import json
from xml.sax.saxutils import escape

import numpy as np

from . import api, audio, models

HEAD, SR = "Ocp-Apim-Subscription-Key", 24000
LOCALE = {"ru": "ru-RU", "cs": "cs-CZ"}
AZURE_SCORES = {"ru"}                                # языки, где Azure умеет оценивать произношение (чешского нет, 25.12.2026)
RATE = {-3: ("-45%", 1.55), -2: ("-35%", 1.33), -1: ("-25%", 1.17), 1: ("+15%", .87), 2: ("+30%", .77)}      # темп речи: для Azure и во сколько раз растянуть остальных
EL_VOICES = {"sarah": "EXAVITQu4vr4xnSDxMaL", "george": "JBFqnCBsd6RMkjVDRZzb"}


def route(model: str, stage: str) -> str | None:
    """У кого берём модель; None — ни одного ключа нет."""
    by = models.STAGES[stage][model]["by"]
    return next((b for b in ((by,) if isinstance(by, str) else by) if all(api.env(k) for k in models.NEED[b])), None)


def azure(service: str) -> tuple[str, dict]:
    return f"https://{api.env('AZURE_SPEECH_REGION')}.{service}", api.auth(HEAD, api.env("AZURE_SPEECH_KEY") or "")


async def transcribe(http, wav, code: str, model: str | None = None) -> str:
    model = models.pick("stt", model); by = route(model, "stt"); b = audio.wav_bytes(wav); sec = len(wav) / 16000
    if by == models.AZ:
        url, h = azure("api.cognitive.microsoft.com/speechtotext/transcriptions:transcribe?api-version=2025-10-15")
        r = await http.post(url, headers=h, files={"audio": ("a.wav", b, "audio/wav"), "definition": (None, json.dumps({"locales": [code], "enhancedMode": {"enabled": True, "model": "MAI-Transcribe-2.5"}}), "application/json")})
    elif by == models.EL:
        r = await http.post("https://api.elevenlabs.io/v1/speech-to-text", headers=api.auth("xi-api-key", api.env("ELEVENLABS_API_KEY")), files={"file": ("a.wav", b, "audio/wav")}, data={"model_id": "scribe_v3", "language_code": code, "tag_audio_events": "false"})
    else:
        r = await http.post(api.URL + "/audio/transcriptions", headers=api.headers(), json={"model": model, "language": code, "input_audio": {"data": base64.b64encode(b).decode(), "format": "wav"}})
    if r.status_code != 200:
        raise RuntimeError(f"Распознавание, {by or 'нет ключа'}: {r.status_code} {r.text[:200]}")
    d = r.json(); api.count(d.get("usage") if by == models.OR else {"cost": sec * models.STT[model]["usd"]})
    return (" ".join(x["text"] for x in d.get("combinedPhrases", [])) if by == models.AZ else d["text"]).strip()


async def speak(http, text: str, model: str, voice: str, rate: int = 0):
    """Озвучка потоком: (частота, кусок PCM 16 бит)."""
    by = route(model, "voice"); pace = RATE.get(rate)
    if by == models.AZ:
        url, h = azure("tts.speech.microsoft.com/cognitiveservices/v1"); t = escape(text)
        q = dict(url=url, headers=h | {"Content-Type": "application/ssml+xml", "X-Microsoft-OutputFormat": "raw-24khz-16bit-mono-pcm", "User-Agent": "lang-tutor"},
                 content=f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{voice[:5]}"><voice name="{voice}">{f"<prosody rate={chr(34)}{pace[0]}{chr(34)}>{t}</prosody>" if pace else t}</voice></speak>'.encode())
    elif by == models.EL:
        q = dict(url=f"https://api.elevenlabs.io/v1/text-to-speech/{EL_VOICES[voice]}/stream", params={"output_format": "pcm_24000"}, headers=api.auth("xi-api-key", api.env("ELEVENLABS_API_KEY")), json={"text": text, "model_id": model.split("/")[1].replace("-", "_")})
    else:
        q = dict(url=api.URL + "/audio/speech", headers=api.headers(), json={"model": model, "voice": voice, "input": text, "response_format": "pcm"})
    async with http.stream("POST", **q) as r:
        if r.status_code != 200:
            raise RuntimeError(f"Голос, {by or 'нет ключа'}: {r.status_code} {(await r.aread())[:200]}")
        api.count({"cost": len(text) * models.VOICE[model]["usd"]})
        ct = r.headers.get("content-type", ""); sr = int(ct.split("rate=")[1].split(";")[0]) if "rate=" in ct else SR; rest = b""
        if pace and by != models.AZ:                  # эти голоса темпа не меняют: дожидаемся предложения и растягиваем сами
            yield sr, stretch(await r.aread(), sr, pace[1]); return
        async for c in r.aiter_bytes(9600):
            c = rest + c; n = len(c) // 2 * 2; rest = c[n:]
            if n:
                yield sr, c[:n]


def stretch(pcm: bytes, sr: int, k: float) -> bytes:
    """Медленнее или быстрее без изменения высоты голоса."""
    import parselmouth
    x = parselmouth.Sound(np.frombuffer(pcm[:len(pcm) // 2 * 2], np.int16) / 32768, sr)
    return (np.clip(parselmouth.praat.call(x, "Lengthen (overlap-add)", 75, 500, k).values[0], -1, 1) * 32767).astype(np.int16).tobytes()


async def azure_score(http, wav, text: str, code: str) -> dict:
    """Оценка произношения Azure: баллы слов и звуков. Для русского звуки приходят без названий, ударения он не судит."""
    if not api.env("AZURE_SPEECH_KEY") or code not in AZURE_SCORES:
        raise RuntimeError("Azure не оценивает произношение на этом языке" if api.env("AZURE_SPEECH_KEY") else "Нет ключа Azure")
    url, h = azure("stt.speech.microsoft.com/speech/recognition/conversation/cognitiveservices/v1")
    p = base64.b64encode(json.dumps({"ReferenceText": text, "GradingSystem": "HundredMark", "Granularity": "Phoneme", "Dimension": "Comprehensive"}).encode()).decode()
    r = await http.post(url, params={"language": LOCALE[code], "format": "detailed"}, headers=h | {"Content-Type": "audio/wav; codecs=audio/pcm; samplerate=16000", "Accept": "application/json", "Pronunciation-Assessment": p}, content=audio.wav_bytes(wav))
    if r.status_code != 200:
        raise RuntimeError(f"Azure, произношение: {r.status_code} {r.text[:200]}")
    return r.json()
