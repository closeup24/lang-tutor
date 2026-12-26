"""Живость голоса: одну фразу читают кандидат и ElevenLabs, слушатель (Gemini) вслепую выбирает, кто больше похож на живого носителя.   python lab/alive.py [ru cs …]

Рейтинг Artificial Analysis не говорит, на каких языках слушали, поэтому проверяем на своих. Слушатель — машина: последнее слово за твоими ушами («Проба голоса» на странице).
"""
import base64, collections, json, random, sys, time
from concurrent.futures import ThreadPoolExecutor
import httpx, numpy as np
from tutor import OUT, api, audio
from tutor.models import E4, MF
SAY = {"ru": ["Слушай, а ведь ты прав, я бы тоже туда не поехала!", "Ну и что он тебе ответил, интересно?", "Ой, это же надо было так попасть, прямо под дождь."],
       "uk": ["Слухай, а ти ж маєш рацію, я б теж туди не поїхала!", "Ну і що він тобі відповів, цікаво?", "Ой, це ж треба було так потрапити, просто під дощ."],
       "cs": ["Hele, máš vlastně pravdu, já bych tam taky nejela!", "No a co ti na to řekl, to by mě zajímalo?", "Jé, to je smůla, zrovna když začalo pršet."],
       "en": ["You know what, you're right, I wouldn't have gone there either!", "So what did he say to that, I'm curious?", "Oh no, what bad luck, right when it started raining."],
       "es": ["Oye, pues tienes razón, ¡yo tampoco habría ido!", "¿Y qué te contestó él?, tengo curiosidad.", "Ay, qué mala suerte, justo cuando empezó a llover."]}
LOC = dict(ru="ru-RU", uk="uk-UA", cs="cs-CZ", en="en-US", es="es-MX"); NAME = dict(ru="русском", uk="украинском", cs="чешском", en="английском", es="испанском")
same = lambda v: {c: v for c in SAY}
CAND = {E4: same("sarah"), "elevenlabs/eleven-v3-conversational": same("sarah"), MF: {"ru": "ru-RU-Masha:MAI-Voice-2.1-Flash", "cs": "cs-CZ-Harper:MAI-Voice-2.1-Flash", "uk": None, "en": "en-US-Olivia:MAI-Voice-2.1-Flash", "es": "es-MX-Valeria:MAI-Voice-2.1-Flash"}, "mistralai/voxtral-mini-tts-3-1": same("gb_jane_neutral"), "fish-audio/s3-pro": same(None), "fish-audio/drama-3": same(None),
        "speechify/simba-3.5": same("beatrice_32"), "google/gemini-3.8-flash-tts": same("Kore"), "google/gemini-3.8-flash-lite-tts": same("Kore"), "qwen/qwen-audio-3.1-tts-plus": same("longanhuan_v3.1"), "inworld/inworld-tts-2": dict(ru="Svetlana", uk="Oksana", cs="Katarina", en="Abby", es="Lupita"),
        "bytedance-seed/seed-tts-3-0": same("multi_female_skye_v3_uranus_bigtts"), "x-ai/grok-voice-tts-1.0": same("eve"), "assemblyai/assemblyai-tts-1-1": same("aai-audrey"), "heygen/heygen-voice-1": same("nadine")}
D = OUT / "alive"; D.mkdir(exist_ok=True); JUDGE = "google/gemini-3.8-flash"
file = lambda m, c, i: D / f"{m.split('/')[1]}_{c}{i}.wav"
def fetch(j):
    m, c, i = j; f = file(*j); v = CAND[m][c]
    if f.exists(): return
    b = {"model": m, "input": SAY[c][i], "response_format": "pcm"} | ({"voice": v} if v else {}); t = time.time(); first = None; d = b""
    try:
        with httpx.stream("POST", api.URL + "/audio/speech", headers=api.headers(), json=b, timeout=40) as r:
            if r.status_code != 200: return f"{m} {c}: {r.status_code} {r.read().decode()[:140]}"
            ct = r.headers.get("content-type", ""); sr = int(ct.split("rate=")[1].split(";")[0]) if "rate=" in ct else 24000
            for x in r.iter_bytes(4800): first = first or time.time() - t; d += x
        f.write_bytes(audio.wav_bytes(np.frombuffer(d[:len(d) // 2 * 2], np.int16).astype(np.float32) / 32768, sr)); f.with_suffix(".sec").write_text(str(round(first, 2)))
    except Exception as e: return f"{m} {c}: {e!r}"[:160]
Q = """Две записи одной фразы на {l} языке. Кто звучит как живой человек, для которого этот язык родной, в дружеской беседе: живая интонация, естественный ритм, верные ударения, без акцента и механичности?
Ответь строго JSON: {{"better": 1 или 2, "accent1": 0-3, "accent2": 0-3, "robot1": 0-3, "robot2": 0-3}} — accent: 0 нет акцента, 3 сильный; robot: 0 живой человек, 3 робот."""
def judge(j):
    m, c, i, flip = j; a = [file(m, c, i), file(E4, c, i)][:: -1 if flip else 1]
    if not all(x.exists() for x in a): return
    try:
        r = api.post("/chat/completions", {"model": JUDGE, "max_tokens": 1200, "reasoning": {"effort": "low"}, "usage": {"include": True}, "messages": [{"role": "user", "content": [{"type": "text", "text": Q.format(l=NAME[c])}, *({"type": "input_audio", "input_audio": {"data": base64.b64encode(x.read_bytes()).decode(), "format": "wav"}} for x in a)]}]}).json()
        api.count(r.get("usage")); t = r["choices"][0]["message"]["content"]; d = json.loads(t[t.index("{"):t.rindex("}") + 1]); k = 2 if flip else 1
        return m, c, int(d["better"]) == k, d[f"accent{k}"], d[f"robot{k}"], d[f"accent{3 - k}"], d[f"robot{3 - k}"]
    except Exception as e: return f"слушатель: {e!r}"[:120]
if __name__ == "__main__":
    L = sys.argv[1:] or list(SAY)
    with ThreadPoolExecutor(16) as ex:
        J = [(m, c, i) for m, v in CAND.items() for c in L for i in range(3) if v[c] or m.startswith("fish")]; print(*sorted({x for x in ex.map(fetch, J) if x}), sep="\n")
        R = list(ex.map(judge, [(m, c, i, (n + i) % 2) for n, (m, c, i) in enumerate(J) if m != E4]))
    print(*{x for x in R if isinstance(x, str)}, sep="\n"); T = collections.defaultdict(list)
    for x in R:
        if isinstance(x, tuple): T[x[0], x[1]].append(x[2:])
    print(f"{'':38}" + "".join(f"{c:>18}" for c in L) + "     всего  первый звук")
    for m in sorted(CAND, key=lambda m: -np.mean([y[0] for (k, _), z in T.items() if k == m for y in z] or [0])):
        z = [y for c in L for y in T[m, c]]; sec = [float(f.read_text()) for f in D.glob(m.split("/")[1] + "_??[0-9].sec")]
        print(f"{m:38}" + "".join(f"{sum(y[0] for y in T[m, c])}/{len(T[m, c])} а{np.mean([y[1] for y in T[m, c]]):.1f} р{np.mean([y[2] for y in T[m, c]]):.1f}".rjust(18) if T[m, c] else " " * 17 + "—" for c in L) + (f"   {np.mean([y[0] for y in z]):.0%}" if z else "   эталон") + f"   {np.median(sec):.2f} с" if sec else "")
    e = [y[3:] for z in T.values() for y in z]; print(f"у эталона: акцент {np.mean([x[0] for x in e]):.2f}, робот {np.mean([x[1] for x in e]):.2f}; потрачено ${api.spent['usd']:.3f}")
    json.dump({f"{m}|{c}": z for (m, c), z in T.items()}, open(OUT / "alive.json", "w"))
