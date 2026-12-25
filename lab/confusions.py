"""Какие звуки слух путает чаще всего (на записях не из обучения).   python lab/confusions.py ru"""
import collections, sys
import torch
sys.path.insert(0, "lab")
from tutor import OUT, lang, recognizers as R
c = sys.argv[1]; L = lang(c); P = ["-"] + L.PHONES; H = R.head(c)[0]; nm = lambda p: L.LETTER.get(p, p)
def pairs(r, h):
    n, m = len(r), len(h); D = [[i + j if not i * j else 0 for j in range(m + 1)] for i in range(n + 1)]
    for i in range(1, n + 1):
        for j in range(1, m + 1): D[i][j] = min(D[i-1][j] + 1, D[i][j-1] + 1, D[i-1][j-1] + (r[i-1] != h[j-1]))
    while n or m:
        if n and m and D[n][m] == D[n-1][m-1] + (r[n-1] != h[m-1]): n -= 1; m -= 1; yield r[n], h[m]
        elif n and D[n][m] == D[n-1][m] + 1: n -= 1; yield r[n], 0
        else: m -= 1; yield 0, h[m]
for part in ("носители", "бессмысл"):
    C, N = collections.Counter(), collections.Counter()
    for k, f, y in torch.load(OUT / f"feats_{c}_dev.pt"):
        if not k.startswith(part): continue
        with torch.inference_mode(): i = H(f[None].cuda().float())[0].argmax(-1).tolist()
        for a, b in pairs(y, [a for a, b in zip(i, [-1] + i[:-1]) if a and a != b]): C[a, b] += a != b; N[a] += 1
    print(part, "| чаще всего путает:", "; ".join(f"{nm(P[a]) if a else 'лишний'}→{nm(P[b]) if b else 'нет'} {n} из {N[a]}" for (a, b), n in C.most_common(32) if n))
