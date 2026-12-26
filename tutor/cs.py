"""Чешский: текст → ожидаемые звуки по словам, и какие варианты чтения законны.

Чешское письмо почти однозначно, поэтому читаем своими правилами: eSpeak ошибается на стыках (rozhodnutí → «sh»).
Из eSpeak берём одно — твёрдые di/ti/ni в заимствованиях (politika): это словарное знание, правилом его не вывести.
"""
import re
from functools import lru_cache

import espeakng_loader
from phonemizer.backend import EspeakBackend
from phonemizer.backend.espeak.wrapper import EspeakWrapper
from phonemizer.separator import Separator

from .audio import digits

EspeakWrapper.set_library(espeakng_loader.get_library_path())
EspeakWrapper.set_data_path(espeakng_loader.get_data_path())
_SEP = Separator(phone=" ", word="|", syllable="")

CODE, NAME, RATE = "cs", "чешский", "5–6"
SHORT = ["a", "ɛ", "ɪ", "o", "u"]
LONG = ["aː", "ɛː", "iː", "oː", "uː"]
CONS = ["p", "b", "t", "d", "c", "ɟ", "k", "ɡ", "f", "v", "s", "z", "ʃ", "ʒ", "x", "ɦ", "ts", "tʃ", "dʒ", "r", "r̝", "l", "m", "n", "ɲ", "j"]
PHONES = SHORT + LONG + CONS                      # что различает слух
FOLD = {"r̝̊": "r̝", "ŋ": "n", "dz": "ts", "ɣ": "ɦ"}    # что слух не различает — сводим к одному знаку
PAIR = dict(zip(SHORT, LONG)) | dict(zip(LONG, SHORT))
VOWELS = set(SHORT + LONG)
LETTER = {"a": "a", "ɛ": "e", "ɪ": "i/y", "o": "o", "u": "u", "aː": "á", "ɛː": "é", "iː": "í/ý", "oː": "ó", "uː": "ú/ů",
          "c": "ť", "ɟ": "ď", "ɲ": "ň", "ʃ": "š", "ʒ": "ž", "tʃ": "č", "dʒ": "dž", "ts": "c",
          "dz": "dz", "x": "ch", "ɦ": "h", "r̝": "ř", "r̝̊": "ř (глухое)", "ɡ": "g", "ʔ": "твёрдый приступ"}


def prepare(text: str) -> str:
    return digits(text, "cs")


_LET = {"a": "a", "á": "aː", "e": "ɛ", "é": "ɛː", "i": "ɪ", "y": "ɪ", "í": "iː", "ý": "iː", "o": "o", "ó": "oː", "u": "u", "ú": "uː", "ů": "uː",
        "b": "b", "c": "ts", "č": "tʃ", "d": "d", "ď": "ɟ", "f": "f", "g": "ɡ", "h": "ɦ", "j": "j", "k": "k", "l": "l", "m": "m", "n": "n", "ň": "ɲ",
        "p": "p", "r": "r", "ř": "r̝", "s": "s", "š": "ʃ", "t": "t", "ť": "c", "v": "v", "w": "v", "z": "z", "ž": "ʒ", "ö": "ɛ", "ü": "ɪ", "ä": "ɛ"}      # Köln, Müller, Händel чехи читают своими звуками
_SOFT = {"d": "ɟ", "t": "c", "n": "ɲ"}
_DEV = {"b": "p", "d": "t", "ɟ": "c", "ɡ": "k", "v": "f", "z": "s", "ʒ": "ʃ", "ɦ": "x", "dz": "ts", "dʒ": "tʃ", "r̝": "r̝̊"}
_VOI = {v: k for k, v in _DEV.items()}
_VOICED = set(_DEV) - {"v", "r̝"}  # эти озвончают соседа слева; v и ř — нет
_VOICELESS = set(_DEV.values()) - {"r̝̊"}


@lru_cache
def _backend(lang, stress=False):
    return EspeakBackend(lang, with_stress=stress, language_switch="remove-flags", words_mismatch="ignore")


@lru_cache(maxsize=50000)
def espeak(text: str, lang: str = "cs") -> str:
    return _backend(lang).phonemize([text], separator=_SEP, strip=True)[0]


def espeak_stress(text: str, lang: str) -> str:
    return _backend(lang, True).phonemize([text], separator=_SEP, strip=True)[0]


def words_of(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", text)


def _hard(word: str) -> list[bool]:
    """Для каждого di/ti/ni в слове: твёрдое ли оно по словарю eSpeak."""
    seq = [p for p in espeak(word).replace("|", " ").split() if p in ("d", "t", "n", "ɟ", "c", "ɲ", "ɟː", "cː") or p[0] in "iɪ"]
    return [a in "dtn" for a, b in zip(seq, seq[1:]) if b[0] in "iɪ" and a[0] in "dtnɟcɲ"]


@lru_cache(maxsize=50000)
def _letters(word: str) -> tuple[str, ...]:
    w = word.lower().replace("’", "").replace("'", "").replace("-", "")
    hard = _hard(w) if re.search(r"[dtn][ií]", w) else []
    # eSpeak видит и dy/ty/ny (всегда твёрдые) — сопоставляем только если счёт сошёлся
    spots = [m.group(0)[1] in "ií" for m in re.finditer(r"[dtnďťň][iíyý]", w)]
    hard = [h for h, soft in zip(hard, spots) if soft] if len(hard) == len(spots) else []
    out, i, k = [], 0, 0
    while i < len(w):
        two = w[i:i + 2]
        if two == "ch":
            out.append("x"); i += 2; continue
        if two in ("dž", "dz"):
            out.append("dʒ" if two == "dž" else "dz"); i += 2; continue
        if len(two) == 2 and two[0] in "dtn" and two[1] in "ií":
            h = hard[k] if k < len(hard) else False
            k += 1
            out += [two[0] if h else _SOFT[two[0]], _LET[two[1]]]; i += 2; continue
        if len(two) == 2 and two[1] == "ě":
            c = two[0]
            out += [_SOFT[c], "ɛ"] if c in _SOFT else ["m", "ɲ", "ɛ"] if c == "m" else [_LET.get(c, ""), "j", "ɛ"]
            i += 2; continue
        c = w[i]
        out += {"x": ["k", "s"], "q": ["k"], "ě": ["j", "ɛ"]}.get(c, [_LET[c]] if c in _LET else [])
        i += 1
    return tuple(p for p in out if p)


_LONE = {"k", "s", "v", "z"}  # предлоги без гласной: читаются слитно со следующим словом


def phonemize(text: str) -> list[tuple[str, list[str]]]:
    """[(слово, [звуки])] с уподоблением по звонкости внутри слов и через предлоги."""
    ws = words_of(prepare(text))
    ph = [[p, i] for i, w in enumerate(ws) for p in _letters(w)]
    n = len(ph)
    for j in range(n - 1, -1, -1):  # справа налево: звонкость задаёт последний шумный
        p, i = ph[j]
        nxt = ph[j + 1] if j + 1 < n else None
        joined = nxt and (nxt[1] == i or ws[i].lower() in _LONE)
        q = nxt[0] if nxt else None
        if p in _DEV or p in _VOI:
            if not joined:
                obst = q in _VOICED if nxt else False
                ph[j][0] = _VOI.get(p, p) if (obst and p in _VOI and p != "x") else p if (obst and p in _DEV) else _DEV.get(p, p)
            elif q in _VOICELESS or q == "r̝̊":
                ph[j][0] = _DEV.get(p, p)
            elif q in _VOICED and not (p == "s" and q == "ɦ"):
                ph[j][0] = "ɣ" if p == "x" else _VOI.get(p, p)
    for j in range(1, n):  # ř глохнет и после глухого: tři, před
        if ph[j][0] == "r̝" and ph[j - 1][1] == ph[j][1] and ph[j - 1][0] in _VOICELESS:
            ph[j][0] = "r̝̊"
        if ph[j][0] == "ɦ" and ph[j - 1][0] == "s" and ph[j - 1][1] == ph[j][1]:
            ph[j][0] = "x"  # shoda → [sxoda]
    # на стыке звуков одного слова: policie → [ije], většina → [č], dětský → [c], denně → [ň]
    glued = []
    for j, (p, i) in enumerate(ph):
        prev = glued[-1] if glued and glued[-1][1] == i else None
        if prev and prev[0] in ("ɪ", "iː") and p in ("a", "ɛ", "o", "u", "aː", "ɛː", "oː", "uː"):
            glued.append(["j", i])
        elif prev and prev[0] == "t" and p in ("ʃ", "s"):
            prev[0] = "t" + p
            continue
        elif prev and prev[0] == "n" and p == "ɲ":
            prev[0] = "ɲ"
            continue
        glued.append([p, i])
    ph, n = glued, len(glued)
    out = [(w, []) for w in ws]
    for j, (p, i) in enumerate(ph):
        if p == "n" and j + 1 < n and ph[j + 1][0] in ("k", "ɡ") and ph[j + 1][1] == i:
            p = "ŋ"
        seq = out[i][1]
        if seq and seq[-1] == p and p not in ("a", "ɛ", "ɪ", "o", "u"):
            continue  # удвоенные согласные звучат как один звук: vyšší
        seq.append(p)
    return out


_VOICING = _DEV | _VOI
ASK = {}
STRESS = False                                    # ударение не проверяем: у самих носителей первый слог сильнейший лишь в 31% слов


def allowed(words, w, i) -> set:
    """Законные варианты произношения, за которые ругать нельзя. «∅» — звук можно пропустить."""
    ps = words[w]
    p, ok, last = ps[i], {ps[i]}, i == len(ps) - 1
    nxt, prev = ps[i + 1] if not last else None, ps[i - 1] if i else None
    if p in _VOICING and (last or len(ps) == 1):   # звонкость на стыке слов зависит от паузы
        ok.add(_VOICING[p])
    if p == "j" and (nxt and nxt not in VOWELS or prev in VOWELS):
        ok.add("∅")                                # jsem → sem, nejvyšší → nevyšší
    if p in ("n", "ŋ", "ɲ") and nxt in ("k", "ɡ", "c", "ɟ"):
        ok |= {"n", "ɲ"}
    if p in ("k", "ɡ") and nxt == "d" and (i == 0 or p == "ɡ"):
        ok |= {"k", "ɡ"}
    if p in ("t", "d") and nxt in ("ts", "tʃ", "s", "ʃ", "c", "ɟ"):
        ok.add("∅")
    if p in ("x", "ɦ") and prev == "s":
        ok |= {"x", "ɦ"}
    if p in VOWELS and (nxt in VOWELS or prev in VOWELS):
        ok.add("∅")                                # дифтонги и стыки гласных
    return ok | ({PAIR[p]} if p in PAIR else set())  # долготу проверяем отдельно
