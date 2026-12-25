"""Не противоречит ли образец разбору: читает ли голос фразы страницы так, как мы требуем от ученика.   python lab/samples.py ru"""
import sys
sys.path.insert(0, "lab")
import server
from cases import fetch, path
from exam import layers
from tutor import assess, audio, coach
c = sys.argv[1]; a = assess.Assessor(c); J = [(*v[:2], t) for v in server.VOICES[c].values() for t in server.PHRASES[c]]; fetch(J); bad = 0
for v in server.VOICES[c].values():
    for t in server.PHRASES[c]:
        p = path(*v[:2], t); q = [i for i in coach.issues(a(audio.load(p), t, False, layers(p)), c) if i["red"]]; bad += bool(q)
        if q: print(f"{v[2]:26} {t}  →", "; ".join(f"{i['word']}: {i['text']}" for i in q))
print(f"{c}: образцов {len(J)}, с красной пометкой {bad}")
