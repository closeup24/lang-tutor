"""Наша оценка на живых учениках.   python lab/learners.py en|cs [сколько записей на часть]

en — speechocean762 (CC BY 4.0): 5000 фраз, каждое слово и фразу оценили пять экспертов. Насколько наш балл идёт вместе с их баллом.
cs — EvaldioData 1.0 (CC BY-NC-SA 4.0): экзамен A2, ученик говорит с экзаменатором-носителем. Насколько наш балл отличает одного от другого.
Записи скачивает uv run tools/people.py. Разбор каждой складываем в out/learners_<язык>.pt: формулу балла подбираем уже по нему, без видеокарты (lab/formula.py).
"""
import io, pickle, random, re, sys, time, zipfile
import numpy as np, torch
from tutor import DATA, OUT, assess, audio
c = sys.argv[1]; N = int((sys.argv + [800])[2]); a = assess.Assessor(c); t0 = time.time(); random.seed(1)


def ocean(part):
    Z = pickle.load(open(DATA / f"ocean/{part}.pkl", "rb")); random.shuffle(Z)
    for x in Z[:N]: yield part, x["speaker"], audio.load(x["wav"]), x["text"].capitalize(), dict(acc=x["accuracy"], fluency=x["fluency"], total=x["total"], words=[(w["text"], w["accuracy"], w["stress"], w["phones-accuracy"]) for w in x["words"]])


def evaldio():
    """Реплики длиннее пяти слов; запись берём из экзамена целиком и режем по разметке."""
    z = zipfile.ZipFile(DATA / "evaldio/evaldio.zip"); J = []
    for n in z.namelist():
        if "/teitok/" not in n or not n.endswith(".xml"): continue
        t = z.read(n).decode("utf8")
        if 'type="canonical">1' not in t: continue
        m = re.search(r'<media url="([^"]+)"', t)[1]
        for u in re.finditer(r'<u start="([\d.]+)" end="([\d.]+)" who="(\w+)"[^>]*>(.*?)</u>', t, re.S):
            s, e = float(u[1]), float(u[2]); w = [x for x in re.findall(r"<tok[^>]*>([^<]+)</tok>", u[4])]; text = re.sub(r"\s+([.,?!])", r"\1", " ".join(w))
            if 1.5 < e - s < 14 and sum(x[0].isalpha() for x in w) >= 5 and not re.search(r"[\d\[\]()<>*_@#&-]", text): J.append((m, s, e, u[3], text))
    random.shuffle(J); by = {}
    for j in J: by.setdefault("носитель" if j[3].startswith("EXAM") else "ученик", []).append(j)
    pick = sorted(by["носитель"][:N] + by["ученик"][:N]); last = None
    for m, s, e, who, text in pick:
        if m != last: x = audio.load(z.read("EvaldioData-1.0/recordings/" + m)); last = m
        yield "носитель" if who.startswith("EXAM") else "ученик", m.split("-task")[0] + who, x[int(max(0, s - .05) * 16000):int((e + .1) * 16000)], text, {}


out = []
for part, who, x, text, truth in (evaldio() if c == "cs" else [r for p in ("train", "test") for r in ocean(p)]):
    try: r = a(x, text, melody=True)
    except Exception as e: print("не вышло", text[:50], repr(e)[:80]); continue
    out.append(dict(part=part, who=who, text=text, truth=truth, r=r))
    if len(out) % 40 == 0 and torch.cuda.is_available(): torch.cuda.empty_cache()      # соседям по видеокарте
    if len(out) % 200 == 0: print(len(out), f"{time.time() - t0:.0f} с", flush=True)
torch.save(out, OUT / f"learners_{c}.pt"); print(c, "записей", len(out), f"{time.time() - t0:.0f} с")
