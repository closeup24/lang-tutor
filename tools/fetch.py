"""Скачивает то, чего нет в Git. Готовое не трогает.

python tools/fetch.py           — для работы и проверок, 2,8 ГБ: модель слуха, обученные слои, экзаменационные записи, словари, немного речи носителей, библиотеки страницы
python tools/fetch.py --train   — ещё 10 ГБ речи носителей, чтобы обучать слои заново
python tools/fetch.py --models  — только модели и словари, --page — только библиотеки страницы: это нужно сайту
python tools/fetch.py --pack    — собрать новый комплект из обученного здесь и показать его контрольную сумму
"""
import hashlib, json, re, sys, tarfile, urllib.error, urllib.request, zipfile
from pathlib import Path
R = Path(__file__).resolve().parent.parent; HF = "https://huggingface.co"
# обученные слои и записи экзамена: выпуск на GitHub, контрольная сумма, языки. Файл можно и положить в out/ самому
KITS = (("kit-v2", "7b97f6e3075d0fe7aa575ea19705e713da932dbf761c52c677f34ccf22bb8b20", ("ru", "uk", "cs", "en", "es")),
        ("kit-v1", "65a3ca26ba4b50fbd71830b990a1202aa83352494b79ab065ba52375b8a18ef5", ("ru", "cs")))
def get(u, p):
    p = R / p
    if not p.exists(): p.parent.mkdir(parents=True, exist_ok=True); print(p.relative_to(R), flush=True); t = p.with_suffix(p.suffix + ".part"); urllib.request.urlretrieve(u, t); t.replace(p)
    return p
def kit():
    for name, sha, langs in KITS:
        if all((R / f"models/{c}_limits.json").exists() for c in langs): return
        try: z = get(f"https://github.com/closeup24/lang-tutor/releases/download/{name}/{name}.zip", f"out/{name}.zip")
        except urllib.error.HTTPError as e: print(f"{name} ещё не опубликован ({e.code}). Без него языки: {', '.join(KITS[-1][2])}"); continue
        if hashlib.sha256(z.read_bytes()).hexdigest() != sha: z.unlink(); raise SystemExit("Комплект повреждён: контрольная сумма не сошлась")
        zipfile.ZipFile(z).extractall(R); return z.unlink()
def pack():     # собрать новый комплект: uv run python tools/fetch.py --pack
    sys.path[:0] = [str(R), str(R / "lab")]; from cases import VOICES, cases, path; from pseudo import PLAN, items
    W = {path(*v, s[k]) for c in VOICES for v in VOICES[c] for s in cases(c, v) for k in (1, 2)} | {path(*v, s) for c in PLAN for part in PLAN[c] for v, s, _ in items(c, part)}      # только синтез: комплект лежит в открытом доступе
    z = R / f"out/{KITS[0][0]}.zip"
    with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as k:
        for f in sorted([*(R / "models").glob("*_*.*"), *(f for f in W if f.exists())]): k.write(f, f.relative_to(R))
    print(z, f"{z.stat().st_size / 1e6:.0f} МБ", hashlib.sha256(z.read_bytes()).hexdigest())
def page():     # библиотеки и шрифты страницы (OFL); нет шрифтов — страница возьмёт системные
    for n, v, F in (("@ricky0123/vad-web", "0.0.31", ("bundle.min.js", "vad.worklet.bundle.min.js", "silero_vad_v6.onnx")), ("onnxruntime-web", "1.31.1", ("ort.wasm.min.js", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"))):
        for f in F: get(f"https://cdn.jsdelivr.net/npm/{n}@{v}/dist/{f}", f"web/vendor/{f}")
    for n in ("golos-text", "literata"):
        for x in ("latin", "latin-ext", "cyrillic"): get(f"https://cdn.jsdelivr.net/npm/@fontsource-variable/{n}/files/{n}-{x}-wght-normal.woff2", f"web/vendor/{n}-{x}.woff2")
def ear():      # PhoneticXEUS, 2,2 ГБ
    M, done = "changelinglab/PhoneticXeus", R / "models/pxeus_gpu/.ready"
    if done.exists(): return
    for x in json.load(urllib.request.urlopen(f"{HF}/api/models/{M}/tree/main?recursive=true")):
        if x["type"] == "file" and re.search(r"^(pxeus/.*|ipa_vocab\.json|model\.safetensors|config\.json)$", x["path"]): get(f"{HF}/{M}/resolve/main/{x['path']}", f"models/pxeus_gpu/{x['path']}")
    done.touch()
def speech():   # носители FLEURS: для проверок, а с --train и для обучения
    for c, d in (("cs", "cs_cz"), ("ru", "ru_ru"), ("uk", "uk_ua"), ("en", "en_us"), ("es", "es_419")):
        for s in ("dev", "train") if "--train" in sys.argv else ("dev",):
            D = f"{HF}/datasets/google/fleurs/resolve/main/data/{d}"; get(f"{D}/{s}.tsv", f"data/fleurs_{c}/{s}.tsv")
            if not (R / f"data/fleurs_{c}/{s}").exists(): a = get(f"{D}/audio/{s}.tar.gz", f"data/fleurs_{c}/{s}.tar.gz"); tarfile.open(a).extractall(R / f"data/fleurs_{c}", filter="data"); a.unlink()
if __name__ == "__main__":
    A = set(sys.argv[1:])
    if A <= {"--train"}: kit(); ear(); page(); speech()
    if "--page" in A: page()
    if "--models" in A: kit(); ear()
    if "--pack" in A: pack()
