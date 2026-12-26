"""Обучающий набор настройки на язык: слои слуха PhoneticXEUS на речи носителей, бессмысленных и отдельных словах.   python lab/feats.py ru"""
import random, re, sys, time
from concurrent.futures import ThreadPoolExecutor
import numpy as np, torch
sys.path.insert(0, "lab")
from cases import path
from pseudo import czech, items
from tutor import DATA, OUT, audio, lang, recognizers as R
SIZE = {"cs": (480, 360), "ru": (560, 520), "uk": (600, 600), "en": (600, 600), "es": (600, 600)}       # женщин, мужчин
CYR = ("ru", "uk")
def fleurs(code, part, lo=3, hi=13):
    """[(файл, текст, пол, номер фразы)] — без цифр и латиницы."""
    bad = r"[\dqwxQWX]" if code == "cs" else r"[\da-zA-Z]" if code in CYR else r"[\d&%$]"
    q = [l.rstrip("\n").split("\t") for l in open(DATA / f"fleurs_{code}/{part}.tsv", encoding="utf8")]
    return [(DATA / f"fleurs_{code}/{part}" / x[1], x[2], x[6], x[0]) for x in q if not re.search(bad, x[2]) and lo * 16000 < int(x[5]) < hi * 16000 and (DATA / f"fleurs_{code}/{part}" / x[1]).exists()]
def train_natives(code):
    r = random.Random(3); rows = fleurs(code, "train"); out = []
    for sex, n in zip(("FEMALE", "MALE"), SIZE[code]): z = [x for x in rows if x[2] == sex]; r.shuffle(z); out += z[:n]
    return out
def rows(code, part):
    """[(вид, запись, текст)]"""
    if part == "train": return [("носители", f, t) for f, t, *_ in train_natives(code)] + [("бессмысленные", path(*v, s), t) for v, s, t in items(code, "train")]
    seen, dev = set(), []
    for f, t, _, n in fleurs(code, "dev", hi=15):
        if n not in seen: seen.add(n); dev.append(("носители", f, t))
    return dev[:70] + [("бессмысл. " + v[1][:12], path(*v, s), t) for v, s, t in items(code, "test")]
def words(code, *parts):
    """Отдельные слова из lab/words.py: [(вид, запись, звуки по словам, текст)]. Вокруг слова — тишина с шорохом, как с микрофона."""
    f = DATA / f"words/{code}.pt"; out = []
    for i, x in enumerate(torch.load(f, weights_only=False) if f.exists() else []):
        if x["part"] not in parts: continue
        r = np.random.default_rng(i); w = x["wav"].astype(np.float32) / 32768; w = w / max(1e-3, np.abs(w).max()) * r.uniform(.2, .8); a, b = (np.zeros(int(q * 16000), np.float32) for q in r.uniform(.12, .4, 2))
        w = np.concatenate([a, w, b]); out.append(("слова: " + x["kind"].split()[0], w + r.normal(0, 10 ** r.uniform(-3.8, -2.6), len(w)).astype(np.float32), x["phones"], x["text"]))
    return out
if __name__ == "__main__":
    c = sys.argv[1]                                   # храним текст, а не звуки: правила чтения можно менять, не считая слои заново
    for part in sys.argv[2:] or ("dev", "train", "words"):
        t0 = time.time()
        if part == "words":                           # здесь храним сами звуки: у концов фраз они зависят от всей фразы
            D = [(k, R.pxeus().layers(x).half().cpu(), y, p) for p in ("train", "tune", "test") for k, x, y, _ in words(c, p)]; torch.save(D, OUT / f"feats_{c}_words.pt"); print(c, part, len(D), f"{time.time()-t0:.0f} с", flush=True); continue
        I = rows(c, part)
        if c == "cs" and part == "train":             # ещё и синтезатор с точно заданными длинами
            from tutor import synth
            L = lang(c)
            def mk(a):
                i, t = a; q = random.Random(i); s = [p for _, ps in L.phonemize(t) for p in ps]; k = q.uniform(.8, 1.25); v, f = (("cz2", q.uniform(95, 135)), ("cz1", q.uniform(180, 230)))[i % 2]
                return ("MBROLA", synth.mbrola([(p, synth.DUR.get(p, 85) * k * q.uniform(.85, 1.2)) for p in s], v, f0=f, f1=f * .75), t)
            with ThreadPoolExecutor(8) as ex: I += list(ex.map(mk, enumerate(czech(120, 1234))))
        D = [(k, R.pxeus().layers(f if hasattr(f, "dtype") else audio.load(f)).half().cpu(), y) for k, f, y in I]
        torch.save(D, OUT / f"feats_{c}_{part}.pt"); print(c, part, {q: sum(d[0] == q for d in D) for q in {d[0] for d in D}}, f"{sum(d[1].shape[1] for d in D)/50/60:.0f} мин речи, {time.time()-t0:.0f} с", flush=True)
