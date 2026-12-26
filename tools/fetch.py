"""Скачивает то, чего нет в Git. Готовое не трогает.

python tools/fetch.py           — для работы и проверок, 2,8 ГБ: модель слуха, обученные слои, экзаменационные записи, словари, немного речи носителей, библиотеки страницы
python tools/fetch.py --train   — ещё 4 ГБ речи носителей, чтобы обучать слои заново
"""
import hashlib, json, re, sys, tarfile, urllib.request, zipfile
from pathlib import Path
R = Path(__file__).resolve().parent.parent; HF = "https://huggingface.co"
KIT = "https://github.com/closeup24/lang-tutor/releases/download/kit-v1/kit-v1.zip", "65a3ca26ba4b50fbd71830b990a1202aa83352494b79ab065ba52375b8a18ef5"      # обученные слои и записи экзамена
def get(u, p):
    p = R / p
    if not p.exists(): p.parent.mkdir(parents=True, exist_ok=True); print(p.relative_to(R), flush=True); t = p.with_suffix(p.suffix + ".part"); urllib.request.urlretrieve(u, t); t.replace(p)
    return p
def kit():
    if (R / "models/ru_head.pt").exists() and (R / "models/cs_head.pt").exists(): return
    z = get(KIT[0], "out/kit.zip")
    if hashlib.sha256(z.read_bytes()).hexdigest() != KIT[1]: z.unlink(); raise SystemExit("Комплект повреждён: контрольная сумма не сошлась")
    zipfile.ZipFile(z).extractall(R); z.unlink()
if __name__ == "__main__":
    kit()
    M = "changelinglab/PhoneticXeus"
    for x in json.load(urllib.request.urlopen(f"{HF}/api/models/{M}/tree/main?recursive=true")):
        if x["type"] == "file" and re.search(r"^(pxeus/.*|ipa_vocab\.json|model\.safetensors|config\.json)$", x["path"]): get(f"{HF}/{M}/resolve/main/{x['path']}", f"models/pxeus_gpu/{x['path']}")
    for c, d in (("cs", "cs_cz"), ("ru", "ru_ru")):
        for s in ("dev", "train") if "--train" in sys.argv else ("dev",):
            D = f"{HF}/datasets/google/fleurs/resolve/main/data/{d}"; get(f"{D}/{s}.tsv", f"data/fleurs_{c}/{s}.tsv")
            if not (R / f"data/fleurs_{c}/{s}").exists(): a = get(f"{D}/audio/{s}.tar.gz", f"data/fleurs_{c}/{s}.tar.gz"); tarfile.open(a).extractall(R / f"data/fleurs_{c}", filter="data"); a.unlink()
    for c, n in (("cs", "czech"), ("ru", "russian")):                     # словарь известных слов
        f = R / f"models/{c}_words.txt"; d = get(f"{HF}/MontrealCorpusTools/{n}_mfa/resolve/main/dictionary/{n}_mfa.dict", f"data/mfa/{n}_mfa.dict")
        if not f.exists(): f.write_text("\n".join(sorted({l.split("\t")[0].lower().replace("ё", "е") for l in open(d, encoding="utf8")})), encoding="utf8")
    for n, v, F in (("@ricky0123/vad-web", "0.0.31", ("bundle.min.js", "vad.worklet.bundle.min.js", "silero_vad_v6.onnx")), ("onnxruntime-web", "1.31.1", ("ort.wasm.min.js", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"))):
        for f in F: get(f"https://cdn.jsdelivr.net/npm/{n}@{v}/dist/{f}", f"web/vendor/{f}")
    for n in ("sofia-sans-semi-condensed", "literata"):                    # шрифты страницы (OFL); нет их — страница возьмёт системные
        for x in ("latin", "latin-ext", "cyrillic"): get(f"https://cdn.jsdelivr.net/npm/@fontsource-variable/{n}@6.0.0/files/{n}-{x}-wght-normal.woff2", f"web/vendor/{n}-{x}.woff2")
