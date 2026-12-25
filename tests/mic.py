"""Запись для поддельного микрофона: реплика — пауза — вторая реплика поверх ответа репетитора — тишина."""
import sys
import numpy as np
sys.path.insert(0, "lab")
from cases import E, get
from tutor import OUT, audio
a, b = (audio.load(get((E, "george", t))) for t in ("Он зво́нит мне каждый день.", "Подожди, я не понял, повтори ещё раз."))
z = lambda s: np.zeros(int(16000 * s), np.float32)
gap = float(sys.argv[1]) if len(sys.argv) > 1 else 5          # без видеокарты ответ медленнее: python tests/mic.py 8
x = np.concatenate([z(5), a, z(gap), b, z(40)]); open(OUT / "mic.wav", "wb").write(audio.wav_bytes(x + np.random.default_rng(0).normal(0, 3e-4, len(x)).astype(np.float32)))
