"""Слух: звук 16 кГц → вероятности звуков по кадрам в 20 мс. Большая модель одна на все языки, у каждого языка свой маленький слой."""
import ctypes
import gc
import json
import os
import sys
from functools import lru_cache

import numpy as np
import torch
from torch import nn

from . import MODELS

FRAME = 0.02


class Head(nn.Module):
    """Настройка на язык. Видит только ±60 мс вокруг кадра, поэтому угадывать слово целиком не может: судит по звуку."""

    def __init__(self, n, layers=4, dim=1024, hid=320, p=.25):
        super().__init__()
        self.ln = nn.ModuleList(nn.LayerNorm(dim) for _ in range(layers))
        self.mix = nn.Parameter(torch.zeros(layers))
        self.a = nn.Linear(dim, hid)
        self.c = nn.Conv1d(hid, hid, 3, padding=1)
        self.c2 = nn.Conv1d(hid, hid, 3, padding=2, dilation=2)
        self.o = nn.Linear(hid, n)
        self.d = nn.Dropout(p)

    def forward(self, x):                      # x: [B, слой, T, D]
        w = self.mix.softmax(0)
        h = sum(w[i] * self.ln[i](x[:, i]) for i in range(len(self.ln)))
        h = nn.functional.gelu(self.a(self.d(h)))
        h = h + nn.functional.gelu(self.c(self.d(h).transpose(1, 2)).transpose(1, 2))
        h = h + nn.functional.gelu(self.c2(self.d(h).transpose(1, 2)).transpose(1, 2))
        return self.o(h).log_softmax(-1)


class Pxeus:
    """PhoneticXEUS (CMU, 2026), 70+ языков. Код модели лежит рядом с весами и просмотрен 25.12.2026."""

    def __init__(self):
        from safetensors.torch import load_file
        d = MODELS / "pxeus_gpu"
        sys.path.insert(0, str(d))
        from pxeus.model.xeusphoneme import builders  # обёртка transformers не работает с v5 — собираем сеть напрямую
        res = d / "pxeus/model/xeusphoneme/resources"
        m = builders.build_xeus_pr_from_hf(work_dir=str(d), hf_repo=None, config_file=str(res / "xeus_config.yaml"), vocab_file=str(res / "ipa_vocab.json"),
                                           load_ckpt=False, interctc_layer_idx=[4, 8, 12], interctc_use_conditioning=True)
        m.load_state_dict({k.removeprefix("model."): x for k, x in load_file(str(d / "model.safetensors")).items()}, strict=True)
        self.dev = "cuda" if torch.cuda.is_available() else "cpu"
        self.m = m.to(self.dev).eval()
        if self.dev == "cpu" and os.environ.get("LT_FULL") != "1":      # на процессоре веса по 8 бит: вдвое быстрее и вчетверо меньше памяти, ошибок столько же (lab/small.py)
            ctc, self.m.ctc = self.m.ctc, None; torch.ao.quantization.quantize_dynamic(self.m, {nn.Linear}, dtype=torch.qint8, inplace=True); self.m.ctc = ctc      # последний слой оставляем точным: его спрашивает raw()
            gc.collect()                                   # иначе прежние веса так и лежат в памяти: 3,4 ГБ вместо 1,2
            if sys.platform == "linux":
                ctypes.CDLL(None).malloc_trim(0)           # и освобождённое надо явно вернуть системе
        v = json.load(open(d / "ipa_vocab.json", encoding="utf8"))
        self.vocab = [k for k, _ in sorted(v.items(), key=lambda x: x[1])]

    @torch.inference_mode()
    def layers(self, wav) -> torch.Tensor:
        """Слои 4, 8, 12 и последний: [слой, кадр, 1024]."""
        x = torch.from_numpy(wav).float()[None].to(self.dev)
        with torch.autocast(self.dev, dtype=torch.float16, enabled=self.dev == "cuda"):
            fin, mid = self.m.encode(x, torch.tensor([x.shape[1]], device=self.dev))[0]
        return torch.stack([h[0] for _, h in mid] + [fin[0]], 0).float()

    def ask(self, raw, a, b, heard: str, want: str) -> float:
        """Между кадрами a и b: насколько звуки из heard вероятнее звуков из want (логарифм)."""
        top = lambda s: np.logaddexp.reduce(raw[a:b][:, [i for i, v in enumerate(self.vocab) if v and v[0] in s]], 1).max()
        return float(top(heard) - top(want))

    @torch.inference_mode()
    def raw(self, f) -> np.ndarray:
        """Мнение самой PhoneticXEUS, без настройки на язык."""
        return self.m.ctc.ctc_lo(f[-1][None].to(next(self.m.ctc.parameters()).dtype))[0].float().log_softmax(-1).cpu().numpy()


pxeus = lru_cache(Pxeus)
head_file = lambda code: MODELS / f"{code}_head.pt"


@lru_cache
def head(code: str):
    d = torch.load(head_file(code), map_location="cuda" if torch.cuda.is_available() else "cpu")
    h = Head(len(d["phones"]) + 1).to(pxeus().dev).eval()
    h.load_state_dict(d["sd"])
    return h, d["phones"]


@torch.inference_mode()
def hear(f, code: str) -> np.ndarray:
    """Слои слуха → логарифмы вероятностей звуков языка; столбец 0 — «пусто», дальше по порядку PHONES."""
    p = head(code)[0](f[None])[0].float().exp().clamp_min(1e-8)
    return (p / p.sum(-1, keepdim=True)).log().cpu().numpy()
