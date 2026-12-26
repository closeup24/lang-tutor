"""Синтез из фонем: «звук + длительность + высота» → голос MBROLA (чешские cz2 — мужской, cz1 — женский).

Нужен только проверкам без человека (lab/feats.py, lab/roundtrip.py): точно знаем, что и какой длины прозвучало. Контейнер запускаем сами:
docker build -t lang-tutor-mbrola tools/mbrola; docker run -d --name lt-mbrola lang-tutor-mbrola sleep infinity
"""
import subprocess

import numpy as np

from .audio import load

SAMPA = {"a": "a", "aː": "a:", "ɛ": "e", "ɛː": "e:", "ɪ": "i", "iː": "i:", "o": "o", "oː": "o:", "u": "u", "uː": "u:",
         "c": "t'", "ɟ": "d'", "ɲ": "n'", "r̝": "r'", "r̝̊": "r'", "ʃ": "S", "ʒ": "Z", "tʃ": "tS", "dʒ": "dZ", "ts": "ts", "dz": "dz", "x": "x", "ɦ": "h\\",
         "ɡ": "g", "ŋ": "n", "ə": "a", "ɨ": "i", "ɣ": "h\\", "w": "u", "lʲ": "l", "nʲ": "n'", "tʲ": "t'", "dʲ": "d'", "sʲ": "s", "rʲ": "r", "ɕ": "S", "ɫ": "l", "ɹ": "r",
         "θ": "s", "ð": "z", "y": "i", "ø": "e", "_": "_"}
DUR = {"a": 85, "ɛ": 80, "ɪ": 70, "o": 80, "u": 75, "aː": 160, "ɛː": 155, "iː": 130, "oː": 150, "uː": 140, "r": 50, "l": 60, "j": 60, "v": 55, "m": 70, "n": 65, "ɲ": 70, "ɦ": 65,
       "b": 70, "d": 65, "ɡ": 65, "ɟ": 75}


def pho(seq: list[tuple[str, float]], f0: float = 115, f1: float = 85) -> str:
    """[(звук, мс)] → текст .pho с плавно падающим тоном."""
    n, out = len(seq), ["_ 80"]
    for i, (p, d) in enumerate(seq):
        if p == "ʔ" or p not in SAMPA and p not in "pbtdkfvszrlmnj":
            continue
        out.append(f"{SAMPA.get(p, p)} {max(20, int(d))} 50 {int(f0 + (f1 - f0) * i / max(1, n - 1))}")
    return "\n".join(out + ["_ 120", ""])


def mbrola(seq, voice="cz2", **kw) -> np.ndarray:
    r = subprocess.run(["docker", "exec", "-i", "lt-mbrola", "sh", "-c", f"mbrola -e /usr/share/mbrola/{voice}/{voice} - -.wav 2>/dev/null"], input=pho(seq, **kw).encode(), capture_output=True, timeout=30)
    if len(r.stdout) < 100:
        raise RuntimeError("MBROLA не ответила: " + r.stderr.decode(errors="replace")[:200])
    b = bytearray(r.stdout); b[4:8] = (len(b) - 8).to_bytes(4, "little"); b[40:44] = (len(b) - 44).to_bytes(4, "little")
    return load(bytes(b))


def default(words: list[list[str]], pause: float = 0) -> list[tuple[str, float]]:
    out = []
    for w in words:
        out += [(p, DUR.get(p, 85)) for p in w] + ([("_", pause)] if pause else [])
    return out
