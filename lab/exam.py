"""Экзамен: ловит ли оценщик настоящую ошибку в звуке и не ругает ли верные записи.   python lab/exam.py ru"""
import collections, os, sys
import numpy as np
sys.path.insert(0, "lab")
from cases import VOICES, cases, path
from report import save
import torch
from tutor import OUT, assess, audio, coach, lang, recognizers as R
SMALL = not torch.cuda.is_available() and os.environ.get("LT_FULL") != "1"; LAY = OUT / ("layers8" if SMALL else "layers"); LAY.mkdir(exist_ok=True)      # у сжатой модели свой кеш, а итог по ru и cs берём с точной
def layers(p):
    """Слои слуха записи. Зависят только от неё, поэтому лежат в кеше: повторный экзамен идёт секунды и без видеокарты."""
    f = LAY / (p.stem + ".pt")
    if not f.exists(): torch.save(R.pxeus().layers(audio.load(p)).half().cpu(), f)
    return torch.load(f).float().to(R.pxeus().dev)
def look(r, s):
    """(помечено ли нарочное место, что услышано)"""
    w = next(w for w in r["words"] if w["text"] == s[3])
    if s[4] == "*": return bool(w["stress"]), str(w["stress"]["heard"]) if w["stress"] else ""
    p = w["phones"][int(s[4])]; return p["verdict"] != "ok", p["heard"]
def flags(r): return [v for w in r["words"] for v in [p["verdict"] for p in w["phones"]] + ([w["stress"]["verdict"]] if w["stress"] else [])]
def blind(f):
    """Что слышит исходная PhoneticXEUS: без нашей настройки и без ожидаемого текста."""
    m = R.pxeus(); i = m.raw(f).argmax(-1); return [m.vocab[p] for p, q in zip(i, np.r_[-1, i[:-1]]) if p and p != q]
FOLD = str.maketrans("ɨɔɑɐəʊʋ", "ɪoaaauv", "\u0361\u0303\u0334\u032fʰ")      # близкие знаки — одинаково, призвуки прочь
def spoken(c, G, B, s):
    """Прочитал ли голос ошибку: в чешском верим на слово (долготу исходная модель не слышит), в русском две записи не должны звучать одинаково, в остальных нужный звук должен стать другим."""
    if c == "cs": return True
    if c == "ru": return blind(G) != blind(B)
    if s[4] == "*": return c != "uk"                  # украинский знак ударения голоса не читают
    same = lambda x: x.strip("ˈ").translate(FOLD).replace("ɾ", "ɾ" if c == "es" else "r")      # «pero» и «perro» — разные слова только в испанском
    want = same(next(p for t, p in lang(c).phonemize(s[1]) if t.strip(".,!?¿¡") == s[3])[int(s[4])]); heard = same(s[5]); g, b = (same("".join(blind(z))) for z in (G, B))
    return b.count(heard) > g.count(heard) or b.count(want) < g.count(want)
def run(c, a=None):
    """[(случай, голос, разбор верной записи, разбор записи с ошибкой)], без пар, где голос сам исправил ошибку."""
    a = a or assess.Assessor(c); out = []
    for v in VOICES[c]:
        for s in cases(c, v):
            P = path(*v, s[1]), path(*v, s[2]); g, b = map(audio.load, P); G, B = map(layers, P)
            row = s, v[1].split(":")[0], a(g, s[1], False, G), a(b, s[6] if len(s) > 6 else s[1], False, B)
            (out if spoken(c, G, B, s) else SAME).append(row)
    return out
SAME = []
if __name__ == "__main__":
    c = sys.argv[1]; Q = run(c); K, V, miss = collections.defaultdict(list), collections.defaultdict(list), collections.Counter()
    word = lambda r, s: any(w["verdict"] != "ok" for w in r["words"] if w["text"] == s[3])
    for s, v, good, bad in Q:
        f, h = look(bad, s); z = flags(good); row = (f, f and h == s[5], look(good, s)[0], "error" in z, sum(q != "ok" for q in z), len(z), word(bad, s))
        K[s[0]].append(row); V[v].append(row)
        if not f: miss[f"{s[2]}[{s[3]}]"] += 1
    pc = lambda R, i: round(100 * float(np.mean([r[i] for r in R])))
    al = [r for x in K.values() for r in x]; tot = dict(n=len(al), caught=pc(al, 0), named=pc(al, 1), word=pc(al, 6), falsered=pc(al, 3), nag=round(100 * sum(r[4] for r in al) / sum(r[5] for r in al), 1))
    print(f"{c}: замечено {tot['caught']}% из {tot['n']} (слово помечено {tot['word']}%), названо верно {tot['named']}%; лишних пометок на верных записях {tot['nag']}% звуков, красная хотя бы одна — в {tot['falsered']}% фраз")
    for k, x in K.items(): print(f"   {k:24} замечено {pc(x, 0):3}%  названо {pc(x, 1):3}%  то же место в верной записи помечено {pc(x, 2):3}%  ({len(x)})")
    for k, x in V.items(): print(f"   голос {k:18} замечено {pc(x, 0):3}%  красное на верной фразе {pc(x, 3):3}%  ({len(x)})")
    every = [r[6] for r in al] + [word(b, s) for s, _, _, b in SAME]; tot["all"] = [round(100 * float(np.mean(every))), len(every)]      # отбор делает исходная модель нашего же слуха и может льстить, поэтому рядом — число без отбора
    print(f"   исходная модель ошибки не слышит, не в счёт: {len(SAME)}; со всеми слово помечено в {tot['all'][0]}% из {tot['all'][1]}:", "; ".join(f"{k} ×{n}" for k, n in collections.Counter(s[2] for s, *_ in SAME).most_common(12)))
    print("   пропускает:", "; ".join(f"{k} ×{n}" for k, n in miss.most_common(12)))
    G = collections.Counter((s[1], w["text"], (p["want"], p["heard"]) if p else "ударение") for s, v, g, _ in Q for w in g["words"] for p in [q for q in w["phones"] if q["verdict"] == "error"] + ([None] if w["stress"] and w["stress"]["verdict"] == "error" else [])); print("   ругает зря:", "; ".join(f"{t} [{w}] {h} ×{n}" for (t, w, h), n in G.most_common(14)))
    seen = lambda r, k, word=None: any(q["level"] <= k and word in (None, q["word"]) for q in coach.issues(r, c))
    picks = [[round(100 * float(np.mean([seen(b, k, s[3]) for s, _, _, b in Q]))), round(100 * float(np.mean([seen(g, k) for _, _, g, _ in Q])))] for k in range(len(coach.PICKS))]
    print("   придирчивость (замечено нужное слово / верных фраз задето зря):", "; ".join(f"{t} {a}% / {b}%" for t, (a, b) in zip(coach.PICKS, picks)))
    if not SMALL or c not in ("ru", "cs"): save(c, "exam", dict(total=tot, picks=picks, kinds={k: dict(caught=pc(x, 0), named=pc(x, 1), word=pc(x, 6), n=len(x)) for k, x in K.items()}, voices={k: dict(word=pc(x, 6), falsered=pc(x, 3), n=len(x)) for k, x in V.items()}))
