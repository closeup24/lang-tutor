"""Чужие оценки моделей с Artificial Analysis: ум собеседников, живость голосов (Elo слепых сравнений), ошибки распознавания → data/scores.json.

python -m tutor.scores          скачать оценки (нужен бесплатный ключ ARTIFICIAL_ANALYSIS_API_KEY) и показать, что подходит нам по цене и качеству
Страница показывает эти числа только с подписью источника. В Git файл не кладём: данные чужие.
"""
import json
import os
import sys
import time
from pathlib import Path

from . import DATA, api

URL, FILE = "https://artificialanalysis.ai/api/v2", Path(os.environ.get("LT_HOME") or DATA) / "scores.json"
KINDS = dict(talk="language/models/free", voice="media/text-to-speech/models/free", stt="media/speech-to-text/models/free")
key = lambda s: s.lower().split(",")[0].replace(".", "-").replace("_", "-").removesuffix("-provider-voice")


def fetch() -> dict:
    k = api.env("ARTIFICIAL_ANALYSIS_API_KEY"); out = {}
    for kind, p in KINDS.items():
        n = pages = 1; out[kind] = {}
        while n <= pages:
            r = api._c.get(f"{URL}/{p}", params={"page": n} if kind == "talk" else {}, headers=api.auth("x-api-key", k) if k else {})
            if r.status_code != 200:
                raise RuntimeError(f"Artificial Analysis: {'нужен ключ ARTIFICIAL_ANALYSIS_API_KEY (artificialanalysis.ai → Account → API)' if r.status_code in (401, 403) else f'сбой {r.status_code}'}")
            d = r.json(); pages = (d.get("pagination") or {}).get("total_pages", 1); n += 1
            for x in d["data"]:
                v = x["evaluations"].get("artificial_analysis_intelligence_index") if kind == "talk" else x.get("elo") if kind == "voice" else next((x[c] for c in x if "wer" in c.lower() and isinstance(x[c], (int, float))), None)
                if v is not None:
                    c = x.get("pricing") or {}; out[kind][key(x.get("slug") or x["name"].replace(" ", "-"))] = dict(name=x["name"], score=v, usd=[c.get("price_1m_input_tokens"), c.get("price_1m_output_tokens")] if kind == "talk" else None)
    return out


def find(d: dict, kind: str, model: str) -> dict | None:
    """Наша модель в их списке. Собеседника спрашиваем с малым раздумьем, поэтому берём оценку «low», если она есть."""
    k = key(model.split("/")[-1]); z = d.get(kind, {})
    for q in (k + "-low", k, k.replace("mai-voice", "microsoft-mai-voice"), k.removesuffix("-1214")):
        if q in z:
            return z[q]
    return None


def load() -> dict:
    """{модель: оценка} для страницы и дата; нет файла — пусто."""
    if not FILE.exists():
        return {}
    from . import models
    d = json.loads(FILE.read_text(encoding="utf8")); out = {"at": d["at"]}
    for stage, ms in models.STAGES.items():
        for m in ms:
            if x := find(d, "talk" if stage == "guess" else stage, m):
                out[m] = x["score"]
    return out


def update() -> dict:
    """Скачать и записать; возвращает, сколько чего нашлось."""
    d = fetch(); n = {k: len(v) for k, v in d.items()}; FILE.parent.mkdir(exist_ok=True)
    FILE.write_text(json.dumps(d | {"at": time.strftime("%Y-%m-%d")}, ensure_ascii=False), encoding="utf8"); return n


if __name__ == "__main__":
    from . import models
    try:
        update()
    except RuntimeError as e:
        sys.exit(str(e))
    d = json.loads(FILE.read_text(encoding="utf8"))
    market = {key(m.split("/")[-1]): (m, i, o, c) for m, (_, i, o, c) in models._market().items()}; ours = set(models.TALK)
    print("Собеседники, лучше которых за эти деньги нет (цена — час разговора на OpenRouter):"); top = 0
    rows = sorted(((models.hour("talk", i, o, c), x["score"], m) for k, x in d["talk"].items() if k in market for m, i, o, c in [market[k]] if o), key=lambda r: (r[0], -r[1]))
    for h, sc, m in rows:
        if sc > top:
            top = sc; print(f"  ${h:6.3f}  ум {sc:4.0f}  {m}{'  ← уже в списке' if m in ours else ''}")
    speech = {x["id"]: x for x in api.get("/models", output_modalities="speech")["data"]}; print("Голоса с оценкой живости, которые есть на OpenRouter:")
    for m, x in sorted(speech.items(), key=lambda q: -((find(d, "voice", q[0]) or {}).get("score") or 0)):
        if s := find(d, "voice", m):
            p = x["pricing"]; print(f"  {s['score']:.0f}  ${float(p['prompt']) * 1e6:g}/млн  {m}{'  ← уже в списке' if m in models.VOICE else ''}")
    print("Данные: Artificial Analysis, https://artificialanalysis.ai")
