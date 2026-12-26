"""Все модели проекта: из этого списка живут и сервер, и страница. Сверить цены с OpenRouter:   python -m tutor.models

Сила и скорость сюда не пишутся: их кладут в web/quality.json наши проверки (lab/), а чужие оценки — data/scores.json (python -m tutor.scores).
Выбор собеседника и догадки — «модель» или «модель@поставщик»: поставщики и их цены приходят с OpenRouter живьём.
"""
import sys
import time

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
    "elevenlabs/scribe-v3": m("ElevenLabs Scribe v3", .2 / 3600, "в чужих замерах одна из самых точных, у нас ещё не проверена", by=OR),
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
    "moonshotai/kimi-k3.2-flash": m("Kimi K3.2 Flash", (3e-7, 1.2e-6), "умнее всех среди дешёвых в чужих замерах"),
    "mistralai/mistral-5-flash": m("Mistral 5 Flash", (8.4e-8, 2.4e-7), "очень дешёвая, европейская"),
    "anthropic/claude-haiku-5.5": m("Claude Haiku 5.5", (1e-7, 5e-7), "по-чешски ошибается"),
}
GUESS = {
    "deepseek/deepseek-v4.1-flash-1214": m("DeepSeek V4.1 Flash", (2e-8, 1e-7), "угадывает не реже других и почти не портит верных фраз", cap=DS),
    "openai/gpt-6-luna": m("GPT-6 Luna", (1e-7, 5e-7), "угадывает почти так же, но половина ответов опаздывает"),
    "google/gemini-3.5-flash-lite": m("Gemini 3.5 Flash Lite", (3e-7, 2.5e-6), "быстрая и дешёвая, но портит верные чешские слова"),
}
MF, E4, HG, HV, GV = "microsoft/mai-voice-2.1-flash", "elevenlabs/eleven-v4-turbo", "heygen/heygen-voice-1-turbo", "heygen/heygen-voice-1", "google/gemini-3.8-flash-lite-tts"
VOICE = {
    E4: m("ElevenLabs v4 Turbo", 4e-5, "самый живой голос на всех пяти языках; дороже остальных", by=(EL, OR)),
    HV: m("HeyGen Voice", 1.5e-5, "ближе всех к ElevenLabs по живости и втрое дешевле; начинает на полсекунды позже"),
    GV: m("Gemini 3.8 Flash Lite", 1e-5, "живая интонация, слушается настроения фразы"),
    MF: m("MAI Voice 2.1 Flash", 1.5e-5, "чище всех по-чешски и слушается темпа, но звучит ровно; украинского нет", by=(AZ, OR)),
    HG: m("HeyGen Voice Turbo", 4e-6, "дешевле всех; по-чешски акцент заметнее"),
}
STAGES = dict(stt=STT, guess=GUESS, talk=TALK, voice=VOICE)

# Голоса: код → (модель, имя голоса у поставщика, как репетитора зовут, пол)
NAMES = {"ru": ("Саша", "Егор", "Надя", "Артём", "Соня", "Марк"), "uk": ("Олеся", "Андрій", "Надія", "Артем", "Соломія", "Марко"), "cs": ("Šárka", "Jiří", "Naďa", "Petr", "Klára", "Marek"),
         "en": ("Sarah", "George", "Nadine", "Vincent", "Kate", "Mark"), "es": ("Sara", "Jorge", "Nadia", "Vicente", "Carla", "Marcos")}
_MAI = {"ru": (("masha", "ru-RU-Masha", "Маша", "ж"), ("lev", "ru-RU-Lev", "Лев", "м")), "cs": (("harper", "cs-CZ-Harper", "Hana", "ж"), ("grant", "cs-CZ-Grant", "Tomáš", "м")),
        "en": (("olivia", "en-US-Olivia", "Olivia", "ж"), ("ethan", "en-US-Ethan", "Ethan", "м")), "es": (("valeria", "es-MX-Valeria", "Valeria", "ж"), ("alejo", "es-MX-Alejo", "Alejo", "м"))}
VOICES = {c: {k: (md, v, n[i], "мж"[i % 2 == 0]) for i, (k, md, v) in enumerate((("sarah", E4, "sarah"), ("george", E4, "george"), ("nadine1", HV, "nadine"), ("vincent1", HV, "vincent"), ("kore", GV, "Kore"), ("puck", GV, "Puck")))}
          | {k: (MF, v + ":MAI-Voice-2.1-Flash", name, sex) for k, v, name, sex in _MAI.get(c, ())} | {k: (HG, k, n[i], s) for k, i, s in (("nadine", 2, "ж"), ("vincent", 3, "м"))} for c, n in NAMES.items()}
# Готовые наборы и рекомендация. Распознавание и догадка везде одни: дешевле — заметно хуже, дороже — не лучше
EAR = dict(stt="microsoft/mai-transcribe-2.5", guess="deepseek/deepseek-v4.1-flash-1214")
SETS = dict(cheap=EAR | dict(talk="deepseek/deepseek-v4.1-flash-1214", voice=HG), middle=EAR | dict(talk="anthropic/claude-sonnet-5.6", voice=HV), best=EAR | dict(talk="anthropic/claude-sonnet-5.6", voice=E4))
WHY = dict(cheap="Собеседник отвечает быстрее всех, но беседа проще, а голос суше.", middle="Самый живой собеседник и голос, который в нашем замере ближе всех к ElevenLabs.", best="Советуем: живее не звучит никто. Половина цены — голос.")
BEST = SETS["best"]
SPARE = "google/gemini-3.5-flash-lite"                # отвечает, если выбранный собеседник молчит
TOKENS = dict(talk=(3300, 90, .8), guess=(260, 60, 0))  # один запрос: сколько прочитать, сколько ответить, какая доля уже в кеше поставщика


def split(name: str | None) -> tuple[str, str]:
    """«модель@поставщик» → (модель, поставщик или пусто)."""
    a, _, b = (name or "").partition("@"); return a, b


def quiet(m: str) -> dict:
    """Отвечать сразу, без размышлений; Gemini их не выключает — ей самый малый уровень."""
    return {"effort": "minimal"} if "gemini" in m else {"enabled": False}


def pick(stage: str, name: str | None) -> str:
    """Выбранная на странице модель, а если такой нет — рекомендуемая."""
    a, _ = split(name)
    return name if a in STAGES[stage] or stage in TOKENS and a in _market() else BEST[stage]


def voice(code: str, name: str | None) -> tuple:
    v = VOICES[code]
    return v.get(name) or next(iter(v.values()))


_seen: dict[str, tuple] = {}


def _fresh(key: str, make, keep: int):
    """Ответ OpenRouter из памяти, пока не устарел; не ответил — прежний."""
    t, v = _seen.get(key, (0, None))
    if time.time() - t > keep:
        try:
            v = make()
        except Exception:
            v = v if v is not None else {}
        _seen[key] = time.time(), v
    return v


def _market() -> dict:
    """Все текстовые модели OpenRouter: {номер: (название, $ за токен на входе, на выходе, из кеша)}."""
    return _fresh("*", lambda: {d["id"]: (d["name"], float(d["pricing"]["prompt"]), float(d["pricing"]["completion"]), float(d["pricing"].get("input_cache_read") or d["pricing"]["prompt"])) for d in api.get("/models")["data"] if float(d["pricing"]["completion"]) >= 0}, 86400)


def hour(stage: str, i: float, o: float, cache: float | None = None) -> float:
    """Во что обойдётся час разговора у этого поставщика."""
    a, b, c = TOKENS[stage]; c = c if cache is not None else 0
    return TURNS * (a * (1 - c) * i + a * c * (cache or 0) + b * o)


def sellers(stage: str, model: str) -> list[dict]:
    """Кто отдаёт эту модель сегодня: цена, задержка и надёжность за последние полчаса, самый выгодный сверху."""
    def make():
        out = []
        for e in api.get(f"/models/{model}/endpoints")["data"]["endpoints"]:
            p = e["pricing"]; f = float; lat = e.get("latency_last_30m") or {}; thr = e.get("throughput_last_30m") or {}; ch = p.get("input_cache_read")
            out.append(dict(tag=e["tag"], name=e["provider_name"], quant=e.get("quantization"), rush=(e.get("service_tier") or "default") != "default", inp=f(p["prompt"]), out=f(p["completion"]), cache=ch and f(ch), sec=lat.get("p50") and lat["p50"] / 1000, late=lat.get("p90") and lat["p90"] / 1000, speed=thr.get("p50"), up=e.get("uptime_last_1d")))
        return out
    z = [e | dict(hour=hour(stage, e["inp"], e["out"], e["cache"])) for e in _fresh(model, make, 600) or [] if not e["rush"]]
    return sorted(z, key=lambda e: e["hour"])


def cap(name: str) -> tuple | None:
    """Потолок цены запроса ($ за токен на входе и выходе): дороже OpenRouter не отдаст."""
    a, by = split(name); v = TALK.get(a) or GUESS.get(a)
    if by:
        e = next((e for e in sellers("talk", a) if e["tag"] == by), None)
        if e:
            return e["inp"], e["out"]
    return v.get("cap", v["usd"]) if v else _market()[a][1:3] if a in _market() else None


def page(q: dict) -> dict:
    """Для страницы: у каждой модели — сила, скорость и цена часа из замеров, и чего не хватает, чтобы её включить."""
    from . import scores, speech
    out = {}; aa = scores.load()
    for stage, ms in STAGES.items():
        z = q.get("models", {}).get(stage, {}); out[stage] = []
        for k, v in ms.items():
            r = z.get(k, {}); by = speech.route(k, stage); first = v["by"] if isinstance(v["by"], str) else v["by"][0]
            h = r["usdhour"] * HEARD / 3600 if "usdhour" in r else v["usd"] * HEARD if stage == "stt" and not isinstance(v["usd"], tuple) else v["usd"] * SAID if stage == "voice" else r["usd1000"] * TURNS / 1000 if "usd1000" in r else hour(stage, *v["usd"]) if stage in TOKENS else None
            out[stage].append(dict(id=k, name=v["name"], note=v["note"], by=by or first, need=None if by else f"нужен {' и '.join(NEED[first])}: {WHERE[first]}", hour=h, sec=r.get("sec"), score={c: r[c] for c in NAMES if c in r}, alive=r.get("alive"), aa=aa.get(k), best=BEST.get(stage) == k))
    return dict(stages=out, voices={c: {k: dict(name=v[2], sex=v[3], model=v[0]) for k, v in d.items()} for c, d in VOICES.items()}, hour=dict(turns=TURNS, heard=HEARD, said=SAID), sets=SETS, why=WHY, aa=aa.get("at"))


def check():
    """Сверка с OpenRouter: наша цена и цена сегодня. Код выхода 1 — что-то изменилось."""
    now = {x["id"]: x["pricing"] for kind in ("text", "speech", "transcription") for x in api.get("/models", output_modalities=kind)["data"]}; bad = 0
    for stage, ms in STAGES.items():
        for k, v in ms.items():
            p = now.get(k); ours = v["usd"] if isinstance(v["usd"], tuple) else (v["usd"],)
            theirs = p and tuple(float(p[x]) for x in ("prompt", "completion"))[:2 if stage == "voice" else len(ours)]
            if p and stage == "stt" and theirs[0] > .001:                  # у этой модели цена указана за час, а не за секунду
                theirs = (theirs[0] / 3600,)
            if stage == "voice" and p and theirs[-1]:                       # Gemini берёт за токены звука: 25 в секунду, около 15 знаков
                theirs = (theirs[1] * 25 / 15,)
            ok = bool(p) and all(abs(a - b) <= .02 * b for a, b in zip(ours, theirs)); bad += not ok
            print("  как было " if ok else "ИЗМЕНИЛОСЬ", f"{stage:6} {k:38}", " / ".join(f"{x:.3g}" for x in ours), "" if ok else f"→ {' / '.join(f'{x:.3g}' for x in theirs) if p else 'модели больше нет'}")
    print("Цены совпадают." if not bad else f"Разошлось: {bad}. Поправь числа в tutor/models.py."); return bad


if __name__ == "__main__":
    sys.exit(bool(check()))
