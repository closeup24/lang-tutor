"""Все модели проекта: из этого списка живут и сервер, и страница. Сверить цены с OpenRouter:   python -m tutor.models

Сила и скорость сюда не пишутся: их кладут в web/quality.json наши проверки (lab/). Не мерили — страница так и скажет.
"""
import sys

from . import api

# Час разговора: сколько в нём реплик, секунд речи ученика и знаков у репетитора (средние наших бесед, lab/dialog.py)
TURNS, HEARD, SAID = 120, 120 * 6, 120 * 115

OR, AZ, EL = "OpenRouter", "Azure", "ElevenLabs"
NEED = {OR: ["OPENROUTER_API_KEY"], AZ: ["AZURE_SPEECH_KEY", "AZURE_SPEECH_REGION"], EL: ["ELEVENLABS_API_KEY"]}
WHERE = {OR: "ключ на openrouter.ai → Keys", AZ: "портал Azure → ресурс Speech → Keys and Endpoint", EL: "elevenlabs.io → Developers → API Keys, право Text to Speech"}


def m(name, usd, note="", by=OR, **k):
    return dict(name=name, usd=usd, note=note, by=by, **k)


# Цена usd: распознавание — $ за секунду звука (у Gemini — за токены); собеседник и догадка — ($ за токен на входе, на выходе); голос — $ за знак
STT = {
    "microsoft/mai-transcribe-2.5": m("MAI Transcribe 2.5", .1 / 3600, "точная в обоих языках и дешевле почти всех", by=(AZ, OR)),
    "elevenlabs/scribe-v3": m("ElevenLabs Scribe v3", .2 / 3600, "проверить не удалось: не хватило денег на счету OpenRouter", by=OR),
    "openai/gpt-transcribe": m("GPT Transcribe", 7.5e-5, "так же точна, но втрое дороже"),
    "google/gemini-3.5-transcribe": m("Gemini 3.5 Transcribe", (2e-6, 1.2e-5), "по-русски чуть точнее, по-чешски слабее"),
    "nvidia/parakeet-tdt-0.6b-v3": m("Parakeet v3", 1.66667e-5, "самая дешёвая; по-русски отличная, в чешском ошибается в каждом девятом слове"),
    "x-ai/grok-stt-2.0": m("Grok STT 2.0", 2.77778e-5, "самая быстрая, по-чешски слабее"),
}
DS = (1.5e-7, 6e-7)                                   # DeepSeek раздают десятки поставщиков: usd — цена самого дешёвого, cap — потолок, цена у самого DeepSeek
TALK = {
    "anthropic/claude-sonnet-5.6": m("Claude Sonnet 5.6", (2e-6, 1e-5), "живее всех в обоих языках"),
    "openai/gpt-6.2-sol": m("GPT-6.2 Sol", (2e-6, 1e-5), "отвечает быстрее, но суше"),
    "google/gemini-3.8-flash": m("Gemini 3.8 Flash", (7.5e-7, 3.75e-6), "ровная середина"),
    "deepseek/deepseek-v4.1-flash-1214": m("DeepSeek V4.1 Flash", (2e-8, 1e-7), "самая быстрая; иногда выдумывает о себе и часто забывает перевод с чешского", cap=DS),
    "openai/gpt-6-luna": m("GPT-6 Luna", (1e-7, 5e-7), "хороша по-русски, по-чешски скучнее"),
    "openai/gpt-6.1-terra": m("GPT-6.1 Terra", (1e-6, 5e-6), "за свою цену слабовата"),
    "google/gemini-3.5-flash-lite": m("Gemini 3.5 Flash Lite", (3e-7, 2.5e-6), "запасная: отвечает, когда выбранная молчит"),
    "anthropic/claude-haiku-5.5": m("Claude Haiku 5.5", (1e-7, 5e-7), "по-чешски ошибается"),
}
GUESS = {
    "deepseek/deepseek-v4.1-flash-1214": m("DeepSeek V4.1 Flash", (2e-8, 1e-7), "угадывает не реже других и почти не портит верных фраз", cap=DS),
    "openai/gpt-6-luna": m("GPT-6 Luna", (1e-7, 5e-7), "угадывает почти так же, но половина ответов опаздывает"),
    "google/gemini-3.5-flash-lite": m("Gemini 3.5 Flash Lite", (3e-7, 2.5e-6), "быстрая и дешёвая, но портит верные чешские слова"),
}
MF, E4, HG = "microsoft/mai-voice-2.1-flash", "elevenlabs/eleven-v4-turbo", "heygen/heygen-voice-1-turbo"
VOICE = {
    MF: m("MAI Voice 2.1 Flash", 1.5e-5, "по-чешски чище всех, слушается темпа", by=(AZ, OR)),
    E4: m("ElevenLabs v4 Turbo", 4e-5, "самый живой голос, начинает раньше всех; дороже втрое", by=(EL, OR)),
    HG: m("HeyGen Voice Turbo", 4e-6, "дешевле всех, по-русски чистая; по-чешски акцент заметнее"),
}
STAGES = dict(stt=STT, guess=GUESS, talk=TALK, voice=VOICE)

# Голоса: код → (модель, имя голоса у поставщика, как репетитора зовут, пол)
VOICES = {
    "ru": {"masha": (MF, "ru-RU-Masha:MAI-Voice-2.1-Flash", "Маша", "ж"), "lev": (MF, "ru-RU-Lev:MAI-Voice-2.1-Flash", "Лев", "м"), "harper": (MF, "ru-RU-Harper:MAI-Voice-2.1-Flash", "Вера", "ж"), "grant": (MF, "ru-RU-Grant:MAI-Voice-2.1-Flash", "Глеб", "м"),
           "sarah": (E4, "sarah", "Саша", "ж"), "george": (E4, "george", "Егор", "м"), "nadine": (HG, "nadine", "Надя", "ж"), "vincent": (HG, "vincent", "Артём", "м")},
    "cs": {"harper": (MF, "cs-CZ-Harper:MAI-Voice-2.1-Flash", "Klára", "ж"), "grant": (MF, "cs-CZ-Grant:MAI-Voice-2.1-Flash", "Tomáš", "м"), "sarah": (E4, "sarah", "Šárka", "ж"), "george": (E4, "george", "Jiří", "м"),
           "nadine": (HG, "nadine", "Naďa", "ж"), "vincent": (HG, "vincent", "Petr", "м")},
}
# Готовые наборы и рекомендация. Распознавание и догадка везде одни: дешевле — заметно хуже, дороже — не лучше
EAR = dict(stt="microsoft/mai-transcribe-2.5", guess="deepseek/deepseek-v4.1-flash-1214")
SETS = dict(cheap=EAR | dict(talk="deepseek/deepseek-v4.1-flash-1214", voice=HG), middle=EAR | dict(talk="anthropic/claude-sonnet-5.6", voice=MF), best=EAR | dict(talk="anthropic/claude-sonnet-5.6", voice=E4))
WHY = dict(cheap="Собеседник отвечает быстрее всех, но беседа проще, а голос суше.", middle="Советуем: самый живой собеседник и чистый голос. Дороже — уже только ради голоса.", best="Тот же собеседник, но самый живой голос. Точнее слышать он от этого не станет.")
BEST = SETS["middle"]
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
            hour = r["usdhour"] * HEARD / 3600 if "usdhour" in r else v["usd"] * HEARD if stage == "stt" else v["usd"] * SAID if stage == "voice" else r["usd1000"] * TURNS / 1000 if "usd1000" in r else None
            out[stage].append(dict(id=k, name=v["name"], note=v["note"], by=by or first, need=None if by else f"нужен {' и '.join(NEED[first])}: {WHERE[first]}", hour=hour, sec=r.get("sec"), score={c: r[c] for c in ("ru", "cs") if c in r}, best=BEST.get(stage) == k))
    return dict(stages=out, voices={c: {k: dict(name=v[2], sex=v[3], model=v[0]) for k, v in d.items()} for c, d in VOICES.items()}, hour=dict(turns=TURNS, heard=HEARD, said=SAID), sets=SETS, why=WHY)


def check():
    """Сверка с OpenRouter: наша цена и цена сегодня. Код выхода 1 — что-то изменилось."""
    now = {x["id"]: x["pricing"] for kind in ("text", "speech", "transcription") for x in api.get("/models", output_modalities=kind)["data"]}; bad = 0
    for stage, ms in STAGES.items():
        for k, v in ms.items():
            p = now.get(k); ours = v["usd"] if isinstance(v["usd"], tuple) else (v["usd"],)
            theirs = p and tuple(float(p[x]) for x in ("prompt", "completion"))[:len(ours)]
            if p and stage == "stt" and theirs[0] > .001:                  # у этой модели цена указана за час, а не за секунду
                theirs = (theirs[0] / 3600,)
            ok = bool(p) and all(abs(a - b) <= .02 * b for a, b in zip(ours, theirs)); bad += not ok
            print("  как было " if ok else "ИЗМЕНИЛОСЬ", f"{stage:6} {k:38}", " / ".join(f"{x:.3g}" for x in ours), "" if ok else f"→ {' / '.join(f'{x:.3g}' for x in theirs) if p else 'модели больше нет'}")
    print("Цены совпадают." if not bad else f"Разошлось: {bad}. Поправь числа в tutor/models.py."); return bad


if __name__ == "__main__":
    sys.exit(bool(check()))
