"""Русский: текст → ожидаемые звуки по словам. Ударение ставит silero-stress, остальное — правила чтения.

Ударные и безударные гласные — разные звуки: так сдвиг ударения и «оканье» видны той же проверкой, что и любая другая ошибка.
"""
import re
from functools import lru_cache
from pathlib import Path

from .audio import digits

CODE, NAME, RATE = "ru", "русский", "5–6"
STRESSED = {"а": "ˈa", "э": "ˈɛ", "и": "ˈi", "ы": "ˈɨ", "о": "ˈo", "у": "ˈu"}
WEAK = ["a", "i", "ɨ", "u"]                      # безударные: [ɐ ə], [ɪ], [ɨ], [ʊ]
VOWELS = set(STRESSED.values()) | set(WEAK)
HARD = ["p", "b", "t", "d", "k", "ɡ", "f", "v", "s", "z", "ʂ", "ʐ", "x", "ts", "r", "l", "m", "n"]
SOFT = ["pʲ", "bʲ", "tʲ", "dʲ", "kʲ", "ɡʲ", "fʲ", "vʲ", "sʲ", "zʲ", "ɕ", "tɕ", "xʲ", "rʲ", "lʲ", "mʲ", "nʲ", "j"]
PHONES = list(STRESSED.values()) + WEAK + HARD + SOFT
FOLD, PAIR = {}, {}
VOWEL_LETTERS = "аеёиоуыэюя"
STRESS = True
# Украинское «г» настройка не различает (в обучении его нет) — спрашиваем исходную модель: живую украинскую речь она узнаёт в 99% случаев
ASK = {"ɡ": ("ɣ", "ɣɦʁ", "ɡɢ"), "ɡʲ": ("ɣ", "ɣɦʁ", "ɡɢ")}

_CONS = dict(zip("бвгдзклмнпрстфхцшж", ["b", "v", "ɡ", "d", "z", "k", "l", "m", "n", "p", "r", "s", "t", "f", "x", "ts", "ʂ", "ʐ"])) | {"ч": "tɕ", "щ": "ɕ", "й": "j"}
_VOW = {"а": "а", "я": "а", "о": "о", "ё": "о", "у": "у", "ю": "у", "э": "э", "е": "э", "ы": "ы", "и": "и"}
_IOT = set("яёюе")
_SOFTENS = set("яёюеиь")
_DEV = {"b": "p", "v": "f", "ɡ": "k", "d": "t", "z": "s", "ʐ": "ʂ"}
_DEV |= {a + "ʲ": b + "ʲ" for a, b in _DEV.items() if a != "ʐ"}
_VOI = {b: a for a, b in _DEV.items()}
_VOICED = set(_DEV) - {"v", "vʲ"}                # в озвончения слева не вызывает
_VOICELESS = set(_DEV.values()) | {"x", "xʲ", "ts", "tɕ", "ɕ"}
SOFT_OF = {h: h + "ʲ" for h in HARD if h + "ʲ" in SOFT}
HARD_OF = {b: a for a, b in SOFT_OF.items()}

LETTER = {"ˈa": "а́", "ˈɛ": "э́", "ˈi": "и́", "ˈɨ": "ы́", "ˈo": "о́", "ˈu": "у́", "a": "а", "i": "и", "ɨ": "ы", "u": "у",
          "p": "п", "b": "б", "t": "т", "d": "д", "k": "к", "ɡ": "г", "f": "ф", "v": "в", "s": "с", "z": "з", "ʂ": "ш", "ʐ": "ж", "x": "х", "ts": "ц",
          "r": "р", "l": "л", "m": "м", "n": "н", "ɕ": "щ", "tɕ": "ч", "j": "й", "ɣ": "г украинское"}
LETTER |= {p: LETTER[HARD_OF[p]] + "ь" for p in SOFT if p in HARD_OF}

# Непроизносимое и привычное чтение, правилами не выводится. «^», «$» — края слова
_FIX = """^что што|^чтоб штоб|^ничто ништо|конечно конешно|скучн скушн|нарочно нарошно|яичниц яишниц|солнц сонц|сердц серц|здравствуй здраствуй|здравствуйте здраствуйте|чувств чуств|лестн лесн|стн сн
здн зн|рдц рц|стл сл|легк лехк|лёгк лёхк|мягк мяхк|^бог$ бох|сегодн севодн|пожалуйста пожалуста|помощник помошник|сч щ|зч щ|жч щ|сш ш|зш ш|сж ж|зж ж|ться$ ца|тся$ ца|тц ц|дц ц|тч ч|дч ч""".replace("\n", "|").split("|")


def _rule(a: str, b: str):
    """«конечно конешно» → замена, которая не теряет «+» перед любой из гласных."""
    n, rx = 0, ""
    for c in a:
        if c in "аеёиоуыэюя":
            n += 1; rx += r"(\+?)"
        rx += c
    k, to = 0, ""
    for c in b:
        if c in "аеёиоуыэюя":
            k += 1; to += rf"\g<{k}>"
        to += c
    assert k == n, a
    return re.compile(rx), to


_FIX = [_rule(*x.split()) for x in _FIX]
_HARD_E = set(Path(__file__).with_name("ru_hard_e.txt").read_text(encoding="utf8").split())   # интэрне, кафэ
_GO = re.compile(r"(\+?[ое])г(\+?о(?:ся)?)$")
_NOT_GO = {"много", "немного", "строго", "дорого", "недорого", "убого", "полого", "отлого", "итого"}
_LONE = {"в", "к", "с", "б", "ж"}                 # без гласной: читаются слитно со следующим словом
_PRO = {"не", "ни", "на", "за", "до", "от", "по", "из", "у", "о", "об", "и", "а", "но", "под", "над", "для", "без", "при", "про", "со", "во", "ко", "же", "ли", "бы", "то", "из-за", "из-под"}
_BITS = {"ка", "таки", "либо", "нибудь", "кое", "кой"}
# Служебные слова в живой речи почти безударны — ударение в них не судим
_UNSTRESSED = set("уже или чтобы она они оно его её их ему ей меня мне тебя тебе себя себе если когда перед через между также тоже даже может только ещё хотя пока потом потому поэтому этот эта это эти этого этой этому который которая которые "
                  "которого которой которых где как так там тут вот для надо чего кого всего была было были будет чем они".split())


# Где библиотека ставит ударение не туда и где словари разрешают оба: проверено на 160 словах, в которых ошибаются чаще всего
_SURE = {w.replace("+", ""): w for w in "некрол+ог крас+ивее сверл+ит сверл+ишь щав+ель мастерск+и".split()}
_EITHER = {a.replace("+", ""): [a, b] for a, b in (("+иначе", "ин+аче"), ("одновр+еменно", "одноврем+енно"), ("кулин+ария", "кулинар+ия"), ("тв+орог", "твор+ог"), ("+искристый", "искр+истый"))}


@lru_cache
def _accentor():
    import warnings
    warnings.filterwarnings("ignore")
    from . import accentor
    return accentor()


@lru_cache(maxsize=20000)
def accent(text: str) -> str:
    """Текст → текст с «+» перед ударной гласной и буквой ё. Свои «+» или знак ударения остаются как есть."""
    text = re.sub(r"(\w)\u0301", r"+\1", text)
    if "+" in text:
        return text
    sure = lambda m: (x[0].upper() + x[1:] if m[0][0].isupper() else x) if (x := _SURE.get(m[0].replace("+", "").lower())) else m[0]
    return re.sub(r"[\w+]+", sure, _accentor()(text))


def _both(bare: str) -> list[str]:
    """Слова, которые пишутся одинаково, а читаются по-разному: за́мок и замо́к, все и всё. Библиотека угадывает не всегда — ругать нельзя ни за одно чтение."""
    return _EITHER.get(bare) or _accentor().homosolver.homodict.get(bare.replace("ё", "е"), [])


def yo(text: str) -> list[bool]:
    """Для каждого слова: одинаково ли законны «е» и «ё» под ударением."""
    return [any("+ё" in v for v in _both(low.replace("+", ""))) for _, low, *_ in _parse(text)]


def words_of(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", text)


def _letters(w: str) -> list[str]:
    """Слово с «+» → звуки без уподоблений. w — строчными."""
    bare = w.replace("+", "")
    for m in re.finditer("[бвдзлмнпрстф]е", bare):
        if bare[:m.end() - 1] + "э" + bare[m.end():m.end() + 2] in _HARD_E:
            k = [i for i, c in enumerate(w) if c != "+"][m.end() - 1]
            w = w[:k] + "э" + w[k + 1:]
    if bare not in _NOT_GO and len(bare) > 2:
        w = _GO.sub(r"\1в\2", w)
    for rx, to in _FIX:
        w = rx.sub(to, w)
    out, i, prev = [], 0, ""                      # prev — предыдущая буква
    while i < len(w):
        c = w[i]
        st = c == "+"
        if st:
            i += 1
            c = w[i] if i < len(w) else ""
        if c in _VOW:
            v = _VOW[c]
            after_soft = bool(out) and (out[-1] in SOFT) and prev not in "ьъ" and prev not in _VOW
            if c in _IOT and (not out or prev in _VOW or prev in "ьъ") or c in "ио" and prev == "ь":
                out.append("j"); after_soft = True
            if out and out[-1] in ("ʂ", "ʐ", "ts") and v == "и":
                v = "ы"
            if st:
                out.append(STRESSED[v])
            elif v == "у":
                out.append("u")
            elif v == "ы":
                out.append("ɨ")
            elif v == "и":
                out.append("i")
            elif v == "э":
                out.append("ɨ" if out and out[-1] in HARD else "i")
            else:                                 # безударные о/а: после мягких [ɪ], но в последнем слоге [ə]
                soft = after_soft or bool(out) and out[-1] in ("tɕ", "ɕ")
                out.append("i" if soft and re.search("[аеёиоуыэюя]", w[i + 1:]) else "a")
        elif c in _CONS:
            p = _CONS[c]
            nxt = w[i + 1:].lstrip("+")[:1]
            if nxt and nxt in _SOFTENS and p in SOFT_OF:
                p = SOFT_OF[p]
            if out and out[-1] in (p, HARD_OF.get(p)) and _CONS.get(prev) == _CONS[c]:
                out[-1] = p                       # удвоенная согласная: один звук
            else:
                out.append(p)
        prev = c
        i += 1
    return out


def _assimilate(ph):
    """Звонкость и мягкость на стыках: [[звук, номер слова], …], правит на месте."""
    n = len(ph)
    for j in range(n - 1, -1, -1):
        p, i, lone = ph[j]
        nxt = ph[j + 1] if j + 1 < n else None
        joined = nxt and (nxt[1] == i or lone)
        q = nxt[0] if joined else None
        if p in _DEV and (not joined or q in _VOICELESS):
            ph[j][0] = _DEV[p]
        elif p in _VOI and q in _VOICED:
            ph[j][0] = _VOI[p]
        p = ph[j][0]
        if q in ("tʲ", "dʲ", "nʲ", "sʲ", "zʲ", "ɕ", "tɕ") and p in ("s", "z", "n") and nxt[1] == i and not (p != "n" and q in ("ɕ", "tɕ")):
            ph[j][0] = SOFT_OF[p]                 # степь, бантик, женщина


def finish(ws: list[tuple[str, list[str], bool]]):
    """[(слово, звуки, слитно со следующим)] → то же со стыками, без паузных уподоблений между полными словами."""
    ph = [[p, i, lone and len(ps) == 1] for i, (_, ps, lone) in enumerate(ws) for p in ps]
    _assimilate(ph)
    out = [(w, []) for w, *_ in ws]
    for p, i, _ in ph:
        s = out[i][1]
        if s and p not in VOWELS and s[-1] in (p, HARD_OF.get(p)):
            s[-1] = p                             # отдельный → [дь], а не [д дь]
            continue
        s.append(p)
    return out


def prepare(text: str) -> str:
    return digits(text, "ru")


def _parse(text: str):
    """[(слово, оно же с «+», звуки, слитно ли со следующим)]. Слово без русских букв получает пустой список."""
    acc = accent(prepare(text))
    out = []
    for m in re.finditer(r"[^\W_+]*(?:\+?[^\W_+]+)+(?:['’-](?:\+?[^\W_+]+)+)*", acc):
        raw = m.group(0)
        show = raw.replace("+", "")
        parts = raw.lower().split("-")                # по-прежнему, кто-нибудь: у частиц своего ударения нет
        low = "".join(x.replace("+", "") if len(parts) > 1 and x.replace("+", "") in _PRO | _BITS else x for x in parts).replace("’", "").replace("'", "")
        if not re.search(r"[а-яё]", low):
            out.append((show, low, [], False)); continue
        bare = low.replace("+", "")
        low = {"уже": "уж+е"}.get(bare, low)       # «у́же» почти не встречается, а расстановщик иногда выбирает его
        if bare in _PRO and len(re.findall(r"[аеёиоуыэюя]", bare)) == 1:
            low = bare                            # служебные слова безударны
        out.append((show, low, _letters(low), bare in _LONE))
    return out


def phonemize(text: str) -> list[tuple[str, list[str]]]:
    return finish([(w, ps, lone) for w, _, ps, lone in _parse(text)])


def variants(text: str) -> list[dict[int, list[str]]]:
    """Для каждого слова: то же слово с ударением на каждом слоге, {номер слога: звуки}. Верный вариант — под ключом 0."""
    out = []
    for (_, low, *_), (_, ps) in zip(_parse(text), phonemize(text)):
        at = [i for i, p in enumerate(ps) if p in VOWELS]
        d = {0: ps}
        bare = low.replace("+", "")
        spots = [m.start() for m in re.finditer("[аеёиоуыэюя]", bare)]
        if len(at) > 1 and len(spots) == len(at) and low.count("+") == 1 and bare not in _UNSTRESSED:
            right = [m.start() for m in re.finditer(r"(?<=\+)[аеёиоуыэюя]", low)][0] - 1
            legal = {right, *(v.index("+") for v in _both(bare))}
            for k, s in enumerate(spots):
                if s in legal:
                    continue
                w = bare[:s] + "+" + bare[s:]
                v = [p for p in _letters("".join("е" if c == "ё" and w[i - 1] != "+" else c for i, c in enumerate(w))) if p in VOWELS]
                if len(v) == len(at):
                    q = list(ps)
                    for i, p in zip(at, v):
                        q[i] = p
                    d[k + 1] = q
        out.append(d)
    return out


_WEAK_OF = {"ˈa": {"a", "i"}, "ˈɛ": {"i", "ɨ"}, "ˈi": {"i", "ɨ"}, "ˈɨ": {"ɨ", "i"}, "ˈo": {"a", "i"}, "ˈu": {"u"}}
_VOICING = _DEV | _VOI


def allowed(words, w, i) -> set:
    """Законные варианты произношения, за которые ругать нельзя. «∅» — звук можно пропустить."""
    ps = words[w]
    p, ok, last = ps[i], {ps[i]}, i == len(ps) - 1
    nxt, prev = ps[i + 1] if not last else None, ps[i - 1] if i else None
    vow = [j for j, q in enumerate(ps) if q in VOWELS]
    if p in VOWELS:
        if p in _WEAK_OF:                          # сдвиг ударения судим по слову целиком, а не по одному гласному
            ok |= _WEAK_OF[p]
        else:                                      # безударные: качество плывёт у всех носителей
            ok |= {"a", "i"} if p in "ai" else {"i", "ɨ"} if p == "ɨ" else {"u"}
            ok |= {"ˈa"} if p == "a" else {"ˈi", "ˈɛ"} if p == "i" else {"ˈɨ", "ˈɛ", "a"} if p == "ɨ" else {"ˈu"}
            if p == "i":
                ok.add("ɨ")
            if prev == "j" or last or i == vow[-1]:  # окончания: -ое, -ие, -ая
                ok |= {"a", "i", "ɨ", "∅"}
            if p == "u" and not last and any(ps[j] in _WEAK_OF for j in vow if j < i):
                ok |= {"a", "ɨ", "∅"}              # пожалуйста → пожал[ə]ста, пожалста
            if len(vow) > 2 and i != vow[0] or prev in VOWELS or nxt in VOWELS:
                ok.add("∅")                        # комната → комнта, вообще → ваще
        if len(vow) == 1:                          # односложное слово бывает и ударным, и безударным
            ok |= {q for s, z in _WEAK_OF.items() if p in z for q in [s] if s != "ˈo" or p == "a"}
        if i == 0 and p in ("i", "ˈi"):
            ok |= {"ɨ", "ˈɨ"}                      # в институт → [вы]нститут
        return ok
    if p in _VOICING and (last or len(ps) == 1):   # звонкость на стыке слов зависит от паузы
        ok.add(_VOICING[p])
    if nxt in SOFT and nxt != "j" or nxt is None and len(ps) == 1:  # мягкость перед мягким — по желанию: [з]десь и [зь]десь
        ok |= {SOFT_OF.get(p, p), HARD_OF.get(p, p)} if p not in ("lʲ", "rʲ") else {p}
    if nxt == "j" or p in SOFT_OF and nxt in ("ˈɛ", "ɨ") and ps[i + 1] != "ɨ":  # бизнес: и [нэ], и [не]
        ok |= {SOFT_OF.get(p, p), HARD_OF.get(p, p)}
    if p == "j":
        ok.add("∅") if prev in VOWELS or last else None
    if p in ("t", "tʲ", "d", "dʲ") and nxt in ("ts", "tɕ", "s", "ʂ", "sʲ", "ɕ", "n", "nʲ", "l", "lʲ"):
        ok.add("∅")
    if p == "f" and i == 0 and w == 0 and nxt in ("p", "t", "k", "pʲ", "tʲ", "kʲ"):
        ok |= {"p", "t", "k", "x", "∅"}            # включи: в самом начале речи этот «ф» почти не слышен
    if p in ("s", "z") and nxt in ("ʂ", "ʐ", "tɕ", "ɕ"):
        ok |= {"ʂ", "ʐ", "ɕ", "∅"}
    if p == "tɕ" and nxt in ("n", "ʂ", "nʲ"):
        ok |= {"ʂ"}
    if p == "ʐ" and prev == "ʐ" or p in ("v", "f", "vʲ") and (nxt in ("s", "sʲ", "z") or prev in VOWELS and nxt in VOWELS):
        ok.add("∅")
    return ok
