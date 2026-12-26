"""Обучает настройку на язык (CTC). Печатает ошибку на том, чего она не видела: носители и чужие голоса с бессмысленными словами.   python lab/train_head.py ru"""
import collections, random, sys, time
import torch
sys.path.insert(0, "lab")
from report import save
from tutor import OUT, lang
from tutor.recognizers import Head, head_file
c = sys.argv[1]; EP = int(sys.argv[2]) if len(sys.argv) > 2 else 14; L = lang(c); P = ["-"] + L.PHONES
torch.manual_seed(1); random.seed(1)
seq = lambda t: [L.PHONES.index(L.FOLD.get(p, p)) + 1 for _, ps in L.phonemize(t) for p in ps]
T, V = ([(k, f, seq(t)) for k, f, t in torch.load(OUT / f"feats_{c}_{p}.pt")] for p in ("train", "dev")); DEV = "cuda" if torch.cuda.is_available() else "cpu"
def per(r, h):
    d = list(range(len(h) + 1))
    for p in r:
        q = d[:]; d[0] += 1
        for j, z in enumerate(h, 1): d[j] = min(q[j] + 1, d[j - 1] + 1, q[j - 1] + (p != z))
    return d[-1]
plain = lambda s: [P[i].replace("ˈ", "").replace("ː", "") for i in s]      # без ударения и долготы: ˈo и a остаются разными
def test(m):
    m.eval(); E, N, B = collections.Counter(), collections.Counter(), collections.Counter()
    with torch.inference_mode():
        for k, f, y in V:
            i = m(f[None].to(DEV).float())[0].argmax(-1).tolist(); h = [a for a, b in zip(i, [-1] + i[:-1]) if a and a != b]; k = k.split(".")[0]
            E[k] += per(y, h); B[k] += per(plain(y), plain(h)); N[k] += len(y)
    return {k: (round(100 * E[k] / N[k], 1), round(100 * B[k] / N[k], 1)) for k in N}
m = Head(len(P)).to(DEV); opt = torch.optim.AdamW(m.parameters(), 1e-3, weight_decay=.02); B = 16
steps = EP * (len(T) // B); sch = torch.optim.lr_scheduler.OneCycleLR(opt, 2e-3, total_steps=steps + 1, pct_start=.15); t0 = time.time()
for ep in range(EP):
    m.train(); random.shuffle(T); tot = 0
    for b in range(0, len(T) - B + 1, B):
        z = T[b:b + B]; n = max(d[1].shape[1] for d in z); x = torch.zeros(B, 4, n, 1024)
        for i, d in enumerate(z): x[i, :, :d[1].shape[1]] = d[1].float()
        x = x.to(DEV)
        for i, d in enumerate(z):                                   # пропуски по времени — против заучивания
            for _ in range(3): s = random.randrange(max(1, d[1].shape[1] - 12)); x[i, :, s:s + random.randrange(1, 12)] = 0
        y = m(x); l = torch.nn.functional.ctc_loss(y.transpose(0, 1), torch.cat([torch.tensor(d[2]) for d in z]).to(DEV), torch.tensor([d[1].shape[1] for d in z]).to(DEV), torch.tensor([len(d[2]) for d in z]).to(DEV), zero_infinity=True)
        opt.zero_grad(); l.backward(); torch.nn.utils.clip_grad_norm_(m.parameters(), 1.); opt.step(); sch.step(); tot += l.item()
    if ep in (0, 4, 9) or ep == EP - 1: r = test(m); print(ep + 1, f"{time.time()-t0:.0f} с, потеря {tot/(len(T)//B):.3f}; ошибок в звуках, % (в скобках — не считая {'ударения' if L.STRESS else 'долготы'}):", {k: f"{a} ({b})" for k, (a, b) in r.items()}, flush=True); torch.save(dict(sd=m.state_dict(), phones=L.PHONES), head_file(c)); save(c, "ear", r)
