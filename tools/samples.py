"""Образцы для тренировки: слова, слоги, фразы и пары из tutor/drills/ → models/voice/<язык>/. Каждый проверяет наш же слух: неверный образец хуже, чем никакого.

uv run python tools/samples.py cs --voices     какие голоса читают чище (по 20 слов на голос)
uv run python tools/samples.py cs              записать недостающее и убрать образцы слов, которых в упражнениях больше нет; ключ OPENROUTER_API_KEY, один язык — около 10 центов
uv run python tools/samples.py cs --check      проверить записанное заново и показать сомнительное; --drop — его же и убрать

Слова и фразы читают два голоса, пары «на слух» — четыре: на разных голосах ухо учится самому звуку, а не одному диктору.
"""
import asyncio, sys, time
from pathlib import Path
import httpx
import numpy as np
import soundfile as sf
import soxr
sys.path[:0] = [str(p := Path(__file__).resolve().parent.parent), str(p / "lab")]
import batch
from tutor import api, assess, audio, drills, models, recognizers as R, score as S, speech

E, MF, AZ = models.E4, models.MF, "az"
# кто читает: женский, мужской, женский, мужской; остальные — запасные, если образец вышел с ошибкой. Замер — --voices, 26.12.2026
CAST = {"cs": ((MF, "cs-CZ-Harper:MAI-Voice-2.1-Flash"), (AZ, "cs-CZ-AntoninNeural"), (AZ, "cs-CZ-VlastaNeural"), (E, "brian"), (E, "sarah")),
        "ru": ((AZ, "ru-RU-SvetlanaNeural"), (AZ, "ru-RU-DmitryNeural"), (E, "matilda"), (E, "george"), (AZ, "ru-RU-DariyaNeural"), (E, "sarah")),
        "es": ((AZ, "es-MX-DaliaNeural"), (AZ, "es-MX-JorgeNeural"), (MF, "es-MX-Valeria:MAI-Voice-2.1-Flash"), (MF, "es-MX-Alejo:MAI-Voice-2.1-Flash"), (E, "matilda"), (E, "liam")),
        "en": ((E, "matilda"), (AZ, "en-US-GuyNeural"), (AZ, "en-US-JennyNeural"), (E, "liam"), (MF, "en-US-Olivia:MAI-Voice-2.1-Flash"), (E, "george")),
        "uk": ((AZ, "uk-UA-PolinaNeural"), (AZ, "uk-UA-OstapNeural"), (E, "sarah"), (E, "george"), (E, "liam"), (E, "jessica"))}
MARKED = ((E, "sarah"), (E, "brian"), (E, "jessica"), (E, "liam"), (E, "george"))      # знак ударения понимают только голоса ElevenLabs
AZURE = {"cs": ("cs-CZ-VlastaNeural", "cs-CZ-AntoninNeural"), "ru": ("ru-RU-SvetlanaNeural", "ru-RU-DmitryNeural", "ru-RU-DariyaNeural"), "uk": ("uk-UA-PolinaNeural", "uk-UA-OstapNeural"), "es": ("es-MX-DaliaNeural", "es-MX-JorgeNeural"), "en": ("en-US-JennyNeural", "en-US-GuyNeural")}


def tasks(code):
    """Что записать: [(текст, голос, медленно)] и с чем образец нельзя спутать: {текст: соперники}."""
    J, rival = {}, {}
    for s in drills.book(code).values():
        for x in s["steps"]: J |= dict.fromkeys([(x["text"], 0, False), (x["text"], 0, True), (x["text"], 1, False)])
        for e in s["ear"]:
            J |= dict.fromkeys((e[k], v, False) for k in "ab" for v in range(drills.VOICES))
            if s["kind"] != "length": rival.setdefault(e["a"], set()).add(e["b"]); rival.setdefault(e["b"], set()).add(e["a"])
    return list(J), rival


def trim(x, sr):
    """Тишину по краям — прочь, громкость — одинаковая."""
    x = x.astype(np.float32) / 32768; on = np.flatnonzero(np.abs(x) > .008); x = x[max(0, on[0] - sr // 12):on[-1] + sr // 7] if len(on) else x; return x / max(1e-3, np.abs(x).max()) * .8, sr


async def say(http, gate, text, m, v, slow):
    """Azure — напрямую, там 20 запросов в минуту. Слово — с точкой: иначе голоса обрывают конец."""
    if m == AZ: return trim((await batch.read(http, v, [text], speech.RATE[-2][0] if slow else "0%", 24000))[0][1], 24000)
    said = text[0].upper() + text[1:] + ("" if text[-1] in ".!?" else ".")
    async with gate: p = [x async for x in (speech.speak(http, said, m, v, -2 if slow else 0) if v in speech.EL_VOICES or m != E else speech._speak(http, said, m, v, -2 if slow else 0, models.OR))]
    return trim(np.frombuffer(b"".join(c for _, c in p), np.int16), p[0][0])


def clean(a, x, sr, text, rivals=()):
    """(худший уровень, средний) звуков образца. Ближе к паре, чем к своему слову, — образец негоден."""
    w = soxr.resample(x, sr, 16000).astype(np.float32); w = np.concatenate([np.zeros(3200, np.float32), w, np.zeros(3200, np.float32)]); f = R.pxeus().layers(w)
    r = a(w, text, False, f); z = [min(p["level"], 100 if p["long"] is None else p["long"]) for q in r["words"] for p in q["phones"]] + [q["beat"] for q in r["words"] if q["beat"] is not None]
    if not z: return 0, 0
    if rivals:
        ids = lambda t: [a.at[p] + 1 for _, ps in a.L.phonemize(t) for p in ps]
        lp = R.hear(f, a.L.CODE); own = ids(text); ll = S.rescore(lp, own, S.align(lp, own), [(0, len(own) - 1, [own, *map(ids, rivals)])])[0]
        if ll[0] - max(ll[1:]) < 1.5: return 0, 0
    return min(z), sum(z) / len(z)


async def voices(http, gate, a, code):
    W = [t for t in dict.fromkeys(t for t, *_ in tasks(code)[0]) if " " not in t and "\u0301" not in t]; W = W[::max(1, len(W) // 20)][:20]
    V = [(v[0], v[1], v[2]) for v in models.VOICES[code].values() if "gemini" not in v[0] and "heygen" not in v[0]] + [(E, v, v) for v in ("adam", "alice", "jessica", "liam", "matilda", "brian", "laura", "daniel")] + [(AZ, v, v) for v in AZURE[code]]
    async def one(m, v, n):
        z = await asyncio.gather(*(say(http, gate, t, m, v, False) for t in W), return_exceptions=True) if m != AZ else [trim(x, 24000) for _, x in await batch.read_all(http, v, W, "0%", 24000)]; ok = [(clean(a, *x, t), t) for x, t in zip(z, W) if not isinstance(x, Exception)]; bad = [e for e in z if isinstance(e, Exception)]
        print(*(f"{np.mean([c[1] for c, _ in ok]):5.1f} средний, чисто {np.mean([c[0] >= 60 for c, _ in ok]):4.0%}  {m} {v} {n}", "спорные:", *[t for c, t in ok if c[0] < 60][:8]) if ok else ("не вышло", m, v), f"сбоев {len(bad)} {bad[0]}"[:90] if bad else "", flush=True)
    await asyncio.gather(*(one(*v) for v in dict.fromkeys(V)))


async def main():
    code = sys.argv[1]; a = assess.Assessor(code); J, rival = tasks(code); gate = asyncio.Semaphore(8); t0 = time.time(); api.meter.set(cost := dict(usd=0.0))
    if "--check" in sys.argv:
        z = []
        for t, v, s in J:
            if (f := drills.sample(code, t, v, s)).exists():
                x, sr = sf.read(str(f), dtype="float32"); z.append((clean(a, x, sr, t, () if s else rival.get(t, ())), t, v, s, f))
        bad = sorted(q for q in z if q[0][0] < 60); print(code, f"проверено {len(z)} из {len(J)}, средний уровень {np.mean([q[0][1] for q in z]):.0f}, сомнительных {len(bad)}:", *[f"{t} v{v}{' медленно' if s else ''} {c[0]}" for c, t, v, s, _ in bad], sep="\n  ")
        if "--drop" in sys.argv: [q[4].unlink() for q in bad]
        return
    async with httpx.AsyncClient(timeout=60) as http:
        if "--voices" in sys.argv: await voices(http, gate, a, code); print(f"${cost['usd']:.3f}, {time.time() - t0:.0f} с"); return
        who = lambda t, v: (c := MARKED if "\u0301" in t else CAST[code])[v:v + 1] + tuple(x for x in c[2:] + c[:2] if x != c[v])
        F = {drills.sample(code, *j) for j in J}; old = set(next(iter(F)).parent.glob("*.ogg")) - F; [f.unlink() for f in old]; print(code, f"лишних убрано {len(old)}")
        J = [j for j in J if not drills.sample(code, *j).exists()]; ready = {}                    # у Azure сразу просим всё, что понадобится: по 18 штук в запросе
        for v, s in {(v, s) for t, v, s in J}:
            if CAST[code][v][0] == AZ: ready |= {(CAST[code][v][1], t, s): trim(x, 24000) for t, x in await batch.read_all(http, CAST[code][v][1], [t for t, w, q in J if (w, q) == (v, s) and "\u0301" not in t], speech.RATE[-2][0] if s else "0%", 24000)}
        done, bad = [], []
        async def make(t, v, s):
            best = None
            for m, k in who(t, v):
                for _ in range(2):
                    try: x, sr = ready.pop((k, t, s), None) or await say(http, gate, t, m, k, s)
                    except Exception: continue
                    c = clean(a, x, sr, t, rival.get(t, ()))
                    if best is None or c > best[0]: best = c, x, sr
                    if c[0] >= 70: break
                if best and best[0][0] >= 70: break
            if best is None or best[0][0] < 35: bad.append((t, v, s, best and best[0])); return
            f = drills.sample(code, t, v, s); f.parent.mkdir(parents=True, exist_ok=True); f.write_bytes(audio.opus(best[1], best[2])); done.append(best[0])
        await asyncio.gather(*(make(*j) for j in J)); print(code, f"записано {len(done)} из {len(J)}, чистых {np.mean([c[0] >= 70 for c in done]) if done else 0:.0%}, ${cost['usd']:.2f}, {time.time() - t0:.0f} с; не вышло:", *[f"{t} v{v}{' медленно' if s else ''} {b}" for t, v, s, b in bad][:40], sep="\n  ", flush=True)
asyncio.run(main())
