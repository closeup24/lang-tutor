"""Отдельные слова: на них слух учится судить короткие записи — фразы он уже знает. Результат — data/words/<язык>.pt.   python lab/words.py cs

Живые люди: Multilingual Spoken Words (вырезки из Common Voice, CC BY 4.0) и концы фраз носителей FLEURS. Нейроголоса читают по одному слову: настоящие, бессмысленные и из тренировки.
"""
import asyncio, collections, io, random, re, sys, tarfile, time
import httpx, numpy as np, soxr, torch
sys.path.insert(0, "lab")
import batch, pseudo
from cases import E
from pseudo import MF
from feats import fleurs, train_natives
from tutor import DATA, api, audio, drills, lang, models, speech
from tutor.aligner import Aligner
HF = "https://huggingface.co/datasets/MLCommons/ml_spoken_words/resolve/main/data/opus"
PACKS = {"cs": ("test/audio/0", "train/audio/0", "train/audio/1"), "uk": ("test/audio/0", "train/audio/0"), "ru": ("test/audio/0",), "es": ("test/audio/0", "test/audio/1", "test/audio/2"), "en": tuple(f"test/audio/{i}" for i in range(0, 12, 2))}
# голоса: обучение, пороги, проверка — не пересекаются. «az» — Azure, остальное через OpenRouter
SIX = [(E, v) for v in ("adam", "alice", "jessica", "liam", "matilda", "brian")]
CAST = {"cs": dict(train=[("az", "cs-CZ-VlastaNeural"), (MF, "cs-CZ-Harper:MAI-Voice-2.1-Flash")], tune=[("az", "cs-CZ-AntoninNeural"), (MF, "cs-CZ-Grant:MAI-Voice-2.1-Flash")], test=[(E, "sarah"), (E, "george")]),
        "ru": dict(train=[("az", "ru-RU-SvetlanaNeural"), ("az", "ru-RU-DariyaNeural"), *SIX], tune=[("az", "ru-RU-DmitryNeural"), (E, "laura"), (E, "daniel")], test=[(E, "sarah"), (E, "george")]),
        "uk": dict(train=[("az", "uk-UA-PolinaNeural"), *SIX], tune=[("az", "uk-UA-OstapNeural"), (E, "laura"), (E, "daniel")], test=[(E, "sarah"), (E, "george")]),
        "es": dict(train=[("az", "es-MX-DaliaNeural"), ("az", "es-MX-JorgeNeural"), ("az", "es-US-PalomaNeural"), *SIX[:3]], tune=[("az", "es-CO-SalomeNeural"), ("az", "es-CO-GonzaloNeural"), (E, "laura")], test=[(E, "sarah"), (E, "george")]),
        "en": dict(train=[("az", "en-US-JennyNeural"), ("az", "en-US-GuyNeural"), ("az", "en-US-DavisNeural"), *SIX[:3]], tune=[("az", "en-US-AriaNeural"), ("az", "en-US-TonyNeural"), (E, "laura")], test=[(E, "sarah"), (E, "george")])}
N = dict(train=620, tune=220, test=110)               # настоящих слов на часть; делятся между голосами
c = sys.argv[1]; L = lang(c); rnd = random.Random(21); t0 = time.time()
lost = []


def choose(pool, n, get, seed):
    """n штук так, чтобы редких звуков набралось не меньше, чем частых."""
    r = random.Random(seed); pool = list(pool); r.shuffle(pool); have = collections.Counter(); out = []; pool = pool[:n * 12]
    freq = collections.Counter(p for x in pool for p in set(get(x)))
    for x in sorted(pool, key=lambda x: min(freq[p] for p in get(x))):          # сначала те, где есть редкое
        if len(out) >= n: break
        if min(have[p] for p in get(x)) < 40 or r.random() < .25: out.append(x); have.update(set(get(x)))
    left = [x for x in pool if x not in set(out)] if len(out) < n else []
    return out + left[:n - len(out)]


def vocabulary():
    """Слова в живых формах — из текстов FLEURS."""
    n = collections.Counter(w.lower() for part in ("train", "dev") for _, t, *_ in fleurs(c, part) for w in L.words_of(t))
    bad = lambda w, ps: not 2 <= len(ps) <= 12 or sum(p in L.VOWELS for p in ps) < 1 or re.search(r"[\d'’-]", w)
    out = {}
    for w in n:
        ws = L.phonemize(w)
        if len(ws) == 1 and not bad(w, ws[0][1]): out[w] = ws[0][1]
    return out


def nonsense(n, seed):
    f = pseudo.SENT.get(c); return [] if not f else [w.strip(".").lower() for t in f(n // 5 + 1, seed) for w in t.split()][:n]


async def router(http, gate, m, v, w):
    async with gate:
        for _ in range(3):
            try: p = [q async for q in speech._speak(http, pseudo.SAY(w) if "+" in w else w[0].upper() + w[1:] + ".", m, v, 0, models.OR)]; break
            except Exception as e: err = e; await asyncio.sleep(1)
        else: lost.append(f"{v} {w}: {str(err)[:60]}"); return []
    x = np.frombuffer(b"".join(b for _, b in p), np.int16).astype(np.float32) / 32768; return [(w, (np.clip(soxr.resample(x, p[0][0], 16000), -1, 1) * 32767).astype(np.int16))]


async def voices(V):
    """Нейроголоса → строки набора."""
    J, names = [], list(V); drill = [x["text"] for s in drills.book(c).values() for x in s["steps"] if " " not in x["text"]] + [e[k] for s in drills.book(c).values() for e in s["ear"] for k in "ab"]
    for part, n in N.items():
        cast = CAST[c][part]; real = choose(names, n, lambda w: V[w], len(part)) + nonsense(n // 3, 900 + n) + (list(dict.fromkeys(drill)) if part != "test" else drill[::4])
        for i, v in enumerate(cast): J.append((part, v, real[i::len(cast)]))
    api.meter.set(cost := dict(usd=0.0)); o = asyncio.Semaphore(10)
    async with httpx.AsyncClient(timeout=90) as http:
        async def one(part, v, ws):
            ok = [w for w in ws if v[0] == E or "+" not in w]          # знак ударения понимает только ElevenLabs
            z = [await batch.read_all(http, v[1], ok, rnd.choice(("0%", "0%", "-12%", "-22%")))] if v[0] == "az" else await asyncio.gather(*(router(http, o, *v, w) for w in ok))
            return [dict(part=part, kind="голос " + v[1][:14], text=w, wav=x) for q in z for w, x in q]
        out = [x for q in await asyncio.gather(*(one(*j) for j in J)) for x in q]
    print(c, f"голоса: {len(out)} слов, не вышло {len(lost)} {lost[:2]}, ${cost['usd']:.2f}, {time.time() - t0:.0f} с", flush=True); return out


def people(n):
    """Архивы читаем потоком и берём только нужное."""
    by = collections.defaultdict(list)
    for k, pack in enumerate(PACKS[c]):
        with httpx.stream("GET", f"{HF}/{c}/{pack}.tar.gz", follow_redirects=True, timeout=120, headers={"User-Agent": "python-httpx"}) as r:
            r.raise_for_status(); f = Pipe(r.iter_bytes(1 << 20)); t = tarfile.open(fileobj=f, mode="r|gz"); seen = collections.Counter()
            for m in t:
                if not m.isfile(): continue
                name = m.name.split("/")[-1]; w = name.split("_common_voice")[0]
                if seen[w] < 3 and len(w) > 1 and not re.search(r"[\d'’-]", w): seen[w] += 1; by["test" if pack.startswith("test") else "train"].append((w, name, t.extractfile(m).read()))
    if "train" not in by: z = by["test"]; rnd.shuffle(z); by = dict(test=z[:len(z) // 3], train=z[len(z) // 3:])
    out = []
    for part, z in by.items():
        ph = {}
        for w, *_ in z:
            if w not in ph: q = L.phonemize(w); ph[w] = q[0][1] if len(q) == 1 and 2 <= len(q[0][1]) <= 12 and any(p in L.VOWELS for p in q[0][1]) else None
        z = [x for x in z if ph[x[0]]]; k = n * 2 if part == "train" else n
        for i, (w, name, b) in enumerate(choose(z, k, lambda x: ph[x[0]], 5)):
            x = audio.load(b); on = np.flatnonzero(np.abs(x) > 1e-4)
            if len(on) > 3000: out.append(dict(part=part if part == "train" else ("tune", "test")[i % 3 == 0], kind="люди", text=w, wav=(edges(x[on[0]:on[-1]]) * 32767).astype(np.int16)))
    print(c, f"люди: {len(out)} слов, {time.time() - t0:.0f} с", flush=True); return out


class Pipe(io.RawIOBase):
    def __init__(self, it): self.it, self.b = it, b""
    def readable(self): return True
    def read(self, n=-1):
        while n < 0 or len(self.b) < n:
            try: self.b += next(self.it)
            except StopIteration: break
        n = len(self.b) if n < 0 else n; o, self.b = self.b[:n], self.b[n:]; return o


def edges(x, a=.012):
    """Плавные края: обрубленный звук слух принял бы за смычку."""
    n = min(int(a * 16000), len(x) // 4); x = np.array(x, np.float32); w = np.linspace(0, 1, n); x[:n] *= w; x[-n:] *= w[::-1]; return x


def tails(n):
    """Последние 1–3 слова фраз носителей: конец настоящий, с растяжкой перед паузой."""
    al = Aligner.load(c); used = {x[0] for x in train_natives(c)}; rows = fleurs(c, "train"); rnd.shuffle(rows); a = [r for r in rows if r[0] in used][:n]; b = [r for r in rows if r[0] not in used][:n // 2] or fleurs(c, "dev")[:n // 2]; out = []
    for part, z in (("train", a), ("tune", b)):
        for f, t, *_ in z:
            x = audio.load(f); W = [(w, p) for w, p in L.phonemize(t) if p]; g = al(x, [p for _, p in W]); k = rnd.choice((1, 1, 2, 3)); s = g[-k][0][0]; e = g[-1][-1][1]
            if e - s > .25: out.append(dict(part=part, kind="концы фраз", text=" ".join(w for w, _ in W[-k:]), phones=[p for _, p in W[-k:]], wav=(np.clip(edges(x[int(max(0, s - .01) * 16000):int((e + .12) * 16000)]), -1, 1) * 32767).astype(np.int16)))
    print(c, f"концы фраз: {len(out)}, {time.time() - t0:.0f} с", flush=True); return out


if __name__ == "__main__":
    V = vocabulary(); print(c, "словарь", len(V), flush=True)
    Z = asyncio.run(voices(V)) + people(600) + tails(420)
    for x in Z: x.setdefault("phones", [p for _, p in L.phonemize(x["text"].replace("+", "\u0301") if c not in ("ru",) else x["text"]) if p])
    (DATA / "words").mkdir(exist_ok=True); torch.save(Z, DATA / f"words/{c}.pt"); print(c, collections.Counter((x["part"], x["kind"]) for x in Z), f"{sum(len(x['wav']) for x in Z) / 960000:.0f} мин, {time.time() - t0:.0f} с")
