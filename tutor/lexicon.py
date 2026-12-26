"""Что ученик имел в виду. Распознавание пишет дословно: «Мишка бежит домой», «купила сапку» — и сравнивать произношение не с чем.

Быстрая модель предлагает нужное слово, а правила пропускают замену, только если оно есть в словаре и почти то же самое.
"""
import collections
import re
import unicodedata
from functools import lru_cache

from . import MODELS, api, lang, models

missed = collections.Counter()                       # сколько раз догадки не было: экзамен по этому видит, что числа недействительны
LIMIT = 900                                          # сколько токенов на размышления и ответ
WAIT = 2.2                                           # дольше разговор не держим: останется дословный текст
# фразы для чтения вслух: в них есть все трудные звуки языка
PHRASES = {"ru": ["Он звонит мне каждый день.", "Мышка бежит домой, а кошка спит.", "Жук сидит на большом жёлтом листе.", "Цапля стоит в холодной воде.", "Моя мать купила новую щётку.", "Город большой, но красивый.", "Включи, пожалуйста, свет в коридоре.",
                  "Мы забыли договор дома на столе.", "Хлеб и молоко лежат в холодильнике.", "Рыба сегодня очень свежая."],
           "cs": ["Dobrý den, jak se máte?", "Mám rád černou kávu.", "Bydlím v Praze už dva roky.", "Chtěl bych si koupit jízdenku do Brna.", "Řeka je hluboká a studená.", "Tři sta třicet tři stříbrných stříkaček.",
                  "Děti jsou venku na hřišti.", "Můj byt je malý, ale chci být doma.", "Prosím vás, kde je nejbližší nádraží?", "Včera jsme byli na dlouhé procházce."],
           "uk": ["Добрий день, як твої справи?", "Їжак п'є джерельну воду.", "У мене вдома живе рудий кіт.", "Ґудзик загубився під столом.", "Завтра ми поїдемо до Києва.", "Цього року рано випав сніг.", "Щастя — це коли тебе розуміють.", "Мені подобається дзвін дощу.", "Хлопець сміється і грає на гітарі.", "Чи можна мені каву без цукру?"],
           "en": ["I think the weather is getting better.", "She sells seashells by the seashore.", "Would you like a cup of coffee?", "The third Thursday of this month.", "We live in a very warm village.", "He has worked here for three years.", "This is my brother's old bicycle.", "Can I sit in this seat?", "It was a comfortable hotel near the beach.", "What a beautiful photograph!"],
           "es": ["Buenos días, ¿cómo estás?", "El perro de mi hermano corre rápido.", "Quiero una taza de café con leche.", "Hace mucho calor en la ciudad.", "¿Dónde está la estación de tren?", "Mañana vamos a la montaña.", "La niña tiene un pájaro rojo.", "Me gusta el jamón con queso.", "Hoy llueve y hace viento.", "Este año viajamos a México."]}
SAMPLES = {"ru": "«открой тверь» (дверь), «болит шивот» (живот), «идёт сильный дочь» (дождь), «налей мне сог» (сок), «поставь на пор» (пол)",
           "uk": "«відчини твері» (двері), «болить жевіт» (живіт), «налий мені зоку» (соку), «іде сильний тощ» (дощ), «поклав на стіл голку» (гілку)",
           "en": "«I sink so» (think), «close the door, it's called» (cold), «I live at seven» (leave), «a glass of vine» (wine), «he is in the bat» (bed)",
           "es": "«tengo un pero negro» (perro), «quiero una cassa grande» (casa), «hace mucho calo» (calor), «como pan con keso» (queso), «el ano pasado» (año)",
           "cs": "«otevři tveře» (dveře), «mám velký hlat» (hlad), «prší celý ten» (den), «jdu do skoly» (školy), «to je mala ryba» (malá)"}
ASK = """Реплика ученика после распознавания речи: «{t}»
Ученик иногда путает один звук, поэтому в записи может стоять похожее по звучанию слово вместо нужного: {s}.
Если какое-то слово не существует, не согласуется или странно по смыслу, а похожее на него подходит естественно, — замени его. Менять можно один-два звука в слове; других слов, стиля и порядка не трогай. Обычную фразу верни без изменений, даже если можно придумать другую.
Ответь только фразой."""
plain = lambda w: w.lower().replace("ё", "е")


class _Forms:
    """Украинские слова — из словаря ударений: в нём 2,9 млн форм."""
    def __contains__(self, w): return lang("uk").known(w)


@lru_cache
def words(code: str):
    if code == "uk":
        return _Forms()
    import marisa_trie
    f = MODELS / f"{code}_words.txt"
    return marisa_trie.Trie(f.read_text(encoding="utf8").split() if f.exists() else ())      # то же множество слов, но в двадцать раз меньше памяти


def distance(a, b) -> int:
    d = list(range(len(b) + 1))
    for p in a:
        q = d[:]; d[0] += 1
        for j, z in enumerate(b, 1):
            d[j] = min(q[j] + 1, d[j - 1] + 1, q[j - 1] + (p != z))
    return d[-1]


def near(a: str, b: str, code: str = "") -> bool:
    """Отличаются на один-два звука. Безударные «о» и «а» звучат одинаково: «сапока» — это «собака» с одной ошибкой. Английское письмо обманчиво («called» и «cold»), там сравниваем и сами звуки."""
    if code == "en" and distance(*([p.lstrip("ˈ") for _, ps in lang(code).phonemize(w) for p in ps] for w in (a, b))) <= 1:
        return True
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
    why = lambda x, y: "такого слова нет в словаре" if not has(y) else "слова слишком разные: это не один-два звука" if not near(x, y, code) else "меняется только окончание — это грамматика, а не звук" if has(x) and ending(x, y) else ""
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


async def propose(http, text: str, code: str, model: str | None = None, think: bool = True) -> str:
    model = models.pick("guess", model)
    q = {"model": model, "messages": [{"role": "user", "content": ASK.format(t=text, s=SAMPLES[code])}], "max_tokens": LIMIT, "reasoning": {"effort": "low"} if think else models.quiet(model), "usage": {"include": True}, **api.terms(model)}
    r = await http.post(api.URL + "/chat/completions", headers=api.headers(), json=q)
    if r.status_code != 200:
        raise api.failed("Догадка", models.OR, r.status_code, r.text)
    d = r.json(); api.count(d.get("usage"), "догадка")
    return (d["choices"][0]["message"].get("content") or "").strip(" «»\"\n")


async def restore(http, text: str, code: str, wait: float = WAIT, model: str | None = None) -> str:
    """Что ученик имел в виду; не успели узнать — его слова как есть."""
    got = await api.soonest(lambda think: propose(http, text, code, model, think), wait); missed["нет ответа"] += not got
    return accept(text, got or text, code)