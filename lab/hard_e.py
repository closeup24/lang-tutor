"""Слова, где согласная перед «е» твёрдая (интернет, кафе): по словарю MFA → tutor/ru_hard_e.txt, начала слов, на месте твёрдого чтения стоит «э»."""
import collections, re, sys, unicodedata
D = collections.defaultdict(set)
for l in open(sys.argv[1], encoding="utf8"):
    f = l.rstrip("\n").split("\t")
    if re.fullmatch("[а-яё]+", f[0]) and float(f[1] if len(f) > 2 else 1) > .3: D[f[0]].add(tuple(unicodedata.normalize("NFD", p).replace("̪", "").replace("͡", "") for p in f[-1].split()))
C, E = dict(зе="z", де="d", те="t", не="n", се="s", ре="r", ме="m", пе="p", бе="b", фе="f", ве="v", ле="ɫ"), set("ɛeɨəɪ")
SOFTP = dict(з="zʲ", д="ɟdʲ", т="ctʲ", н="ɲ", с="sʲ", р="rʲ", м="mʲ", п="pʲ", б="bʲ", ф="fʲ", в="vʲ", л="ʎ")
hits = collections.defaultdict(lambda: [0, 0])
for w, P in D.items():
    for ps in P:
        for m in re.finditer("[здтнсрмпбфвл]е", w):
            c = m.group(0); k = len(re.findall(c[0], w[:m.start()]))       # которая по счёту такая согласная в слове
            seq = [(p, q) for p, q in zip(ps, ps[1:]) if p[0] == C[c][0] or p in SOFTP[c[0]] or p.rstrip("ʲː") == C[c]]
            if len(re.findall(c[0], w)) != len([p for p in ps if p[0] == C[c][0] or p.rstrip("ː") in (SOFTP[c[0]], "c", "ɟ") and c[0] in "тд" or p.rstrip("ː") in ("ɲ", "ʎ") and c[0] in "нл"]): continue
            al = [(p, q) for p, q in zip(ps, ps[1:] + ("",)) if p[0] == C[c][0] or p.rstrip("ː") in ("c", "ɟ") and c[0] in "тд" or p.rstrip("ː") in ("ɲ", "ʎ") and c[0] in "нл"]
            p, q = al[k]; hard = "ʲ" not in p and p.rstrip("ː") not in ("c", "ɟ", "ɲ", "ʎ") and q in E
            key = w[:m.end() - 1] + "э" + w[m.end():m.end() + 2]; hits[key][0] += hard; hits[key][1] += 1
keep = sorted(k for k, (h, n) in hits.items() if h / n >= .5 and n >= 2 and k not in ("нэт", "дэтей", "сэт"))   # в словаре ошибка: слова обычные, мягкие
open("tutor/ru_hard_e.txt", "w", encoding="utf8", newline="\n").write("\n".join(keep) + "\n"); print(len(keep), "начал слов;", " ".join(keep[::max(1, len(keep) // 70)]))
