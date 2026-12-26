"""Скачивает то, чего нет в Git. Готовое не трогает, недокачанное продолжает заново, каждый архив сверяет с контрольной суммой.

python tools/fetch.py           — для работы: слух, обученные слои, словари, образцы голосов, библиотеки страницы (с видеокартой 2,4 ГБ, без неё 0,7)
python tools/fetch.py --lab     — ещё для проверок: экзаменационные записи и немного речи носителей (0,5 ГБ)
python tools/fetch.py --train   — ещё 10 ГБ речи носителей, чтобы обучать слои заново
python tools/fetch.py --models  — только модели для сервера без видеокарты, --page — только библиотеки страницы
python tools/fetch.py --pack    — собрать архивы из обученного здесь и показать их контрольные суммы
"""
import hashlib, json, re, shutil, sys, tarfile, urllib.request, zipfile
from pathlib import Path
R = Path(__file__).resolve().parent.parent; HF = "https://huggingface.co"; GH = "https://github.com/closeup24/lang-tutor/releases/download"
# выпуски на GitHub: файл → контрольная сумма. Файл можно и положить в out/ самому
KIT = ("kit-v3", "kit.zip", "09982d6aa0f6a13b2b23294869ba1ec63509ab85797a39588e11e8697536fcb7")      # слои пяти языков, пороги, словари, образцы голосов
EXAM = ("kit-v3", "exam.zip", "b702edf7b7d857efd42ceec74436eb861f7937851290da353983e242a8291a44")      # записи нарочных ошибок: прочитали нейроголоса
SMALL = ("ear-v1", "pxeus_int8.safetensors", "3d6967d4aa4b5dcdf263e23a1b4a7c79b4758d98523a5c27f2100fc3f7591dd0")      # сжатый слух
EAR = ("changelinglab/PhoneticXeus", "ed64f14aeb0e903a80a825cf67a079aa8f93d3ac")      # закреплено: вместе с весами оттуда берётся код, он просмотрен 25.12.2026


def get(u, p):
    p = R / p
    if not p.exists(): p.parent.mkdir(parents=True, exist_ok=True); print(p.relative_to(R), flush=True); t = p.with_suffix(p.suffix + ".part"); urllib.request.urlretrieve(u, t); t.replace(p)
    return p


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        while b := f.read(1 << 22): h.update(b)
    return h.hexdigest()


def asset(a, to):
    """Файл выпуска. Сумма не сошлась — удаляем: повреждённый хуже, чем никакого."""
    p = get(f"{GH}/{a[0]}/{a[1]}", to)
    if sha(p) != a[2]: p.unlink(); raise SystemExit(f"{a[1]}: контрольная сумма не сошлась, файл удалён")
    return p


def archive(a, stamp):
    """Архив раскладываем один раз; какой именно лежит, помнит метка."""
    s = R / stamp
    if s.exists() and s.read_text().strip() == a[2]: return
    z = asset(a, f"out/{a[1]}"); zipfile.ZipFile(z).extractall(R); z.unlink(); s.write_text(a[2])


def kit(): archive(KIT, "models/.kit")
def exam(): archive(EXAM, "data/errors/.kit")


def ear(small):
    """PhoneticXEUS: код и список звуков нужны всегда, веса — сжатые или полные (2,3 ГБ, для видеокарты)."""
    name, rev = EAR; done = R / f"models/pxeus_gpu/.{'code' if small else 'ready'}"
    if not done.exists() or done.read_text() != rev:
        for x in json.load(urllib.request.urlopen(f"{HF}/api/models/{name}/tree/{rev}?recursive=true")):
            if x["type"] == "file" and re.search(r"^(pxeus/.*|ipa_vocab\.json|config\.json" + ("" if small else r"|model\.safetensors") + ")$", x["path"]): get(f"{HF}/{name}/resolve/{rev}/{x['path']}", f"models/pxeus_gpu/{x['path']}")
        done.write_text(rev)
    if small and not (R / "models/pxeus_int8.safetensors").exists(): asset(SMALL, "models/pxeus_int8.safetensors")


def pack():
    """Собрать архивы для нового выпуска: uv run python tools/fetch.py --pack, потом вписать суммы в KIT и EXAM."""
    sys.path[:0] = [str(R), str(R / "lab")]; from cases import VOICES, cases, path; from pseudo import PLAN, items
    W = {path(*v, s[k]) for c in VOICES for v in VOICES[c] for s in cases(c, v) for k in (1, 2)} | {path(*v, s) for c in PLAN for part in PLAN[c] for v, s, _ in items(c, part)}      # только синтез: выпуск лежит в открытом доступе
    M = R / "models"
    for a, F in ((KIT, [*M.glob("*_*.*"), *M.glob("voice/*/*.ogg")]), (EXAM, [f for f in W if f.exists()])):
        z = R / f"out/{a[1]}"
        with zipfile.ZipFile(z, "w", zipfile.ZIP_DEFLATED) as k:
            for f in sorted(F):
                if f != M / SMALL[1]: k.write(f, f.relative_to(R).as_posix())
        print(a[0], z, f"{z.stat().st_size / 1e6:.0f} МБ", sha(z))
    if (f := M / SMALL[1]).exists(): print(SMALL[0], f, f"{f.stat().st_size / 1e6:.0f} МБ", sha(f))


def page():     # библиотеки и шрифты страницы (OFL); нет шрифтов — страница возьмёт системные
    for n, v, F in (("@ricky0123/vad-web", "0.0.31", ("bundle.min.js", "vad.worklet.bundle.min.js", "silero_vad_v6.onnx")), ("onnxruntime-web", "1.31.1", ("ort.wasm.min.js", "ort-wasm-simd-threaded.mjs", "ort-wasm-simd-threaded.wasm"))):
        for f in F: get(f"https://cdn.jsdelivr.net/npm/{n}@{v}/dist/{f}", f"web/vendor/{f}")
    for x in ("latin", "latin-ext", "cyrillic"): get(f"https://cdn.jsdelivr.net/npm/@fontsource-variable/golos-text/files/golos-text-{x}-wght-normal.woff2", f"web/vendor/golos-text-{x}.woff2")


def speech(train):   # носители FLEURS: для проверок, а с --train и для обучения
    for c, d in (("cs", "cs_cz"), ("ru", "ru_ru"), ("uk", "uk_ua"), ("en", "en_us"), ("es", "es_419")):
        for s in ("dev", "train") if train else ("dev",):
            D = f"{HF}/datasets/google/fleurs/resolve/main/data/{d}"; get(f"{D}/{s}.tsv", f"data/fleurs_{c}/{s}.tsv")
            if not (R / f"data/fleurs_{c}/{s}").exists(): a = get(f"{D}/audio/{s}.tar.gz", f"data/fleurs_{c}/{s}.tar.gz"); tarfile.open(a).extractall(R / f"data/fleurs_{c}", filter="data"); a.unlink()


if __name__ == "__main__":
    A = set(sys.argv[1:]); train = "--train" in A
    if A - {"--lab", "--train", "--models", "--page", "--pack"}: raise SystemExit(__doc__)
    if A <= {"--lab", "--train"}:
        kit(); ear(not shutil.which("nvidia-smi")); page()
        if A: exam(); speech(train)
    if "--page" in A: page()
    if "--models" in A: kit(); ear(True)
    if "--pack" in A: pack()
