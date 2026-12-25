import importlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODELS, DATA, OUT = ROOT / "models", ROOT / "data", ROOT / "out"
OUT.mkdir(exist_ok=True)
LANGS = ("ru", "cs")


def lang(code: str):
    """Модуль языка: tutor/ru.py, tutor/cs.py. Общее у них — PHONES, LETTER, VOWELS, phonemize(), allowed()."""
    if code not in LANGS:
        raise ValueError(f"Нет языка {code}")
    return importlib.import_module(f"tutor.{code}")
