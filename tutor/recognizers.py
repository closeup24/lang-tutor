"""Слух: звук 16 кГц → вероятности звуков по кадрам в 20 мс. Большая модель одна на все языки, у каждого языка свой маленький слой."""
import ctypes
import gc
import json
import os
import sys
from functools import lru_cache, partial

import numpy as np
import torch
from torch import nn

from . import MODELS

FRAME = 0.02
HOP, WIN, PAD = 320, 1000, 50                        # отсчётов в кадре; окно и запас по краям, кадров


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


FULL = MODELS / "pxeus_gpu/model.safetensors"
SMALL = MODELS / "pxeus_int8.safetensors"             # веса по 8 бит, делает tools/squeeze.py: на сервере полные не нужны
small = lambda: SMALL.exists() and os.environ.get("LT_FULL") != "1" and (not torch.cuda.is_available() or not FULL.exists())


def bare():
    """Сеть без весов, памяти не занимает. Код модели лежит рядом с весами и просмотрен 25.12.2026; обёртка transformers не работает с v5 — собираем напрямую."""
    d = MODELS / "pxeus_gpu"
    if str(d) not in sys.path:
        sys.path.insert(0, str(d))
    from pxeus.model.xeusphoneme import builders
    res = d / "pxeus/model/xeusphoneme/resources"
    with torch.device("meta"):
        m = builders.build_xeus_pr_from_hf(work_dir=str(d), hf_repo=None, config_file=str(res / "xeus_config.yaml"), vocab_file=str(res / "ipa_vocab.json"),
                                           load_ckpt=False, interctc_layer_idx=[4, 8, 12], interctc_use_conditioning=True)
    for x in m.modules():
        if hasattr(x, "use_sdpa"):
            x.use_sdpa = True                              # то же внимание средствами PyTorch: быстрее и не хранит таблицу «кадр × кадр» каждого слоя — 600 МБ на 20 с звука
    return m


def squeezed(m, file):
    """Готовые 8-битные веса встают в сеть по одному слою. Пик памяти — сама сеть и один слой, а не вся точная модель."""
    from safetensors import safe_open
    from torch.ao.nn.quantized.dynamic import Linear
    with safe_open(str(file), "pt") as f:
        names = set(f.keys()); tight = [n[:-13] for n in names if n.endswith(".weight.scale")]; skip = {n + e for n in tight for e in (".weight", ".weight.scale", ".bias")}
        m.load_state_dict({n: f.get_tensor(n).clone() for n in names - skip}, strict=False, assign=True)      # сначала точные: сжатому слою этот способ не подходит
        for n in tight:
            x = m.get_submodule(n); w = torch._make_per_channel_quantized_tensor(f.get_tensor(n + ".weight"), s := f.get_tensor(n + ".weight.scale"), torch.zeros(len(s), dtype=torch.long), 0)
            q = Linear(x.in_features, x.out_features, bias_=x.bias is not None, dtype=torch.qint8); q.set_weight_bias(w, f.get_tensor(n + ".bias").clone() if x.bias is not None else None)      # копия: иначе смещение держит в памяти весь файл
            up, _, last = n.rpartition("."); setattr(m.get_submodule(up), last, q)
    if lost := [n for n, x in [*m.named_parameters(), *m.named_buffers()] if x.is_meta]:
        raise RuntimeError(f"В {file} не хватает весов: {lost[:3]}")
    return m


def narrow(m, x):
    """Свёртка внутри каждого канала отдельно. Ответ тот же до бита, но «картинку» в одну строку с каналами в конце процессор считает в шесть раз быстрее."""
    return nn.functional.conv2d(x[:, :, None], m.weight[:, :, None], m.bias, padding=(0, m.padding[0]), groups=m.groups)[:, :, 0]


class Enough(Exception):
    """Разбор больше не нужен: человек заговорил дальше."""


class Pxeus:
    """PhoneticXEUS (CMU, 2026), 70+ языков."""

    def __init__(self):
        from safetensors.torch import load_file
        self.dev = "cuda" if torch.cuda.is_available() else "cpu"; m = bare()
        if small():
            self.dev = "cpu"; self.m = squeezed(m, SMALL).eval()
        else:
            m.load_state_dict({k.removeprefix("model."): x for k, x in load_file(str(FULL)).items()}, strict=True, assign=True); self.m = m.to(self.dev).eval()
        if self.dev == "cpu":
            for x in self.m.modules():
                if isinstance(x, nn.Conv1d) and x.groups == x.in_channels > 1:
                    x.forward = partial(narrow, x)
        self.stop = None
        for x in self.m.encoder.encoders:
            x.register_forward_pre_hook(self.check)
        gc.collect()
        if sys.platform == "linux":
            ctypes.CDLL(None).malloc_trim(0)               # освобождённое надо явно вернуть системе
        v = json.load(open(MODELS / "pxeus_gpu/ipa_vocab.json", encoding="utf8"))
        self.vocab = [k for k, _ in sorted(v.items(), key=lambda x: x[1])]

    def check(self, *_):
        """Перед каждым слоем: не пора ли бросить. На слабом сервере слой — десятая доля секунды, вся фраза — секунды."""
        if self.stop and self.stop.is_set():
            raise Enough

    def front(self, x):
        """Первые слои: звук → кадры по 20 мс. Каждый кадр видит только свои 25 мс, поэтому считаем кусками по 3 с: ответ тот же, а памяти на длинную запись не нужно втрое больше."""
        f, n = self.m.frontend, (x.shape[1] - 400) // HOP + 1; out = []
        for a in range(0, n, 160):
            self.check()
            y = x[:, None, a * HOP:(min(a + 160, n) - 1) * HOP + 400]
            for q in f.layers:
                y, _ = q(y, None)
            out.append(f.final_norm(y.transpose(1, 2)))
        return torch.cat(out, 1)

    @torch.inference_mode()
    def layers(self, wav, stop=None) -> torch.Tensor:
        """Слои 4, 8, 12 и последний: [слой, кадр, 1024]. Без последних семи (опыт 26.12.2026) нейроголоса разбираются так же, а живые люди — вдвое хуже. Запись длиннее 24 с считаем окнами с запасом в секунду по краям: память и время растут с квадратом длины окна."""
        self.stop = stop; x = torch.from_numpy(np.asarray(wav, np.float32))[None].to(self.dev)
        if x.shape[1] < 400:
            x = nn.functional.pad(x, (0, 400 - x.shape[1]))
        with torch.autocast(self.dev, dtype=torch.float16, enabled=self.dev == "cuda"):
            h = self.front(nn.functional.layer_norm(x, x.shape)); n, out = h.shape[1], []
            for a in range(0, n, WIN) if n > WIN * 1.2 else (0,):
                b = min(a + WIN, n) if n > WIN * 1.2 else n; l, r = max(0, a - PAD), min(n, b + PAD)
                out.append(self.encode(h[:, l:r])[:, a - l:b - l].float())
        return torch.cat(out, 1)

    def encode(self, h):
        """То же, что encode() модели, но с готовыми первыми слоями."""
        n = torch.tensor([h.shape[1]], device=self.dev); h, n = self.m.preencoder(h, n)
        fin, mid = self.m.encoder(h, n, masks=torch.zeros(1, h.shape[1], dtype=torch.bool, device=self.dev), ctc=self.m.ctc)[0]; return torch.stack([q[0] for _, q in mid] + [fin[0]], 0)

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
