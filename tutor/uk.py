"""Украинский: текст → ожидаемые звуки по словам. Письмо почти однозначно, поэтому читаем правилами.

Ударение — из словаря на 2,9 млн форм (models/uk_stress.trie, MIT, пакет ukrainian-word-stress); незнакомое слово и омограф («замок») решает silero-stress.
"""
import re
from functools import lru_cache

from . import MODELS, shift
from .audio import digits

CODE, NAME, RATE = "uk", "украинский", "5–6"
STRESSED = {"а": "ˈa", "е": "ˈɛ", "и": "ˈɪ", "і": "ˈi", "о": "ˈo", "у": "ˈu"}
WEAK = {"а": "a", "е": "ɛ", "и": "ɪ", "і": "i", "о": "o", "у": "u"}
VOWELS = set(STRESSED.values()) | set(WEAK.values())
HARD = ["p", "b", "t", "d", "k", "ɡ", "ɦ", "f", "v", "s", "z", "ʃ", "ʒ", "x", "ts", "dz", "tʃ", "dʒ", "r", "l", "m", "n", "j"]
SOFT = ["tʲ", "dʲ", "sʲ", "zʲ", "tsʲ", "rʲ", "lʲ", "nʲ"]
PHONES = list(STRESSED.values()) + list(WEAK.values()) + HARD + SOFT
FOLD, PAIR, LONG, SHORT, STRESS = {"dzʲ": "zʲ"}, {}, [], [], True
ASK = {"ɦ": ("ɡ", "ɡɢ", "ɦɣhʁx")}                      # «г» вместо «ґ» судит исходная модель: «ґ» в речи носителей почти нет, учиться слою не на чем
SOFT_OF = {h: h + "ʲ" for h in HARD if h + "ʲ" in SOFT} | {"dz": "dzʲ"}
HARD_OF = {b: a for a, b in SOFT_OF.items()}
_CONS = dict(zip("бвгґджзйклмнпрстфхцчш", ["b", "v", "ɦ", "ɡ", "d", "ʒ", "z", "j", "k", "l", "m", "n", "p", "r", "s", "t", "f", "x", "ts", "tʃ", "ʃ"]))
_IOT = {"я": "а", "ю": "у", "є": "е", "ї": "і"}
_DEV = {"b": "p", "d": "t", "dʲ": "tʲ", "ɡ": "k", "ɦ": "x", "z": "s", "zʲ": "sʲ", "ʒ": "ʃ", "dz": "ts", "dʒ": "tʃ"}
_VOI = {b: a for a, b in _DEV.items() if a != "ɦ"}
_VOICED, _VOICELESS = set(_DEV), set(_DEV.values()) | {"tsʲ", "f"}
_VOICING = _DEV | _VOI
LETTER = {v: k + "\u0301" for k, v in STRESSED.items()} | {v: k for k, v in WEAK.items()} | {v: k for k, v in _CONS.items()} | {"dz": "дз", "dʒ": "дж", "dzʲ": "дзь"}
LETTER |= {p: LETTER[HARD_OF[p]] + "ь" for p in SOFT}
VOWEL_LETTERS = "аеєиіїоуюя"
_FIX = [(re.compile(a), b) for a, b in ((r"ться$", "цьця"), (r"т\+?ься", "цьця"), ("щ", "шч"), ("стськ", "ськ"), ("тськ", "цьк"), ("дськ", "дзьк"), ("шся$", "сься"), ("чся$", "цься"), ("жся$", "зься"), ("тч", "чч"), ("тц", "цц"),
                                        ("зж", "жж"), ("зш", "шш"), ("сш", "шш"), ("стн", "сн"), ("здн", "зн"), ("стл", "сл"), (r"легк", "лехк"), ("вогк", "вохк"), (r"([нкд]+[іо]?)гт", r"\1хт"), ("п'ятдесят", "п'ядесят"), ("шістдесят", "шіздесят"))]
_LONE = {"в", "з", "й", "б", "ж"}
_PRO = set("і й та а але на не ні за до від од по із зі у о об під над для без при про через що як це чи би б же ж то бо є ми ви він я ти їх їй нас вас".split())
_FREE = set("також коли вже усе його йому мене тебе себе мені тобі собі була було були може цього того вона воно вони якщо тому якого якому".split())      # служебные: ударение плывёт у самих носителей


@lru_cache
def _accentor():
    import warnings
    warnings.filterwarnings("ignore")
    from . import accentor
    return accentor("ukr")


@lru_cache
def _trie():
    import marisa_trie
    f = MODELS / "uk_stress.trie"; t = marisa_trie.BytesTrie()
    return t.load(str(f)) if f.exists() else {}


@lru_cache(maxsize=50000)
def stresses(word: str) -> tuple[int, ...]:
    """Какие гласные слова бывают ударными (номера букв). Пусто — словарь слова не знает."""
    d, out = _trie(), set()
    for w in (word.lower(), word.title(), word):
        for v in d.get(w) or ():
            out |= {b - 1 for r in v.split(b"\xff") for b in r.split(b"\xfe")[0]}
    return tuple(sorted(out))


def known(word: str) -> bool:
    d = _trie(); return any(w in d for w in (word, word.title()))


# словарь знает у этих слов два ударения, а нейросеть выбирает из них редкое
_USUAL = {w.replace("\u0301", ""): w.index("\u0301") - 1 for w in "до́брий до́бра до́бре до́брі до́брого до́брої до́брій до́бру до́бром до́брим до́брими до́брих за́раз дя́кую дя́куємо робо́та робо́ти робо́ту робо́ті робо́тою коро́ва коро́ви коро́ву".split()}


@lru_cache(maxsize=20000)
def accent(text: str) -> str:
    """Текст → текст с «+» перед ударной гласной; свои знаки ударения остаются как есть."""
    text = re.sub(r"(\w)\u0301", r"+\1", text).replace("’", "'").replace("ʼ", "'")
    out = []
    for w in text.split(" "):
        if "+" not in w and re.search(f"[{VOWEL_LETTERS}]", w.lower()):
            w = re.sub(r"[^\W\d_]+(?:'[^\W\d_]+)*", lambda m: m[0][:k[0]] + "+" + m[0][k[0]:] if len(k := (_USUAL[m[0].lower()],) if m[0].lower() in _USUAL else stresses(m[0])) == 1 else _accentor()(m[0]), w)
        out.append(w)
    return " ".join(out)


def words_of(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:['’ʼ-][^\W_]+)*", text)


def prepare(text: str) -> str:
    return digits(text, "uk")


def _letters(w: str) -> list[str]:
    for rx, to in _FIX:
        w = rx.sub(to, w)
    out, st = [], False
    for i, c in enumerate(w):
        nxt = w[i + 1:].lstrip("+")[:1]
        if c == "+":
            st = True; continue
        if c in "ьяюєі" and out and (s := SOFT_OF.get(out[-1])) and w[i - 1 - st] in _CONS:
            out[-1] = s
        elif c in "яюєї":
            out.append("j")
        v = _IOT.get(c, c)
        if v in WEAK:
            out.append((STRESSED if st else WEAK)[v]); st = False
        elif c in _CONS:
            if c == "д" and nxt in ("ж", "з") and w[i + 1:i + 2] == nxt and not re.match(r"^\+?(ві|пі|на)д", w[:i + 1]):
                out.append("dʒ" if nxt == "ж" else "dz"); continue
            if c in "жз" and out and out[-1] in ("dʒ", "dz") and w[i - 1] == "д":
                continue
            out.append(_CONS[c])
    return out


def _parse(text: str):
    out = []
    for m in re.finditer(r"[^\W_+]*(?:\+?[^\W_+]+)+(?:['-](?:\+?[^\W_+]+)+)*", accent(prepare(text))):
        raw = m.group(0); low = raw.lower().replace("-", ""); bare = low.replace("+", "")
        if low.count("+") > 1:                          # сложное слово: судим по последнему ударению
            k = low.rfind("+"); low = low[:k].replace("+", "") + low[k:]
        if bare in _PRO:
            low = bare
        out.append((raw.replace("+", ""), low, _letters(low) if re.search("[а-яіїєґ]", low) else []))
    return out


def phonemize(text: str) -> list[tuple[str, list[str]]]:
    ws = _parse(text); ph = [[p, i] for i, (_, _, ps) in enumerate(ws) for p in ps]
    for j in range(len(ph) - 2, -1, -1):                 # озвончение и мягкость справа налево; в конце слова звонкие остаются звонкими
        p, i = ph[j]; q, k = ph[j + 1]
        if k != i and ws[i][1] not in _LONE:
            continue
        if q in _VOICED and p in _VOI:
            p = _VOI[p]
        elif q in _VOICELESS and p == "z" and (j == 0 or ph[j - 1][1] != i):
            p = "s"                                      # з цукром, зсипати
        if q in ("tʲ", "dʲ", "sʲ", "zʲ", "tsʲ", "nʲ", "lʲ") and p in ("s", "z", "n", "ts", "t", "d") and k == i:
            p = SOFT_OF[p]
        ph[j][0] = p
    out = [(w, []) for w, *_ in ws]
    for p, i in ph:
        s = out[i][1]
        if s and p not in VOWELS and s[-1] in (p, HARD_OF.get(p)):
            s[-1] = p; continue                          # життя: долгий звук считаем за один
        s.append(p)
    return out


def variants(text: str) -> list[dict[int, list[str]]]:
    """Слово с ударением на каждом слоге; верный вариант — под ключом 0."""
    return [shift(ps, VOWELS) if low.count("+") == 1 and low.replace("+", "") not in _FREE and len(stresses(low.replace("+", ""))) < 2 else {0: ps} for (_, low, _), (_, ps) in zip(_parse(text), phonemize(text))]


def allowed(words, w, i) -> set:
    ps = words[w]; p, ok, last = ps[i], {ps[i]}, i == len(ps) - 1
    nxt, prev = ps[i + 1] if not last else None, ps[i - 1] if i else None
    vow = [q for q in ps if q in VOWELS]
    if p in VOWELS:
        q = p.lstrip("ˈ"); ok |= {q, "ˈ" + q}            # сдвиг ударения судим по слову целиком
        if p[0] != "ˈ" or len(vow) == 1:
            ok |= {"ɛ", "ɪ"} if q in "ɛɪ" else set()      # безударные «е» и «и» сближаются
            ok |= {"ˈɛ", "ˈɪ"} if q in "ɛɪ" and len(vow) == 1 else {"u"} if q == "o" and nxt and (nxt in SOFT or "ˈu" in ps[i + 1:i + 4]) else set()
        if q == "i" and i == 0:
            ok |= {"ɪ", "ˈɪ", "j"}
        if nxt in VOWELS or prev in VOWELS or prev == "j" and last:
            ok.add("∅")
        return ok
    after = nxt if not last else next((x[0] for x in words[w + 1:w + 2] if x), None)
    if p in _VOICING and (len(ps) == 1 or after in _VOICELESS):      # «дуп», «сат» — ошибка: в конце слова звонкий остаётся звонким, у носителей — в 60 случаях из 61
        ok.add(_VOICING[p])
    if p == "l":
        ok.add("v")                                   # беглое «близько» с почти губным «л» — у носителей в каждом шестом
    if nxt in SOFT or nxt == "i" or nxt == "ˈi" or len(ps) == 1:
        ok |= {SOFT_OF.get(p, p), HARD_OF.get(p, p)}
    if p in ("rʲ", "tsʲ") and last:
        ok.add(HARD_OF[p])
    if p == "v":
        ok |= {"u", "f"} if prev is None or prev in VOWELS or last else {"f"} if nxt in _VOICELESS else set()
        if last or nxt not in VOWELS:
            ok.add("∅")
    if p == "j" and (prev in VOWELS or last or prev is None):
        ok |= {"∅", "i"}
    if p in ("t", "tʲ", "d", "dʲ") and nxt and nxt not in VOWELS:
        ok.add("∅")
    if p == "ɦ" and nxt and nxt not in VOWELS:
        ok.add("x")
    if p in ("s", "z", "sʲ", "zʲ") and nxt in ("ʃ", "ʒ", "tʃ", "dʒ"):
        ok |= {"ʃ", "ʒ", "∅"}
    if p == "n" and nxt in ("k", "ɡ", "tʃ", "ʃ"):
        ok.add("nʲ")
    return ok
