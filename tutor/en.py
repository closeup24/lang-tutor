"""Английский (американский). Как читается слово, говорит словарь CMU из MFA (models/en_say.txt), незнакомое читает eSpeak."""
import re
from functools import lru_cache

from . import MODELS
from .audio import digits

CODE, NAME, RATE = "en", "английский", "4–5"
_V = dict(AA="ɑ", AE="æ", AH="ʌ", AO="ɔ", AW="aʊ", AY="aɪ", EH="ɛ", ER="ɚ", EY="eɪ", IH="ɪ", IY="i", OW="oʊ", OY="ɔɪ", UH="ʊ", UW="u")
_C = dict(B="b", CH="tʃ", D="d", DH="ð", F="f", G="ɡ", HH="h", JH="dʒ", K="k", L="l", M="m", N="n", NG="ŋ", P="p", R="ɹ", S="s", SH="ʃ", T="t", TH="θ", V="v", W="w", Y="j", Z="z", ZH="ʒ")
STRESSED = ["ˈ" + v for v in _V.values()]
WEAK = ["ə" if v == "ʌ" else v for v in _V.values()]
VOWELS = set(STRESSED + WEAK)
PHONES = STRESSED + WEAK + list(_C.values())
FOLD, PAIR, LONG, SHORT, ASK, STRESS = {}, {}, [], [], {}, True
_DEV = {"b": "p", "d": "t", "ɡ": "k", "v": "f", "z": "s", "ʒ": "ʃ", "dʒ": "tʃ", "ð": "θ"}
_VOICING = _DEV | {b: a for a, b in _DEV.items()}
LETTER = {"ɑ": "o (hot)", "æ": "a (cat)", "ʌ": "u (cup)", "ə": "ə", "ɔ": "aw (law)", "aʊ": "ow (now)", "aɪ": "i (my)", "ɛ": "e (bed)", "ɚ": "er (her)", "eɪ": "a (day)", "ɪ": "i (sit)", "i": "ee (see)", "oʊ": "o (go)", "ɔɪ": "oy (boy)", "ʊ": "u (put)", "u": "oo (too)",
          "tʃ": "ch", "ð": "th (this)", "ɡ": "g", "dʒ": "j", "ŋ": "ng", "ɹ": "r", "ʃ": "sh", "θ": "th (think)", "j": "y", "ʒ": "zh (vision)"}
LETTER |= {"ˈ" + k: v for k, v in LETTER.items()}
_WEAKWORD = set("a an the to of and in on at for from with as is are was were be been am i you he she it we they me him her us them my your his its our their that this than can could would should will shall have has had do does did but or if so not no there then just some into it's i'm he's she's that's don't".split())
_ESPEAK = {"ɑː": "ɑ", "ɑ̃": "ɑ", "a": "æ", "ɐ": "ə", "ɔː": "ɔ", "oː": "ɔ", "ɜː": "ɚ", "ɚ": "ɚ", "iː": "i", "uː": "u", "ᵻ": "ɪ", "ɾ": "t", "ʔ": "t", "r": "ɹ", "g": "ɡ", "x": "k", "əl": "ə l", "n̩": "ə n", "ɑːɹ": "ɑ ɹ", "ɔːɹ": "ɔ ɹ", "ɛɹ": "ɛ ɹ", "ɪɹ": "ɪ ɹ", "ʊɹ": "ʊ ɹ", "oːɹ": "ɔ ɹ", "aɪɚ": "aɪ ɚ", "aɪə": "aɪ ə", "iə": "i ə", "oʊ": "oʊ"}


def prepare(text: str) -> str:
    return digits(text, "en").replace("’", "'")


def words_of(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", text)


@lru_cache
def _book() -> dict[str, str]:
    """Слово → его чтения через «|», главное первым. Разбираем при обращении: разобранный целиком словарь занял бы 200 МБ."""
    f = MODELS / "en_say.txt"; d = {}
    for l in open(f, encoding="utf8") if f.exists() else ():
        w, ps = l.rstrip("\n").split("\t"); d[w] = d[w] + "|" + ps if w in d else ps
    return d


def _read(w: str) -> list[list[str]]:
    return [_arpa(ps.split()) for ps in _book()[w].split("|")]


def _arpa(ps) -> list[str]:
    return [_C[p] if p in _C else "ˈ" + _V[p[:2]] if p[2:] == "1" else "ə" if p[:2] == "AH" else _V[p[:2]] for p in ps]


@lru_cache(maxsize=20000)
def says(word: str) -> tuple:
    """Все законные чтения слова, главное первым."""
    w = word.lower().replace("’", "'"); d = _book()
    if w in d:
        return tuple(map(tuple, _read(w)))
    if "-" in w:
        return (tuple(p for x in w.split("-") if x for p in says(x)[0]),)
    if w.endswith("'s") and w[:-2] in d:
        b = _read(w[:-2])[0]; return (tuple(b + (["ə", "z"] if b[-1] in ("s", "z", "ʃ", "ʒ", "tʃ", "dʒ") else ["s"] if b[-1] in _DEV.values() else ["z"])),)
    from .cs import espeak_stress
    out = []
    for p in espeak_stress(w, "en-us").replace("|", " ").split():
        st, q = p[0] == "ˈ", p.lstrip("ˈˌ")
        for n, x in enumerate(_ESPEAK.get(q, q.rstrip("ː")).split()):
            x = "ʌ" if x == "ə" and st else x
            if "ˈ" + x in PHONES or x in PHONES:
                out.append("ˈ" + x if st and "ˈ" + x in PHONES and not n else x if x in PHONES else "ə")
    return (tuple(out),)


def phonemize(text: str) -> list[tuple[str, list[str]]]:
    return [(w, list(says(w)[0])) for w in words_of(prepare(text))]


def variants(text: str) -> list[dict[int, list[str]]]:
    """Ударение на другом слоге: краткое ə там звучит полным гласным. Слова, где словарь знает оба ударения, не судим."""
    out = []
    for w, ps in phonemize(text):
        at = [i for i, p in enumerate(ps) if p in VOWELS]; d = {0: ps}
        spots = {tuple(p[0] == "ˈ" for p in v if p in VOWELS) for v in says(w)}
        if len(at) > 1 and sum(ps[i][0] == "ˈ" for i in at) == 1 and len({v.index(True) for v in spots if True in v}) == 1 and w.lower() not in _WEAKWORD and "-" not in w:
            for k, i in enumerate(at):
                if ps[i][0] != "ˈ":
                    q = [p.lstrip("ˈ") for p in ps]; q = ["ə" if p == "ʌ" else p for p in q]
                    q[i] = "ˈʌ" if q[i] == "ə" else "ˈ" + q[i]; d[k + 1] = q
        out.append(d)
    return out


def allowed(words, w, i) -> set:
    ps = words[w]; p, ok, last = ps[i], {ps[i]}, i == len(ps) - 1
    nxt, prev = ps[i + 1] if not last else None, ps[i - 1] if i else None; vow = [q for q in ps if q in VOWELS]
    for v in _alt()[0].get(tuple(ps), ()):                     # другое чтение из словаря той же длины
        ok.add(v[i])
    if p in VOWELS:
        q = p.lstrip("ˈ"); ok |= {"ˈ" + ("ʌ" if q == "ə" else q), "ə" if q == "ʌ" else q}
        near = {"ɑ": "ɔ", "ɔ": "ɑ oʊ", "ɪ": "ə i", "i": "ɪ", "ə": "ɪ ʊ ɛ i u ɑ ɔ æ ɚ", "ɚ": "ə", "u": "ʊ ə", "ʊ": "ə u", "ɛ": "ə ɪ", "æ": "ə ɛ", "oʊ": "ə ɔ", "eɪ": "ɛ", "aɪ": "ə ɑ", "aʊ": "ɑ"}
        if p[0] != "ˈ":
            ok |= set(near.get(q, "").split())
            if len(vow) > 2 or q == "ə":
                ok.add("∅")                              # family, chocolate, different
        elif len(vow) == 1 and len(ps) < 4:              # служебные короткие слова редуцируются
            ok |= {"ə"} | {x for x in near.get(q, "").split()} if tuple(ps) in _alt()[1] else set()
        if q in ("ɑ", "ɔ"):
            ok |= {"ˈɑ", "ˈɔ", "ɑ", "ɔ"}
        if q in ("ɪ", "i", "ɛ", "eɪ", "æ", "ʊ", "ɔ", "ɑ", "u") and nxt in ("ɹ", "l", "ŋ"):
            ok |= {"ˈ" + x for x in {"ɪ": ["i"], "i": ["ɪ"], "ɛ": ["æ", "eɪ"], "eɪ": ["ɛ"], "æ": ["ɛ", "eɪ"], "ʊ": ["ɔ", "ɚ"], "ɔ": ["oʊ"], "ɑ": [], "u": ["ʊ"]}[q]}
        return ok
    if p in ("t", "d") and (last or nxt and nxt not in VOWELS or prev == "n") or p in ("h", "ð") and i == 0 and tuple(ps) in _alt()[1]:
        ok |= {"∅"}
    if p == "t" and nxt in VOWELS and prev and (prev in VOWELS or prev in ("ɹ", "n", "l")):
        ok.add("d")                                      # water: t между гласными почти «д»
    if p in ("t", "d") and nxt == "ɹ":
        ok |= {"tʃ", "dʒ"}
    if p == "ɹ" and (last or nxt not in VOWELS or prev == "ɚ"):
        ok |= {"∅", "ɚ"}
    if p == "l" and nxt not in VOWELS or p == "j" and nxt in ("u", "ˈu", "ʊ", "ə"):
        ok.add("∅")
    if p in ("ŋ", "n"):
        ok |= {"n", "ŋ"} if p == "ŋ" and last and len(vow) > 1 or nxt in ("k", "ɡ") else {"m"} if p == "n" and nxt in ("p", "b", "m") else set()
    if p == "z" and last or p in ("s", "z") and nxt in ("ʃ", "j"):
        ok |= {"s", "ʃ", "ʒ"} if nxt else {"s"}
    if p == "ð" and tuple(ps) in _alt()[1]:
        ok |= {"d", "θ"} if prev in ("n", "t", "d") else set()
    return ok


@lru_cache
def _alt():
    """(звуки слова → остальные чтения той же длины, звуки служебных слов) — строится один раз по словарю."""
    a, s = {}, set()
    for w, x in _book().items():
        if w not in _WEAKWORD and "|" not in x:
            continue
        vs = _read(w)
        if w in _WEAKWORD:
            s |= set(map(tuple, vs))
        for v in vs:
            if z := [u for u in vs if u != v and len(u) == len(v)]:
                a[tuple(v)] = z
    return a, s
