"""Выдуманные данные для tests/pages.mjs: беседы за 14 дней, слова с записями, тренировка с «было и стало». Запуск — с LT_HOME: новая папка."""
import os
import time

import numpy as np

from tutor import drills, store

if not os.environ.get("LT_HOME") or (store.HOME / "tutor.sqlite3").exists():
    raise SystemExit("Укажи в LT_HOME новую папку: выдуманное не должно смешаться с настоящими беседами.")

DAY, now = 86400, int(time.time())
wav = np.random.default_rng(0).normal(0, .02, 24000).astype(np.float32)
f = store.folder(u := store.owner()["id"], "ru", "cs"); store.prefs("user", u, {"pair": "ru-cs", "adopted": 1})      # adopted — журнал первой версии с этого ПК сюда не переезжает


def heard(*words: str, bad=()) -> dict:
    """Итог разбора: слова из bad — с ошибкой."""
    w = [dict(text=t, score=40 if t in bad else 100, start=i / 2, end=i / 2 + .4,
              phones=[dict(want="h", heard="ɡ" if t in bad else "h", verdict="error" if t in bad else "ok", level=30 if t in bad else 95, start=i / 2, end=i / 2 + .4)]) for i, t in enumerate(words)]
    return dict(text=" ".join(words), words=w, score=round(sum(x["score"] for x in w) / len(w)),
                issues=[dict(i=i, word=t, text="нужно h, прозвучало g", red=True, level=30, kind="sound", want="h", heard="ɡ") for i, t in enumerate(words) if t in bad])


def say(talk: str | None, r: dict, sid: str, at: int, **more) -> str:
    return store.add(f, talk, dict(lang="cs", mode="fix", pick=1, rate=0, level="A2", heard=r["text"], text=r["text"], issues=r["issues"], result=r,
                                   said="Aha! A co Brno?", fix=0, after=0, notes="", models={}, ms={"распознавание": 500, "всё": 2000}, usd=.007) | more, wav, sid, at)[0]


for d in range(13, -1, -1):
    t = say(None, heard("Praha", "je", "hezká", bad=["Praha"] if d > 5 else []), f"s{d}", now - d * DAY - 600)
    say(t, heard("dobrý", "den", bad=["den"] if d % 3 == 0 else []), f"s{d}", now - d * DAY - 599)
for n, (w, tr) in enumerate((("Praha", "Прага"), ("den", "день"), ("káva", "кофе"), ("hrad", "замок"), ("řeka", "река"), ("chléb", "хлеб"), ("dobrý", "добрый"))):
    say(None, heard(w), f"w{n}", now - 3600 + n); store.tell(f, store.add_word(f, w)["id"], dict(translation=tr))
s = next(iter(drills.book("cs").values()))
for n, level in enumerate((42, 58, 86)):      # первая попытка хуже последней — есть что показать в «Было и стало»
    say("drill-" + time.strftime("%Y-%m-%d", time.localtime(now - (5 - n) * DAY)), heard(s["steps"][-1]["text"]), "", now - (5 - n) * DAY, mode="sound", drill=s["id"], level=level, said="", ms={}, usd=0)
print("слов", len(store.words(f)), "бесед", len(store.talks(f)), "«было и стало»", len(drills.then(f)))
