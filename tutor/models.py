"""Все модели проекта: из этого списка живут и сервер, и страница. Сверить цены с OpenRouter:   python -m tutor.models

Сила и скорость сюда не пишутся: их кладут в web/quality.json наши проверки (lab/). Не мерили — страница так и скажет.
"""
import json
import sys

from . import ROOT, api

# Час разговора: сколько в нём реплик, секунд речи ученика и знаков у репетитора (средние наших бесед, lab/dialog.py)
TURNS, HEARD, SAID = 120, 120 * 6, 120 * 115

OR, AZ, EL = "OpenRouter", "Azure", "ElevenLabs"
NEED = {OR: ["OPENROUTER_API_KEY"], AZ: ["AZURE_SPEECH_KEY", "AZURE_SPEECH_REGION"], EL: ["ELEVENLABS_API_KEY"]}
WHERE = {OR: "ключ на openrouter.ai → Keys", AZ: "портал Azure → ресурс Speech → Keys and Endpoint", EL: "elevenlabs.io → Developers → API Keys, право Text to Speech"}


def m(name, usd, note="", by=OR, **k):
    return dict(name=name, usd=usd, note=note, by=by, **k)


# Цена usd: распознавание — $ за секунду звука; собеседник и догадка — ($ за токен на входе, на выходе); голос — $ за знак
STT = {
    "microsoft/mai-transcribe-2.5": m("MAI Transcribe 2.5", .1 / 3600, "дешёвая и точная; пишет услышанное, а не то, что ты хотел сказать", by=(AZ, OR)),
}
TALK = {
    "anthropic/claude-sonnet-5.6": m("Claude Sonnet 5.6", (2e-6, 1e-5), "живее всех в обоих языках"),
    "openai/gpt-6.2-sol": m("GPT-6.2 Sol", (2e-6, 1e-5), "отвечает быстрее, но суше"),
    "google/gemini-3.8-flash": m("Gemini 3.8 Flash", (7.5e-7, 3.75e-6), "ровная середина"),
    "deepseek/deepseek-v4.1-flash-1214": m("DeepSeek V4.1 Flash", (2e-8, 1e-7), "самая быстрая; иногда выдумывает о себе"),
    "openai/gpt-6-luna": m("GPT-6 Luna", (1e-7, 5e-7), "хороша по-русски, по-чешски скучнее"),
    "openai/gpt-6.1-terra": m("GPT-6.1 Terra", (1e-6, 5e-6), "за свою цену слабовата"),
    "meta/muse-ember-1.1": m("Muse Ember 1.1", (7e-8, 3.5e-7), "по-чешски лучше, чем по-русски"),
    "google/gemini-3.5-flash-lite": m("Gemini 3.5 Flash Lite", (3e-7, 2.5e-6), "запасная: отвечает, когда выбранная молчит"),
    "anthropic/claude-haiku-5.5": m("Claude Haiku 5.5", (1e-7, 5e-7), "по-чешски ошибается"),
}
GUESS = {
    "deepseek/deepseek-v4.1-flash-1214": m("DeepSeek V4.1 Flash", (2e-8, 1e-7), "почти не портит верных фраз"),
}
MF, E4 = "microsoft/mai-voice-2.1-flash", "elevenlabs/eleven-v4-turbo"
VOICE = {
    MF: m("MAI Voice 2.1 Flash", 1.5e-5, "ударения почти всегда верные, начинает говорить быстро", by=(AZ, OR)),
    E4: m("ElevenLabs v4 Turbo", 4e-5, "самый живой голос, дороже втрое"),
}
STAGES = dict(stt=STT, guess=GUESS, talk=TALK, voice=VOICE)

# Голоса: код → (модель, имя голоса у поставщика, как репетитора зовут, пол)
VOICES = {
    "ru": {"masha": (MF, "ru-RU-Masha:MAI-Voice-2.1-Flash", "Маша", "ж"), "lev": (MF, "ru-RU-Lev:MAI-Voice-2.1-Flash", "Лев", "м"), "harper": (MF, "ru-RU-Harper:MAI-Voice-2.1-Flash", "Вера", "ж"), "grant": (MF, "ru-RU-Grant:MAI-Voice-2.1-Flash", "Глеб", "м"),
           "sarah": (E4, "sarah", "Саша", "ж"), "george": (E4, "george", "Егор", "м")},
    "cs": {"harper": (MF, "cs-CZ-Harper:MAI-Voice-2.1-Flash", "Klára", "ж"), "grant": (MF, "cs-CZ-Grant:MAI-Voice-2.1-Flash", "Tomáš", "м"), "sarah": (E4, "sarah", "Šárka", "ж"), "george": (E4, "george", "Jiří", "м")},
}
BEST = dict(stt="microsoft/mai-transcribe-2.5", guess="deepseek/deepseek-v4.1-flash-1214", talk="anthropic/claude-sonnet-5.6")
SPARE = "google/gemini-3.5-flash-lite"                # отвечает, если выбранный собеседник молчит


def pick(stage: str, name: str | None) -> str:
    """Выбранная на странице модель, а если такой нет — рекомендуемая."""
    return name if name in STAGES[stage] else BEST[stage]


def voice(code: str, name: str | None) -> tuple:
    v = VOICES[code]
    return v.get(name) or next(iter(v.values()))


def page(q: dict) -> dict:
    """Для страницы: у каждой модели — сила, скорость и цена часа из замеров, и чего не хватает, чтобы её включить."""
    from . import speech
    out = {}
    for stage, ms in STAGES.items():
        z = q.get("models", {}).get(stage, {}); out[stage] = []
        for k, v in ms.items():
            r = z.get(k, {}); by = speech.route(k, stage); first = v["by"] if isinstance(v["by"], str) else v["by"][0]
            hour = v["usd"] * HEARD if stage == "stt" else v["usd"] * SAID if stage == "voice" else r["usd1000"] * TURNS / 1000 if "usd1000" in r else None
            out[stage].append(dict(id=k, name=v["name"], note=v["note"], by=by or first, need=None if by else f"нужен {' и '.join(NEED[first])}: {WHERE[first]}", hour=hour, sec=r.get("sec"), score={c: r[c] for c in ("ru", "cs") if c in r}, best=BEST.get(stage) == k))
    return dict(stages=out, voices={c: {k: dict(name=v[2], sex=v[3], model=v[0]) for k, v in d.items()} for c, d in VOICES.items()}, hour=dict(turns=TURNS, heard=HEARD, said=SAID))
