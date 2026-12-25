"""Скачивает то, чего нет в Git: модель слуха, речь носителей (FLEURS), библиотеки страницы. Готовое не трогает."""
import io, json, re, tarfile, urllib.request
from pathlib import Path
R = Path(__file__).resolve().parent.parent; HF = "https://huggingface.co"
def get(u, p):
    p = R / p
    if not p.exists(): p.parent.mkdir(parents=True, exist_ok=True); print(p.relative_to(R), flush=True); t = p.with_suffix(p.suffix + ".part"); urllib.request.urlretrieve(u, t); t.replace(p)
    return p
if __name__ == "__main__":
    M = "changelinglab/PhoneticXeus"
    for x in json.load(urllib.request.urlopen(f"{HF}/api/models/{M}/tree/main?recursive=true")):
        if x["type"] == "file" and re.search(r"^(pxeus/.*|ipa_vocab\.json|model\.safetensors|config\.json)$", x["path"]): get(f"{HF}/{M}/resolve/main/{x['path']}", f"models/pxeus_gpu/{x['path']}")
    for c, d in (("cs", "cs_cz"), ("ru", "ru_ru")):
        for s in ("dev", "train"):
            D = f"{HF}/datasets/google/fleurs/resolve/main/data/{d}"; get(f"{D}/{s}.tsv", f"data/fleurs_{c}/{s}.tsv")
            if not (R / f"data/fleurs_{c}/{s}").exists(): a = get(f"{D}/audio/{s}.tar.gz", f"data/fleurs_{c}/{s}.tar.gz"); tarfile.open(a).extractall(R / f"data/fleurs_{c}", filter="data"); a.unlink()
    for c, n in (("cs", "czech"), ("ru", "russian")):                     # словарь известных слов
        f = R / f"models/{c}_words.txt"; d = get(f"{HF}/MontrealCorpusTools/{n}_mfa/resolve/main/dictionary/{n}_mfa.dict", f"data/mfa/{n}_mfa.dict")
        if not f.exists(): f.write_text("\n".join(sorted({l.split("\t")[0].lower().replace("ё", "е") for l in open(d, encoding="utf8")})), encoding="utf8")
    for n, v, F in (("@ricky0123/vad-web", "0.0.31", ("bundle.min.js", "vad.worklet.bundle.min.js", "silero_vad_v6.onnx")), ("onnxruntime-web", "1.31.1", ("ort.wasm.min.js", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"))):
        for f in F: get(f"https://cdn.jsdelivr.net/npm/{n}@{v}/dist/{f}", f"web/vendor/{f}")
