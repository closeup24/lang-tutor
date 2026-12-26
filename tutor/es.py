"""Испанский (латиноамериканский: z и мягкое c звучат как s). Письмо однозначно — и звуки, и ударение читаем правилами."""
import re

from . import shift
from .audio import digits

CODE, NAME, RATE = "es", "испанский", "6–7"
WEAK = ["a", "e", "i", "o", "u"]
STRESSED = ["ˈ" + v for v in WEAK]
VOWELS = set(WEAK + STRESSED)
CONS = ["p", "b", "t", "d", "k", "ɡ", "f", "s", "x", "tʃ", "m", "n", "ɲ", "l", "ɾ", "r", "ʝ", "w", "j"]
PHONES = STRESSED + WEAK + CONS
FOLD, PAIR, LONG, SHORT, ASK, STRESS = {}, {}, [], [], {}, True
_VOICING = _DEV = {}
LETTER = {"ˈa": "á", "ˈe": "é", "ˈi": "í", "ˈo": "ó", "ˈu": "ú", "k": "c/qu", "ɡ": "g/gu", "b": "b/v", "s": "s/z", "x": "j", "tʃ": "ch", "ɲ": "ñ", "ɾ": "r", "r": "rr", "ʝ": "ll/y", "j": "i (краткое)", "w": "u (краткое)"}
VOWEL_LETTERS = "aeiouáéíóú"
_AC = dict(zip("áéíóú", "aeiou"))
_WEAKWORD = set("el la los las lo un una unos unas de del a al en y e o u que se me te le les nos os si con sin por para su sus mi mis tu tus como cuando donde ni pero muy más es ha he son".split())


def prepare(text: str) -> str:
    return digits(text, "es")


def words_of(text: str) -> list[str]:
    return re.findall(r"[^\W_]+(?:['’-][^\W_]+)*", text)


def _letters(word: str) -> list[str]:
    """Слово → звуки. Ударная гласная помечена."""
    w = re.sub(r"[-'’]", "", word.lower()); w = {"y": "i", "méxico": "méjico", "mexicano": "mejicano", "mexicana": "mejicana", "texas": "tejas"}.get(w, w)
    w = re.sub("^ps", "s", w); w = re.sub(r"([aeo])y$", r"\1Y", w); w = re.sub("uy$", "uY", w); w = re.sub(r"sc(?=[eiéí])", "s", w); w = re.sub("^x", "s", w)
    out, i = [], 0
    while i < len(w):
        c, n, n2 = w[i], w[i + 1:i + 2], w[i + 2:i + 3]; k = 1; soft = n and n in "eiéí"
        if c in "aeiouáéíóú":
            v = _AC.get(c, c); before = w[i - 1:i]; mark = c in _AC
            if c in "iu" and (n and n in "aeoáéóuiíúü" and n != c or before and before in "aeoáéó" and i):
                p = "j" if c == "i" else "w"             # tiene, bueno, seis, auto; h между гласными не мешает
                out.append(p)
            else:
                out.append(("ˈ" if mark else "") + v)
        elif c == "ü": out.append("w")
        elif c == "Y": out.append("j")
        elif c == "y": out.append("ʝ" if n and n in "aeiouáéíóú" else "i")
        elif c == "c" and n == "h": out.append("tʃ"); k = 2
        elif c == "c": out.append("s" if soft else "k")
        elif c == "q": out.append("k"); k = 2 if n == "u" else 1
        elif c == "g" and n == "u" and n2 and n2 in "eiéí": out.append("ɡ"); k = 2
        elif c == "g": out.append("x" if soft else "ɡ")
        elif c == "l" and n == "l": out.append("ʝ"); k = 2
        elif c == "r": out.append("r" if n == "r" or not out or w[i - 1] in "nls" else "ɾ"); k = 2 if n == "r" else 1
        elif c == "x": out += ["k", "s"]
        elif c == "h": out += ["w"] if n == "u" and n2 and n2 in "eéaá" else []; k = 2 if out and out[-1] == "w" and n == "u" and n2 and n2 in "eéaá" else 1
        else: out += {"v": ["b"], "z": ["s"], "j": ["x"], "ñ": ["ɲ"], "w": ["w"], "k": ["k"]}.get(c, [c] if c in "bdfklmnpst" else [])
        i += k
    if not any(p[0] == "ˈ" for p in out) and w not in _WEAKWORD:
        at = [j for j, p in enumerate(out) if p in VOWELS]
        if at:
            j = at[-1] if len(at) == 1 or w[-1] not in "aeiouns" else at[-2]
            out[j] = "ˈ" + out[j]
    return out


def phonemize(text: str) -> list[tuple[str, list[str]]]:
    out = []
    for w in words_of(prepare(text)):
        s = []
        for p in _letters(w):
            if not (s and s[-1] == p and p not in VOWELS):
                s.append(p)
        out.append((w, s))
    return out


def variants(text: str) -> list[dict[int, list[str]]]:
    return [{0: ps} if w.lower().endswith("mente") or sum(p[0] == "ˈ" for p in ps) != 1 else shift(ps, VOWELS) for w, ps in phonemize(text)]


def allowed(words, w, i) -> set:
    ps = words[w]; p, ok, last = ps[i], {ps[i]}, i == len(ps) - 1
    nxt, prev = ps[i + 1] if not last else None, ps[i - 1] if i else None
    if p in VOWELS:
        q = p.lstrip("ˈ"); ok |= {q, "ˈ" + q}
        if q in "iu":
            ok.add({"i": "j", "u": "w"}[q])
        if nxt in VOWELS or prev in VOWELS or last and w + 1 < len(words) and words[w + 1][:1] and words[w + 1][0] in VOWELS:
            ok.add("∅")                                  # la hora: гласные на стыке сливаются
        return ok
    if p in "jw":
        ok |= {"i", "ˈi", "∅"} if p == "j" else {"u", "ˈu", "o", "∅", "ɡ", "b"}
    if p in ("s", "d") and (last or nxt and nxt not in VOWELS) or p in ("b", "ɡ", "k", "p", "t") and nxt and nxt not in VOWELS or p == "d" and prev in VOWELS:
        ok.add("∅")                                      # está, verdad, cansado: звук слабеет или уходит
    if p == "s" and nxt in ("m", "b", "d", "ɡ", "l"):
        ok.add("x")
    if p == "n" and (last or nxt in ("p", "b", "f", "k", "ɡ", "x")):
        ok |= {"m", "ɲ"}
    if p == "m" and last:
        ok.add("n")
    if p == "ʝ":
        ok |= {"j", "dʒ", "i"} & set(PHONES)
    if p == "ɾ" and (last or nxt not in VOWELS):
        ok |= {"r", "∅"} if last else {"r"}
    if p == "x" and last or p in ("k", "p", "t", "b", "d", "ɡ") and nxt and nxt not in VOWELS and nxt not in ("ɾ", "l", "w", "j"):
        ok |= {"k", "ɡ", "p", "b", "t", "d", "x"} & set(PHONES)
    return ok
