"""Сравнение с ожидаемым: не «распознай вслепую», а «насколько вероятнее другой вариант на этом месте».

Считаем вероятность всей окрестности с ожидаемыми звуками и с каждой заменой (CTC, без жёсткой нарезки на куски).
"""
import numpy as np
import torch

BLANK = 0
PORTION = 300_000                                    # вариантов × кадров за один подсчёт, около 60 МБ. Всё сразу нельзя: на минуту речи нужно полгигабайта


def align(lp: np.ndarray, ids: list[int]):
    """Самая вероятная раскладка звуков по кадрам: [(первый кадр, последний+1)]."""
    s = [BLANK]
    for i in ids:
        s += [i, BLANK]
    T, S = len(lp), len(s)
    em = lp[:, s]
    d = np.full(S, -np.inf); d[:2] = em[0, :2]
    bp = np.zeros((T, S), np.int8)
    skip = np.array([j >= 2 and s[j] != BLANK and s[j] != s[j - 2] for j in range(S)])
    for t in range(1, T):
        a, b, c = d, np.r_[-np.inf, d[:-1]], np.where(skip, np.r_[-np.inf, -np.inf, d[:-2]], -np.inf)
        m = np.stack([a, b, c]); k = m.argmax(0)
        bp[t] = k; d = m[k, np.arange(S)] + em[t]
    j = S - 1 if d[-1] > d[-2] else S - 2
    path = np.zeros(T, int)
    for t in range(T - 1, -1, -1):
        path[t] = j; j -= int(bp[t, j])
    return [(int(w[0]), int(w[-1]) + 1) if len(w := np.where(path == 2 * i + 1)[0]) else (0, 0) for i in range(len(ids))]


def rescore(lp, ids, sp, tasks, ctx: int = 2, dev=None) -> list[np.ndarray]:
    """tasks: [(a, b, [замены для звуков a..b])] → для каждой задачи логарифм вероятности окрестности с каждой заменой."""
    dev = dev or ("cuda" if torch.cuda.is_available() else "cpu")
    n, T, out, part = len(ids), len(lp), [], []
    for a, b, alts in tasks:
        l, r = max(0, a - ctx), min(n - 1, b + ctx)
        t0 = 0 if l == 0 else (sp[l - 1][1] + sp[l][0]) // 2
        t1 = max(t0 + 1, T if r == n - 1 else (sp[r][1] + sp[r + 1][0] + 1) // 2)
        new = (t0, t1, [ids[l:a] + list(q) + ids[b + 1:r + 1] for q in alts])
        if part and max(y - x for x, y, _ in [*part, new]) * sum(len(s) for *_, s in [*part, new]) > PORTION:
            out += _portion(lp, part, dev); part = []
        part.append(new)
    return out + _portion(lp, part, dev)


def _portion(lp, part, dev) -> list[np.ndarray]:
    """part: [(первый кадр, последний+1, [цепочки звуков])] — несколько задач одним подсчётом, у каждой цепочки своя копия кадров."""
    many = [len(s) for *_, s in part]; who = torch.tensor(np.repeat(np.arange(len(part)), many), device=dev); seqs = [torch.tensor(q, dtype=torch.long) for *_, s in part for q in s]
    pad = torch.nn.utils.rnn.pad_sequence; x = pad([torch.from_numpy(lp[a:b]) for a, b, _ in part], padding_value=-30.0).to(dev)
    ll = -torch.nn.functional.ctc_loss(x[:, who], pad(seqs, batch_first=True).to(dev), torch.tensor([b - a for a, b, _ in part], device=dev)[who], torch.tensor([len(q) for q in seqs], device=dev),
                                       blank=BLANK, reduction="none", zero_infinity=False).cpu().numpy()
    return np.split(np.where(np.isfinite(ll), ll, -200.0), np.cumsum(many)[:-1])


def whole(lp, seqs: list[list[int]], dev=None) -> np.ndarray:
    """Насколько вся запись похожа на каждую цепочку звуков: логарифм вероятности."""
    return _portion(lp, [(0, len(lp), seqs)], dev or ("cuda" if torch.cuda.is_available() else "cpu"))[0]


def margins(lp, ids, sp, dev=None) -> np.ndarray:
    """Матрица [звук × замена]: выигрыш каждой замены над ожидаемым звуком. Последний столбец — «звук пропущен»."""
    alts = [[k] for k in range(1, lp.shape[1])] + [[]]
    m = np.stack(rescore(lp, ids, sp, [(i, i, alts) for i in range(len(ids))], dev=dev))
    return m - m[np.arange(len(ids)), np.array(ids) - 1][:, None]
