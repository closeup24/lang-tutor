"""Можно ли сжать слух для сервера без видеокарты: веса в 8 бит вместо 32. Сравнивает скорость, память и ошибки в звуках у носителей."""
import os, sys, time
os.environ["LT_FULL"] = "1"
import numpy as np, torch
from tutor import audio, lang, recognizers as R
from feats import fleurs
def err(h, y):     # правка Левенштейна между услышанным и ожидаемым
    d = list(range(len(y) + 1))
    for i, a in enumerate(h, 1):
        p, d[0] = d[0], i
        for j, b in enumerate(y, 1): p, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, p + (a != b))
    return d[-1]
def heard(f, code):
    i = R.hear(f, code).argmax(-1).tolist(); return [lang(code).PHONES[a - 1] for a, b in zip(i, [-1] + i) if a and a != b]
if __name__ == "__main__":
    C = sys.argv[1:] or ["ru", "cs"]; n = 8; W = [(c, audio.load(f), [p for _, ps in lang(c).phonemize(t) for p in ps]) for c in C for f, t, *_ in fleurs(c, "dev", hi=10)[:n]]; x = R.pxeus(); print("потоков", torch.get_num_threads(), "речи, с", round(sum(len(w) for _, w, _ in W) / 16000)); old = {}
    for name in ("32 бита", "8 бит"):
        if name == "8 бит": x.m = torch.ao.quantization.quantize_dynamic(x.m, {torch.nn.Linear}, dtype=torch.qint8)
        x.layers(W[0][1]); t = time.time(); F = [x.layers(w) for _, w, _ in W]; t = time.time() - t
        for c in C:
            z = [(heard(f, c), y) for f, (k, _, y) in zip(F, W) if k == c]; print(name, c, f"ошибок {100 * sum(err(*q) for q in z) / sum(len(y) for _, y in z):.1f}%")
        size = sum(p.numel() * p.element_size() for p in x.m.state_dict().values() if hasattr(p, "numel")) / 2**30; print(name, f"{t / sum(len(w) for _, w, _ in W) * 16000:.3f} с на секунду речи, веса {size:.2f} ГБ", flush=True); old[name] = F
    print("расхождение слоёв", round(float(np.mean([(a - b).abs().mean() / a.abs().mean() for a, b in zip(*old.values())])), 4))
