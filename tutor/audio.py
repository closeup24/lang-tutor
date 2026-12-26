import io
import re

import numpy as np
import soundfile as sf
import soxr

SR = 16000


def load(src) -> np.ndarray:
    """Файл или байты WAV → моно 16 кГц float32."""
    x, sr = sf.read(io.BytesIO(src) if isinstance(src, (bytes, bytearray)) else str(src), dtype="float32", always_2d=True)
    x = x.mean(1)
    return x if sr == SR else soxr.resample(x, sr, SR).astype(np.float32)


def wav_bytes(x: np.ndarray, sr: int = SR) -> bytes:
    b = io.BytesIO()
    sf.write(b, x, sr, format="WAV", subtype="PCM_16")
    return b.getvalue()


def opus(x: np.ndarray, sr: int = SR) -> bytes:
    """Речь для хранения: около 2 КБ за секунду вместо 32. Опус знает не все частоты, а голоса HeyGen звучат в 44,1 кГц."""
    if sr not in (8000, 12000, 16000, 24000, 48000):
        x, sr = soxr.resample(x, sr, to := 48000 if sr > 24000 else 24000), to
    b = io.BytesIO(); sf.write(b, x, sr, format="OGG", subtype="OPUS"); return b.getvalue()


def digits(text: str, lang: str) -> str:
    """Числа — словами: распознавание пишет «25», а произнесено «двадцать пять»."""
    from num2words import num2words
    return re.sub(r"\d{1,9}", lambda m: f" {num2words(int(m.group(0)), lang=lang)} ", text)
