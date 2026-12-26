"""Что ученик имел в виду. Распознавание пишет дословно: «Мишка бежит домой», «купила сапку» — и сравнивать произношение не с чем.

Быстрая модель предлагает нужное слово, а правила пропускают замену, только если оно есть в словаре и почти то же самое.
"""
import asyncio
import collections
import re
import unicodedata
from functools import lru_cache

from . import MODELS, api, lang, models

missed = collections.Counter()                       # сколько раз догадки не было: экзамен по этому видит, что его числам верить нельзя
WAIT = 2.2                                           # дольше разговор не держим: останется дословный текст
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


VERB = set("t m s\u030c l la li te me т м шь л ла ли те".split())     # «mluvit» → «mluvím»


def ending(a: str, b: str) -> bool:
    """Разница только в окончании («s mléko» → «mlékem»): это грамматика, а не звук. Долгота («mala» → «malá») — звук."""
    a, b = (unicodedata.normalize("NFD", plain(w)) for w in (a, b)); a, b = (re.sub("[\u0301\u030a]", "", w) for w in (a, b))
    k = next((i for i, (x, y) in enumerate(zip(a, b)) if x != y), min(len(a), len(b))); x, y = a[k:], b[k:]
    return k > 1 and bool(x and y) and x[-1] != y[-1] and (all(z[0] in "aeiouyаеиоуыэюя" for z in (x, y)) or {x, y} <= VERB)


def explain(text: str, new: str, code: str) -> tuple[str, list]:
    """Предложенная замена → (что оставили, [(было, стало, взяли ли, почему)]). Несуществующих слов меняем сколько угодно, существующих — одно:
    две замены сразу значат, что модель правит грамматику."""
    ws, known = lang(code).words_of, words(code); has = lambda w: plain(w) in known
    a, b = ws(text), ws(new)
    if len(a) != len(b):
        return text, [(text, new, False, "слов стало больше или меньше — это уже другая фраза")] if new else []
    why = lambda x, y: "такого слова нет в словаре" if not has(y) else "слова слишком разные: это не один-два звука" if not near(x, y) else "меняется только окончание — это грамматика, а не звук" if has(x) and ending(x, y) else ""
    ch = [(x, y, why(x, y)) for x, y in zip(a, b) if plain(x) != plain(y)]; real = sum(has(x) and not w for x, _, w in ch); out = []
    for x, y, w in ch:
        w = w or ("два настоящих слова сразу не меняем: похоже на правку грамматики" if has(x) and real > 1 else "")
        out.append((x, y, not w, w or ("такого слова нет, а похожее есть" if not has(x) else "похожее слово подходит по смыслу")))
        if not w:
            y = y[0].upper() + y[1:] if x[0].isupper() else y.lower()
            text = re.sub(rf"(?<!\w){re.escape(x)}(?!\w)", y, text, count=1)
    return text, out


def accept(text: str, new: str, code: str) -> str:
    return explain(text, new, code)[0]


async def propose(http, text: str, code: str, model: str | None = None) -> str:
    q = {"model": models.pick("guess", model), "messages": [{"role": "user", "content": ASK.format(t=text, s=SAMPLES[code])}], "max_tokens": 500, "reasoning": {"effort": "low"}, "usage": {"include": True}, "provider": {"sort": "latency"}, **api.PLAIN}
    r = await http.post(api.URL + "/chat/completions", headers=api.headers(), json=q)
    if r.status_code != 200:
        raise api.failed("Догадка", models.OR, r.status_code, r.text)
    d = r.json(); api.count(d.get("usage"), "догадка")
    return (d["choices"][0]["message"].get("content") or "").strip(" «»\"\n")


async def restore(http, text: str, code: str, wait: float = WAIT, model: str | None = None) -> str:
    try:
        return accept(text, await asyncio.wait_for(propose(http, text, code, model), wait), code)
    except Exception as e:                            # опоздала или не ответила — обойдёмся без догадки
        missed["опоздала" if isinstance(e, TimeoutError) else "сбой"] += 1; return text
