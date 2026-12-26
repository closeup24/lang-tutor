"""Журнал одним текстом: беседы, тренировки и карточки. Читает человек или агент, чтобы понять, где репетитор ошибся.

python -m tutor.diary     весь журнал: out/journal.txt; на сайте — журнал хозяина, прямо на экран
"""
import json
import os
import time
from datetime import datetime
from zoneinfo import ZoneInfo

from . import OUT, coach, store

GUIDE = """Как читать. «Ученик» — слова, как их услышала машина; «понято как» — что он, скорее всего, имел в виду. Число у ошибки — серьёзность от 0 до 100; «скрыта» — ученик её не видел, придирчивость ниже. Поправка репетитора — в [скобках]. Секунды — от конца фразы до готовности шага.
Строки с «!!» — отметки ученика: «не то» — плохой ответ, «зря» — лишняя поправка, «пропустил ошибку» — разбор её не заметил.
Голоса в файле нет: «запись 57» — номер, под которым он лежит на сервере."""
STEPS = dict(talk="собеседник", voice="голос", stt="слова", guess="догадка")
DAYS = dict(drill="Тренировка", card="Карточки")      # такие «беседы» копятся по дням


def clock(tz: str = ""):
    """Часы того, кто просит: пояс называет его браузер, без него — пояс этого компьютера."""
    try:
        z = ZoneInfo(tz) if tz else None
    except (LookupError, ValueError, OSError):
        z = None
    return lambda at, f="%d.%m.%Y %H:%M": datetime.fromtimestamp(at, z).strftime(f)


def setup(t: dict) -> str:
    """Настройки реплики одной строкой."""
    m, k = t.get("models") or {}, t["mode"]
    return ", ".join(filter(None, (f"режим «{coach.MODES.get(k, [k])[0]}»" + (f" ({coach.SCENES[t['scene']]['name']})" if t.get("scene") in coach.SCENES else ""), f"придирчивость «{coach.PICKS[t['pick']]}»" if "pick" in t else "",
                                   f"уровень {t['level']}" if t.get("level") else "", f"темп {t['rate']:+d}" if t.get("rate") else "", *(f"{n} {m[s].split('/')[-1]}" for s, n in STEPS.items() if m.get(s)))))


def issues(t: dict) -> list[str]:
    return [f"{'ошибка' if i['red'] else 'возможно'} {i.get('bad', '?')}{', скрыта' if i.get('level', 0) > t.get('pick', 3) else ''}: {i['word']} — {i['text']}" for i in t.get("issues", ())]


def sounds(r: dict) -> str:
    """Каждый звук и его чистота (через черту — чистота долготы)."""
    one = lambda p: f"{p['want']} {p.get('level', '?')}" + (f"/{p['long']}" if p.get("long") is not None else "") + (f"→{p['heard']}" if p["verdict"] != "ok" else "")
    return "; ".join(w["text"] + ": " + ", ".join(map(one, w["phones"])) + (f", ударение {w['beat']}" if w.get("beat") is not None else "") for w in r["words"])


def turn(t: dict, when) -> list[str]:
    """Реплика ученика и ответ на неё."""
    r, said, a, n = t.get("result") or {}, t.get("said", ""), t.get("after", 0), t.get("fix", 0); out = []; at = f"{when(t['at'], '%H:%M:%S')}, запись {t['id']}"; marks = {m["mark"] for m in t["marks"]}
    if t.get("heard"):
        out.append(f"**{t['n']}. Ученик** ({at}): {t['heard']}")
        if t.get("cut") is not None:
            out.append(f"- перебил прошлый ответ, успев услышать предложений: {t['cut']}")
        if t["text"] != t["heard"]:
            out.append(f"- понято как: {t['text']}")
        out += ["- " + i for i in issues(t)]
        if r.get("words"):
            out.append(f"- точность {r['score']} из 100")
            if marks & {"зря", "пропустил ошибку"}:   # о разборе спорят — показываем его целиком
                out.append("- звуки: " + sounds(r))
        if t.get("set"):
            out.append("- просьба голосом выполнена: " + json.dumps(t["set"], ensure_ascii=False))
    out.append(("**Репетитор**" if t.get("heard") else f"**{t['n']}. Репетитор** ({at})") + ": " + (((said[:a] + f"[{said[a:a + n].strip()}] " if n else "") + said[a + n if n else 0:].strip()) or "(ответа нет)"))
    if t.get("notes"):
        out.append("- перевод: " + " / ".join(filter(None, map(str.strip, t["notes"].splitlines()))))
    out += [f"- сбой: {e}" for e in t.get("errors", ())] + [f"- !! {m['mark']}" + (f": {m['word']}" if m["word"] else "") for m in t["marks"]]
    return out + [f"- {', '.join(f'{k} {v / 1000:.1f} с' for k, v in t.get('ms', {}).items())}; ${t.get('usd', 0):.4f}", ""]


def attempt(t: dict, when) -> str:
    """Попытка в тренировке или карточка вслух."""
    what = f"звук «{t['drill']}» в «{t['text']}»: {t['level']}" if "drill" in t else f"«{t['text']}»: {t['result']['score']}"
    return f"- {when(t['at'], '%H:%M:%S')} {what} из 100" + "".join("; " + i for i in issues(t)) + f" (запись {t['id']})"


def text(f: dict, talk: str, when=None) -> str:
    """Одна беседа — или все попытки одного дня."""
    when = when or clock(); z = store.read(f, talk); pair = f"{f['native']} → {f['target']}"
    if kind := DAYS.get(talk.partition("-")[0]):
        return "\n".join([f"## {kind} {when(z[0]['at'], '%d.%m.%Y')} ({pair})", "", *(attempt(t, when) for t in z), ""])
    out = [f"## Беседа {when(z[0]['at'])} ({pair})", ""]; was = ""
    for t in z:
        if (now := setup(t)) != was:
            out += [f"{'Теперь' if was else 'Настройки'}: {now}.", ""]; was = now
        out += turn(t, when)
    return "\n".join(out)


def export(user: int, f: dict | None = None, talk: str = "", tz: str = "") -> dict:
    """Всё, что человек сказал вслух, во всех его папках, свежее сверху; с talk — одна беседа папки f."""
    when = clock(tz); F = [f] if talk else store.folders(user); n = dict(talks=0, turns=0, drill=0, card=0); z = []
    for g in F:
        for x in store.q("select talk, min(at) at, count(*) n from turn where folder=? group by talk", g["id"]):
            if not talk or x["talk"] == talk:
                k = x["talk"].partition("-")[0]; z.append((x["at"], g, x["talk"])); n["talks"] += k not in DAYS; n[k if k in DAYS else "turns"] += x["n"]
    if not z:
        raise FileNotFoundError(talk) if talk else store.Refused("Пока пусто: поговори с репетитором или потренируй звук")
    own = [f"Свои указания собеседнику ({g['native']} → {g['target']}): {s}" for g in F if (s := store.prefs("folder", g["id"]).get("own", "").strip())]; v = os.environ.get("LT_COMMIT", "")[:7]
    head = ["# Репетитор произношения: журнал", "", f"Собран {when(time.time())}{f', версия {v}' if v else ''}. Бесед: {n['talks']}, реплик в них: {n['turns']}, попыток в тренировке: {n['drill']}, карточек вслух: {n['card']}.", "", GUIDE, *own, ""]
    return n | dict(text="\n".join(head + [text(g, k, when) for _, g, k in sorted(z, key=lambda x: -x[0])]))


if __name__ == "__main__":
    s = export((store.chief() if store.SITE else store.owner())["id"])["text"]
    if store.SITE:
        print(s)
    else:
        (g := OUT / "journal.txt").write_text(s, encoding="utf8"); print(g)
