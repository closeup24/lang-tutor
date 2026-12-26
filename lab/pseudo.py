"""Бессмысленные слова со случайной долготой (чешский) или ударением (русский): правда известна из написания, а угадать слово нельзя."""
import random, sys
sys.path.insert(0, "lab")
from cases import E, M, VOICES, fetch
C = "b c č d f g h ch j k l m n p r ř s š t v z ž ň ď ť".split()
S, L = list("aeyou"), dict(a="á", e="é", y="ý", o="ó", u="ú")
def czech(n, seed):
    r = random.Random(seed); out = []
    def word():
        k = r.choice((2, 2, 3)); w = ""
        for i in range(k):
            c = r.choice(C); v = r.choices(S, (5, 4, 4, 3, 2))[0]
            if r.random() < .4: v = L[v]
            if c in "ňďť": c, v = {"ň": "n", "ď": "d", "ť": "t"}[c], {"y": "i", "ý": "í", "e": "ě"}.get(v, None) or r.choice("ií")
            elif c in ("c", "č", "ř", "š", "ž", "j", "ch", "h", "k", "g", "r"): v = {"y": "i", "ý": "í"}.get(v, v) if c not in ("ch", "h", "k", "g", "r") else v
            w += c + v
        return w + r.choice(["", "", "", "k", "n", "l", "m", "t", "s"])
    while len(out) < n:
        out.append((" ".join(word() for _ in range(5))).capitalize() + ".")
    return out
SAY = lambda t: "".join("" if c == "+" else c + ("\u0301" if i and t[i - 1] == "+" else "") for i, c in enumerate(t))   # +о → о́: так ударение понимает ElevenLabs
HARD, ONLY = "б в г д з к л м н п р с т ф х".split(), "ж ш ц ч щ".split()
def russian(n, seed):
    r = random.Random(seed); out = []
    def word():
        k = r.choice((1, 2, 2, 3, 3)); st = r.randrange(k); w = ""
        for i in range(k):
            c = r.choice(HARD * 2 + ONLY)
            v = r.choice("аоуы" if c not in "гкх" else "аоу") if c in HARD and r.random() < .55 else r.choice("яёюеи") if c in HARD and c not in "гкх" else r.choice("аоуеи") if c != "ц" else r.choice("аоуы")
            if v == "ё" and i != st: v = r.choice("яеи")
            if i and r.random() < .15: w += r.choice("лмнрсй") if w[-1] in "аоуыяёюеи" else ""
            w += c + ("+" if i == st else "") + v
        return w + r.choice(["", "", "", "к", "н", "л", "м", "т", "с", "нь", "ть", "ль", "рь"])
    while len(out) < n: out.append(" ".join(word() for _ in range(5)).capitalize() + ".")
    return out
def hard_e(n, seed):
    """Ударное «э» после твёрдых: в обычной речи оно редкое, и без этих слов слух «исправлял» бы «нэт» на «нет»."""
    r = random.Random(seed); w = lambda: r.choice(["", "", "ма", "ту", "ко", "лы"]) + r.choice("бвдзлмнпрстф") + "+э" + r.choice("нлрсткмд") + r.choice(["", "", "а", "у"])
    return [" ".join(w() for _ in range(5)).capitalize() + "." for _ in range(n)]
SENT = {"cs": czech, "ru": russian, "э": hard_e}
MF = "microsoft/mai-voice-2.1-flash"
R6 = ["adam", "alice", "jessica", "liam", "matilda", "brian"]
# (кто читает, сколько фраз, зерно, что читает). Голоса обучения, порогов и проверки не пересекаются
PLAN = {"cs": dict(train=[((M, "cs-CZ-Harper:MAI-Voice-2.1"), 170, 99, "cs")], tune=[((MF, "cs-CZ-Grant:MAI-Voice-2.1-Flash"), 80, 77, "cs")], test=[(v, 36, 5, "cs") for v in VOICES["cs"][1:4]]),
        "ru": dict(train=[((E, v), n, s + i, g) for i, v in enumerate(R6) for n, s, g in ((45, 100, "ru"), (14, 400, "э"))],
                   tune=[((E, v), 40, 300 + i, "ru") for i, v in enumerate(["laura", "daniel"])], test=[((E, v), 36, 5, "ru") for v in ("sarah", "george")])}
def items(code, part):
    """[(голос, что сказать синтезатору, текст для правил чтения)]"""
    return [(v, t if g == "cs" else SAY(t), t) for v, n, seed, g in PLAN.get(code, {}).get(part, []) for t in SENT[g](n, seed)]
if __name__ == "__main__":
    for c in sys.argv[1:] or PLAN: fetch([(*v, s) for p in PLAN[c] for v, s, _ in items(c, p)])
