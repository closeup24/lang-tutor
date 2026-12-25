"""Верно ли ставят ударения голоса, которыми говорит репетитор: читают фразы носителей, слушает наш разбор.   python lab/voices.py [фраз]"""
import random, sys
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "lab")
from cases import E, get, path
from exam import layers
from feats import fleurs
from report import save
from tutor import assess, audio
N = int(sys.argv[1]) if len(sys.argv) > 1 else 24
V = {"MAI Voice 2.1 Flash": ("microsoft/mai-voice-2.1-flash", "ru-RU-Masha:MAI-Voice-2.1-Flash"), "MAI Voice 2.1": ("microsoft/mai-voice-2.1", "ru-RU-Masha:MAI-Voice-2.1"), "ElevenLabs v4 Turbo": (E, "sarah")}
T = sorted({t for _, t, *_ in fleurs("ru", "dev", 3, 9)}); random.seed(5); T = random.sample(T, N); a = assess.Assessor("ru"); out = []
with ThreadPoolExecutor(12) as ex: list(ex.map(get, [(*v, t) for v in V.values() for t in T]))
for n, v in V.items():
    bad, k = [], 0
    for t in T:
        p = path(*v, t); r = a(audio.load(p), t, False, layers(p)); k += sum(len([q for q in w["phones"] if q["want"] in a.L.VOWELS]) > 1 for w in r["words"])
        bad += [f"{w['text']} (слог {w['stress']['heard']} вместо {w['stress']['want']})" for w in r["words"] if w["stress"] and w["stress"]["verdict"] == "error"]
    print(f"{n:22} ударение не там: {len(bad)} из {k} слов ({len(bad)/k:.1%})", bad, flush=True); out.append([n, len(bad), k])
save("ru", "voices", out)
