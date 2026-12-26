"""Голос для репетитора: верно ли ставит ударения, чисто ли произносит, когда начинает говорить, сколько стоит.   python lab/voices.py ru [начало названия …]

Читают фразы носителей, слушает наш разбор. Доля пометок на звуках у самих носителей — около 1%: заметно больше значит акцент или невнятность."""
import json, random, sys, time
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "lab")
import httpx, numpy as np, soxr
from cases import E, path
from exam import layers
from feats import fleurs
from report import F, model, save
from tutor import api, assess, audio
C, N, ONLY = sys.argv[1], 16, tuple(sys.argv[2:])
V = {"MAI Voice 2.1 Flash": ("microsoft/mai-voice-2.1-flash", {"ru": "ru-RU-Masha:MAI-Voice-2.1-Flash", "cs": "cs-CZ-Harper:MAI-Voice-2.1-Flash"}[C]), "ElevenLabs v4 Turbo": (E, "sarah"), "Gemini 3.8 Flash Lite": ("google/gemini-3.8-flash-lite-tts", "Kore"),
     "Qwen 3.1 Flash": ("qwen/qwen-audio-3.1-tts-flash", "longanhuan_v3.1"), "HeyGen Turbo": ("heygen/heygen-voice-1-turbo", "nadine")}
# пробовали и отвергли: Chatterbox (ударение не там в 15% слов), Fish S3 Pro, Voxtral Mini 3.1, Inworld 2 Flash, MAI Voice 2.1 — не лучше и не дешевле
T = sorted({t for _, t, *_ in fleurs(C, "dev", 3, 9)}); random.seed(5); T = random.sample(T, N); a = assess.Assessor(C); V = {n: v for n, v in V.items() if not ONLY or n.startswith(ONLY)}
old = json.load(open(F, encoding="utf8")).get(C, {}).get("voices", []) if F.exists() else []; out = {x["name"]: x for x in old if isinstance(x, dict)}
def fetch(j):
    """Запись в кеш; → (через сколько начал говорить, цена за знак) — только для новой записи."""
    m, v, t = j; p = path(m, v, t); b = {"model": m, "input": t, "response_format": "pcm"} | ({"voice": v} if v else {}); t0 = time.time(); first = None; d = b""
    try:
        with httpx.stream("POST", api.URL + "/audio/speech", headers=api.headers(), json=b, timeout=60) as r:
            if r.status_code != 200: return str(r.status_code) + r.read().decode()[:120]
            ct = r.headers.get("content-type", ""); sr = int(ct.split("rate=")[1].split(";")[0]) if "rate=" in ct else 24000; g = r.headers.get("x-generation-id")
            for c in r.iter_bytes(4800): first = first or time.time() - t0; d += c
        if not p.exists():
            x = np.frombuffer(d[:len(d) // 2 * 2], np.int16).astype(np.float32) / 32768; p.write_bytes(audio.wav_bytes(soxr.resample(x, sr, 16000) if sr != 16000 else x))
        usd = None
        for _ in range(4):                                       # цена появляется не сразу
            time.sleep(1.5); q = httpx.get(api.URL + "/generation", params={"id": g}, headers=api.headers(), timeout=20) if g else None
            if q is not None and q.status_code == 200: usd = q.json()["data"]["total_cost"]; break
        return first, usd / len(t) if usd is not None else None
    except Exception as e: return str(e)[:120]
with ThreadPoolExecutor(20) as ex: ALL = {n: [ex.submit(fetch, (*v, t)) for t in T] for n, v in V.items()}
for n, v in V.items():
    R = [f.result() for f in ALL[n]]
    bad = [r for r in R if isinstance(r, str)]; good = [r for r in R if not isinstance(r, str)]; have = [t for t in T if path(*v, t).exists()]
    if not have: print(f"{n:22} не вышло: {bad[:1]}", flush=True); continue
    S, k, red, ph, clean, words = [], 0, 0, 0, 0, 0
    for t in have:
        p = path(*v, t); r = a(audio.load(p), t, False, layers(p))
        for w in r["words"]:
            words += 1; clean += w["verdict"] != "error"
            k += sum(q["want"] in a.L.VOWELS for q in w["phones"]) > 1; ph += len(w["phones"]); red += sum(q["verdict"] == "error" for q in w["phones"])
            if w["stress"] and w["stress"]["verdict"] == "error": S.append(w["text"])
    u = [c for _, c in good if c is not None]; first = float(np.median([f for f, _ in good if f])) if good else None; usd = 1e6 * float(np.mean(u)) if u else None
    print(f"{n:22} чистых слов {clean/words:.1%} · ударение не там {len(S)} из {k} ({len(S)/max(k, 1):.1%}) · красных звуков {red/ph:.1%} · первый звук {first and round(first, 2)} с · ${usd and round(usd, 1)} за млн знаков · сбоев {len(bad)}", S[:5], flush=True)
    model("voice", v[0], **{C: round(100 * clean / words, 1)}, sec=first and round(first, 1))
    out[n] = (dict(name=n, stress=len(S), words=k, red=round(100 * red / ph, 1), first=first and round(first, 2), usd1m=usd and round(usd, 1)))
save(C, "voices", sorted(out.values(), key=lambda x: x["stress"]))
