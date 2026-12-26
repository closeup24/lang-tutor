"""Сжатый слух для сервера: веса PhoneticXEUS по 8 бит на число, 0,6 ГБ вместо 2,3. Сеть собирается сразу из них, поэтому при запуске не нужны лишние 2,5 ГБ памяти.

uv run python tools/squeeze.py [куда.safetensors]      лицензия та же, что у PhoneticXEUS: CC BY-NC-SA 4.0
"""
import json, sys
from pathlib import Path
import torch
from safetensors import safe_open
from safetensors.torch import save_file
R = Path(__file__).resolve().parent.parent; sys.path.insert(0, str(R))
from tutor.recognizers import SMALL, bare
def main(to=None):
    m = bare(); linear = {n for n, x in m.named_modules() if isinstance(x, torch.nn.Linear) and not n.startswith("ctc")}; out, size = {}, 0      # последний слой оставляем точным: его спрашивает raw()
    with safe_open(str(R / "models/pxeus_gpu/model.safetensors"), "pt") as f:
        for k in f.keys():
            x, n = f.get_tensor(k), k.removeprefix("model.")
            if n.endswith(".weight") and n[:-7] in linear:          # свой масштаб у каждой строки: точнее, чем один на всю матрицу
                s = (x.abs().amax(1) / 127).clamp_min(1e-9).double(); out[n] = torch.round(x.double() / s[:, None]).clamp(-127, 127).to(torch.int8); out[n + ".scale"] = s
            else: out[n] = x.contiguous().clone()
            size += out[n].numel() * out[n].element_size()
    to = Path(to or SMALL); to.parent.mkdir(parents=True, exist_ok=True); save_file(out, str(to), dict(source="changelinglab/PhoneticXeus", license="CC BY-NC-SA 4.0", change="линейные слои сжаты до 8 бит"))
    print(to, f"{to.stat().st_size / 1e6:.0f} МБ, сжато матриц {sum(k.endswith('.scale') for k in out)}")
if __name__ == "__main__": main(*sys.argv[1:2])
