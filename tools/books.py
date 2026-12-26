"""Словари → models/: какие слова есть в языке, как читается английское слово, где ударение в украинском.

uv run python tools/books.py        всё, чего ещё нет (исходники — в data/mfa/, 50 МБ)
Источники: словари Montreal Forced Aligner (CC BY 4.0; английский вырос из CMUdict), ukrainian-word-stress (MIT).
"""
import sys, zipfile
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from fetch import R, get

MFA = "https://github.com/MontrealCorpusTools/mfa-models/releases/download/dictionary-{0}-v3.1.0/{0}.dict"
STRESS = "https://files.pythonhosted.org/packages/ad/b6/3b0d27ddcc452d1c98f74ac8b86fbbb2a4d0e3c591c6a210308602c4cd3f/ukrainian_word_stress-2.1.0-py3-none-any.whl"
WORDS = {"cs": ["czech_mfa"], "ru": ["russian_mfa"], "en": ["english_us_arpa"], "es": ["spanish_latin_america_mfa", "spanish_spain_mfa"]}


def rows(name):
    """Строки словаря: (слово, вероятность чтения, звуки)."""
    for l in open(get(MFA.format(name), f"data/mfa/{name}.dict"), encoding="utf8"):
        w, *p, ps = l.rstrip("\n").split("\t")
        if w[0] not in "<[":
            yield w, float(p[0]) if p else 1.0, ps


def save(name, lines):
    f = R / "models" / name; f.write_text("\n".join(lines) + "\n", encoding="utf8", newline="\n"); print(f"{name}: {len(lines)} строк, {f.stat().st_size / 1e6:.1f} МБ", flush=True)


if __name__ == "__main__":
    for c, names in WORDS.items():
        if not (R / f"models/{c}_words.txt").exists():
            save(f"{c}_words.txt", sorted({w.lower().replace("ё", "е") for n in names for w, _, _ in rows(n)}))
    if not (R / "models/en_say.txt").exists():         # чтения слова: главное первым; редкие (реже одного из десяти) не берём — с ними слух прощал бы лишнее
        d = {}
        for w, p, ps in rows("english_us_arpa"):
            d.setdefault(w.lower(), []).append((-p, ps))
        save("en_say.txt", [f"{w}\t{ps}" for w, z in sorted(d.items()) for i, (p, ps) in enumerate(sorted(z)) if not i or p <= -.1])
    if not (R / "models/uk_stress.trie").exists():
        z = zipfile.ZipFile(get(STRESS, "data/mfa/uws.whl")); (R / "models/uk_stress.trie").write_bytes(z.read("ukrainian_word_stress/data/stress.trie")); print("uk_stress.trie", flush=True)
