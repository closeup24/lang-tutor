import importlib
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS, DATA, OUT = ROOT / "models", ROOT / "data", ROOT / "out"
OUT.mkdir(exist_ok=True)
LANGS = ("ru", "uk", "cs", "en", "es")               # чему учим
NATIVE = ("ru", "uk")                                # на каком языке объясняем и переводим


def lang(code: str):
    """Модуль языка: tutor/ru.py, tutor/cs.py. Общее у них — PHONES, LETTER, VOWELS, phonemize(), allowed()."""
    if code not in LANGS:
        raise ValueError(f"Нет языка {code}")
    return importlib.import_module(f"tutor.{code}")


def accentor(*a):
    """Ударения Silero. При загрузке библиотека оставляет всей программе одно ядро и выключает обучение — возвращаем как было."""
    import torch
    n, g = torch.get_num_threads(), torch.is_grad_enabled()
    from silero_stress import load_accentor
    x = load_accentor(*a); torch.set_num_threads(n); torch.set_grad_enabled(g); return x


def ready() -> tuple[str, ...]:
    """Языки, для которых скачаны обученные слои. LT_LANGS=cs,ru — взять только эти: меньше памяти."""
    only = os.environ.get("LT_LANGS", ",".join(LANGS)).split(",")
    return tuple(c for c in LANGS if c in only and (MODELS / f"{c}_head.pt").exists() and (MODELS / f"{c}_limits.json").exists())


def which(text: str, native: str, target: str) -> str:
    """На каком из двух языков пары сказана реплика. Сомнение — в пользу изучаемого."""
    if native == target:
        return target
    import re
    low = text.lower(); cyr, lat = len(re.findall("[а-яёіїєґ]", low)), len(re.findall("[a-zà-ž]", low))
    if target not in ("ru", "uk"):
        return native if cyr > lat else target
    from .lexicon import words
    own = dict(ru=r"[ыэъё]|\b(?:как|что|это|или|если|мне|они|нет|очень|есть|уже|надо|когда|почему|меня|сказать)\b", uk=r"[іїєґ]|\b(?:як|це|що|та|або|але|чи|вона|вони|воно|дуже|немає|вже|треба|коли|чому|мене|сказати)\b"); a, b = (len(re.findall(own[c], low)) for c in (native, target)); ws = re.findall("[а-яёіїєґ']+", low.replace("’", "'"))
    a += sum(w in words(native) and w not in words(target) for w in ws); b += sum(w in words(target) and w not in words(native) for w in ws)
    return native if a > b else target


def shift(ps: list, vowels) -> dict[int, list]:
    """Языки, где под ударением гласный не меняется: {0: как надо, номер слога: ударение на нём}."""
    at = [i for i, p in enumerate(ps) if p in vowels]; d = {0: ps}
    for k, i in enumerate(at) if len(at) > 1 else ():
        if ps[i][0] != "ˈ":
            q = [p.lstrip("ˈ") for p in ps]; q[i] = "ˈ" + q[i]; d[k + 1] = q
    return d


def spell(ps: list, vowels) -> str:
    """Звуки слова → транскрипция: знак ударения стоит перед слогом, а не перед гласной."""
    s = []; many = sum(q in vowels or q.lstrip("ˈ") in vowels for q in ps) > 1
    for i, p in enumerate(ps):
        if p[0] == "ˈ":
            v = lambda q: q in vowels or "ˈ" + q in vowels
            j = 0 if not any(map(v, ps[:i])) else i if v(ps[i - 1]) else i - 1; p = p[1:]
            if many:
                s.insert(j, "ˈ")
        s.append(p)
    return "".join(s)


def ipa(text: str, code: str) -> str:
    """Транскрипция для карточки."""
    L = lang(code); return " ".join(spell(ps, L.VOWELS) for _, ps in L.phonemize(text) if ps)
