"""Что ученик имел в виду. Распознавание пишет дословно: «Мишка бежит домой», «купила сапку» — и сравнивать произношение не с чем.

Быстрая модель предлагает нужное слово, а правила пропускают замену, только если оно есть в словаре и почти то же самое.
"""
import asyncio
import re
from functools import lru_cache

from . import MODELS, api, lang

MODEL = "deepseek/deepseek-v4.1-flash-1214"          # замер — lab/intent.py; вторая модель для несуществующих слов ничего не добавила
WAIT = 1.6                                           # дольше разговор не держим: останется дословный текст
SAMPLES = {"ru": "«открой тверь» (дверь), «болит шивот» (живот), «идёт сильный дочь» (дождь), «налей мне сог» (сок), «поставь на пор» (пол)",
           "cs": "«otevři tveře» (dveře), «mám velký hlat» (hlad), «prší celý ten» (den), «jdu do skoly» (školy), «to je mala ryba» (malá)"}
ASK = """Реплика ученика после распознавания речи: «{t}»
Ученик иногда путает один звук, поэтому в записи может стоять похожее по звучанию слово вместо нужного: {s}.
Если какое-то слово не существует, не согласуется или странно по смыслу, а похожее на него подходит естественно, — замени его. Менять можно один-два звука в слове; других слов, стиля и порядка не трогай. Обычную фразу верни без изменений, даже если можно придумать другую.
Ответь только фразой."""
plain = lambda w: w.lower().replace("ё", "е")


@lru_cache
def words(code: str) -> frozenset:
    f = MODELS / f"{code}_words.txt"
    return frozenset(f.read_text(encoding="utf8").split()) if f.exists() else frozenset()


def distance(a: str, b: str) -> int:
    d = list(range(len(b) + 1))
    for p in a:
        q = d[:]; d[0] += 1
        for j, z in enumerate(b, 1):
            d[j] = min(q[j] + 1, d[j - 1] + 1, q[j - 1] + (p != z))
    return d[-1]


def near(a: str, b: str) -> bool:
    """Отличаются на один-два звука. Безударные «о» и «а» звучат одинаково: «сапока» — это «собака» с одной ошибкой."""
    p, q = (re.sub("э", "е", plain(w).replace("о", "а")) for w in (a, b))
    return distance(p, q) <= (1 if min(len(p), len(q)) < 4 else 2)


def accept(text: str, new: str, code: str) -> str:
    """Берём замену, если слов столько же, а новое слово есть в словаре и почти то же, что записано. Несуществующих слов — сколько угодно,
    существующих — одно: две замены сразу значат, что модель правит грамматику."""
    ws, known = lang(code).words_of, words(code)
    a, b = ws(text), ws(new)
    if len(a) != len(b):
        return text
    ch = [(x, y) for x, y in zip(a, b) if plain(x) != plain(y) and plain(y) in known and near(x, y)]
    real = sum(plain(x) in known for x, _ in ch)
    for x, y in ch:
        if plain(x) not in known or real == 1:
            y = y[0].upper() + y[1:] if x[0].isupper() else y.lower()
            text = re.sub(rf"(?<!\w){re.escape(x)}(?!\w)", y, text, count=1)
    return text


async def restore(http, text: str, code: str, wait: float = WAIT) -> str:
    q = {"model": MODEL, "messages": [{"role": "user", "content": ASK.format(t=text, s=SAMPLES[code])}], "max_tokens": 500, "reasoning": {"effort": "low"}, "usage": {"include": True}, "provider": {"sort": "latency"}}
    try:
        r = await asyncio.wait_for(http.post(api.URL + "/chat/completions", headers=api.headers(), json=q), wait)
        d = r.json(); api.count(d.get("usage"))
        return accept(text, (d["choices"][0]["message"].get("content") or "").strip(" «»\"\n"), code)
    except Exception:                                 # опоздала или не ответила — обойдёмся без догадки
        return text
