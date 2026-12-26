"""Тренировка звуков: чему учим (tutor/drills/<язык>.txt), насколько звук вышел и что делать дальше. Считает только наш слух: ни ключей, ни денег.

uv run python -m tutor.drills        проверить упражнения: в каждом слове отмеченные буквы и правда звучат нужным звуком
"""
import hashlib
import json
import re
import time
from bisect import bisect_left
from functools import lru_cache
from pathlib import Path

from . import LANGS, MODELS, coach, lang, store
from .assess import CLEAN

BOX = Path(__file__).with_name("drills")
MOUTH = {m: set(s.split()) for m, s in dict(
    dental="t d n", alveolar="s z ts dz", post="ʃ ʒ tʃ dʒ", retro="ʂ ʐ ɹ ɚ", palatal="c ɟ ɲ j ʝ ɕ tɕ", velar="k ɡ x ŋ ɣ", glottal="h ɦ", interdental="θ ð", labiodental="f v", lips="p b m o ɔ oʊ oː", rounded="w u uː aʊ",
    trill="r r̝", tap="ɾ", lateral="l", **{"open-front": "a æ ɛ e aː ɛː eɪ aɪ", "open-back": "ɑ ʌ ə", "close-front": "i ɪ iː", "close-back": "ɨ ʊ"}).items()}
DEAF = set("p t k f s ʃ ʂ ɕ x ts tʃ tɕ θ h c".split())
VOICES = 4                                             # сколько голосов читают пары «на слух»
KIND = {".": "part", "-": "word", "=": "phrase"}


def mouth(p: str) -> str:
    p = p.lstrip("ˈ"); return "palatal" if p[-1] == "ʲ" else next((m for m, s in MOUTH.items() if p in s), "")


@lru_cache
def book(code: str) -> dict[str, dict]:
    """Все звуки языка: буква → что звучит, как сделать, слова, пары на слух."""
    out, s = {}, None
    for l in (BOX / f"{code}.txt").read_text(encoding="utf8").splitlines():
        if not l.strip() or l[0] == ";":
            continue
        t, *x = (y.strip() for y in l[1:].split("|"))
        if l[0] == "#":
            kind = "length" if x[0][0] == "~" else "stress" if x[0] == "stress" else "sound"
            s = out[t] = dict(id=t, letter=t, kind=kind, phones=re.split(r"[ +]+", x[0].strip("~ ")), seq="+" in x[0], mouth=x[1], tip=x[3], heard={}, steps=[], ear=[], **{"as": x[2]})
        elif l[0] == ">":
            for p in t.split():
                s["heard"][p] = dict(letter=x[0], mouth=mouth(p), tip=x[1])
        elif l[0] == "~":
            a, b = t.split(" / "); s["ear"].append(dict(a=a, b=b, tr=x[0] if x else ""))
        else:
            plain, hits = "", []
            for y in re.split(r"(\[[^\]]+\])", t):
                if y[:1] == "[":
                    hits.append([len(plain), len(plain) + len(y) - 2])
                plain += y.strip("[]")
            s["steps"].append(dict(text=plain, kind=KIND[l[0]], tr=x[0] if x else "", hit=hits[0], hits=hits))
    for s in out.values():                             # какими буквами звук пишется: понадобится для чужих слов
        s["spell"] = sorted({z["text"][a:b].lower() for z in s["steps"] for a, b in z["hits"]}, key=lambda x: -len(x))
    return out


def spots(L, s: dict, ps: list[str]) -> list[list[int]]:
    """Где в слове живёт этот звук: номера звуков. Обычно по одному, а «ou» и украинское «щ» — это два звука подряд (в упражнениях «o+u»)."""
    q = [L.FOLD.get(p, p) for p in ps]; n = len(s["phones"])
    return [list(range(i, i + n)) for i in range(len(q) - n + 1) if q[i:i + n] == s["phones"]] if s["seq"] else [[i] for i, p in enumerate(q) if s["kind"] == "stress" and p[0] == "ˈ" or p in s["phones"]]


def aim(code: str, s: dict, text: str) -> dict | None:
    """Прицел тренировки для разбора: где этот звук и на что его обычно подменяют. Здесь подмена — ошибка, даже если в беглой речи так говорят и носители."""
    if s["kind"] != "sound":
        return None
    x = next((x for x in s["steps"] if x["text"] == text), None); return dict(id=s["id"], at={q[:2] for q in places(code, s, text, x and x["hits"])}, to=list(s["heard"]))


def places(code: str, s: dict, text: str, hits: list | None = None) -> list[tuple[int, int, list]]:
    """Где в тексте этот звук: [(слово, номер звука в нём, буквы [начало, конец])]. hits — буквы, отмеченные в упражнении; без них берём все."""
    keep = [i for i, c in enumerate(text) if c != "\u0301"] + [len(text)]; low = "".join(text[i] for i in keep[:-1]).lower()      # знак ударения — не буква: ищем без него
    L = lang(code); out = []; at = 0; hits = hits and [[bisect_left(keep, x) for x in h] for h in hits]
    for n, (w, ps) in enumerate(L.phonemize(text)):
        a = low.find(w.lower(), at); at = a + len(w) if a >= 0 else at; group = {g[0]: g for g in spots(L, s, ps)}; cand = list(group); got = []
        if a < 0 or not cand:
            continue
        if s["kind"] == "stress" and sum(p in L.VOWELS for p in ps) < 2:
            continue
        near = lambda i, span: abs((sum(span) / 2 - a) / len(w) - (i + .5) / len(ps))
        if hits is not None:
            mine = [h for h in hits if a <= h[0] < a + len(w)]
            got = list(zip(cand, mine)) if len(mine) == len(cand) else [(min(cand, key=lambda i: near(i, h)), h) for h in mine]
        else:
            spans = [[m.start(), m.end()] for k in s["spell"] for m in re.finditer(re.escape(k), low) if a <= m.start() < a + len(w)] or [[a, a + len(w)]]
            got = [(i, min(spans, key=lambda h: near(i, h))) for i in cand]
        out += [(n, j, h) for i, h in got for j in group[i]]
    return [(n, i, [keep[a], keep[b]]) for n, i, (a, b) in out]


def of(code: str, issue: dict) -> str | None:
    """Какой тренировкой лечится пометка разбора."""
    want = lang(code).FOLD.get(issue["want"], issue["want"]) if issue["kind"] != "stress" else ""
    kind = issue["kind"] if issue["kind"] in ("stress", "length") else "sound"; z = [s for s in book(code).values() if s["kind"] == kind and (kind == "stress" or want in s["phones"] and (not s["seq"] or places(code, s, issue["word"])))]
    return next((s["id"] for s in z if hint(lang(code), s, issue["heard"])), z[0]["id"] if z else None)


def steps(code: str, s: dict, word: str = "") -> list[dict]:
    """Лесенка: часть слова → слова → фразы. word — слово из поправки, с него и начинаем."""
    out = [{k: v for k, v in x.items() if k != "hits" and v != ""} for x in s["steps"]]
    if word and (p := places(code, s, word)):
        out = [x for x in out if x["text"].lower() != word.lower()]; out.insert(0, dict(text=word, kind="word" if " " not in word.strip() else "phrase", hit=p[0][2]))
    return out


def sample(code: str, text: str, v: int = 0, slow: bool = False) -> Path:
    """Файл с образцом: v — голос (чётные женские, нечётные мужские; слова читают два, пары — VOICES). Записывает их tools/samples.py."""
    return MODELS / "voice" / code / (hashlib.sha1(f"{text.strip().lower()}|{v}|{int(slow)}".encode()).hexdigest()[:16] + ".ogg")


FAR, BETTER = 14, 6                                    # «сказано другое»: так далеко от просьбы не бывает ни у носителей, ни у учеников (lab/other_word.py)
NOTHING = dict(level=None, got=False, heard="", tip="", good="", others=[], unsure=True)


def off(r: dict, usual: bool = False) -> str:
    """Почему попытку судить нельзя: quiet — почти ничего не слышно, other — прозвучало другое слово. usual — это обычная подмена звука, её судим."""
    v = [p["level"] for w in r["words"] for p in w["phones"]]; n = len(r["heard"].split()) if "heard" in r else len(v)
    if not v or not n:
        return "quiet"
    return ("quiet" if n * 3 < len(v) else "other") if r.get("rival", -99) > BETTER or not usual and (r.get("gap", 0) > FAR or sum(x < 30 for x in v) > .5 * len(v)) else ""


def hint(L, s: dict, heard: str | int) -> dict | None:
    """Подсказка под то, что послышалось; ударный гласный и безударный — одна и та же ошибка. У ударения послышался слог — его номер."""
    heard = str(heard); k = L.FOLD.get(heard, heard); return next((s["heard"][x] for x in (heard, k, k.lstrip("ˈ"), "ˈ" + k) if x in s["heard"]), None)


def judge(code: str, s: dict, text: str, r: dict) -> dict:
    """Попытка → уровень звука, что вышло вместо него и что изменить. Судим худшее из отмеченных мест."""
    L = lang(code); x = next((x for x in s["steps"] if x["text"] == text), None); P = [q for q in places(code, s, text, x and x["hits"]) if q[0] < len(r["words"])]
    every = [p["level"] for w in r["words"] for p in w["phones"]]; near = {(w, i): q for w, i, *q in r.get("aim", ())}; usual = {x.lstrip("ˈ") for x in s["heard"]}
    known = any(near.get((w, i), [100])[0] < 55 and r["words"][w]["phones"][i]["heard"].lstrip("ˈ") in usual for w, i, _ in P)      # «мил» вместо «мыл»: другие все три звука, но это обычная подмена
    if why := off(r, known) or not P and "quiet":
        return NOTHING | dict(why=why)
    def look(w, i):
        """(уровень, звук, что вместо него). Решает прицел; общая мерка вмешивается, если прозвучало что-то совсем другое."""
        W = r["words"][w]; p = W["phones"][i]
        if s["kind"] == "stress": return W["beat"] if W.get("beat") is not None else 97, p, str((W["stress"] or {}).get("heard", ""))
        if s["kind"] == "length" and p.get("long") is not None: return p["long"], p, L.PAIR.get(p["want"], "")
        any_ = p["level"], p, p["heard"] if p["verdict"] != "ok" and p["kind"] != "length" else ""; a = near.get((w, i))
        return (a[0], p, a[1]) if a and a[0] <= (p["level"] if p["level"] < 55 or p["want"] in L.ASK else 100) else any_
    lv, p, heard, w = min(((*look(w, i), w) for w, i, _ in P), key=lambda q: q[0]); W = r["words"][w]; got = lv >= CLEAN; heard = "" if got else heard
    h = hint(L, s, heard)
    others = [dict(letter=L.LETTER.get(i["want"], i["want"]) if i["kind"] != "stress" else "ударение", text=i["text"], word=i["word"], bad=i["bad"]) for i in r.get("issues", []) if i["level"] <= 1 and not (i["i"] == w and i["want"] == p["want"])]
    tip = "" if got else h["tip"] if h else f"Послышалось «{L.LETTER.get(heard, heard)}». {s['tip']}" if heard and heard != "∅" and s["kind"] == "sound" else "Звук пропал. " + s["tip"] if heard == "∅" else s["tip"]
    return dict(level=lv, got=got, heard=heard, letter=(h["letter"] if h else L.LETTER.get(heard, heard) if s["kind"] == "sound" else ""), mouth=h["mouth"] if h else mouth(heard) if heard else "", tip=tip,
                good="" if others else "Остальные звуки верные" if len(every) > 1 else "", others=others[:3], unsure=False, **{"from": round(max(0, p["start"] - .03), 3), "to": round(p["end"] + .03, 3)})


# ---------- кто как продвинулся ----------
def levels(code: str, r: dict) -> dict[str, list[int]]:
    """Все звуки одной реплики → уровни по нашим упражнениям."""
    L = lang(code); out = {}
    for s in book(code).values():
        for w in r["words"]:
            if s["kind"] == "stress":
                z = [w["beat"]] if w.get("beat") is not None else []
            else:
                z = [q for g in spots(L, s, [p["want"] for p in w["phones"]]) if None not in (q := [w["phones"][i].get("long" if s["kind"] == "length" else "level") for i in g]) and (q := min(q)) is not None]
            if z:
                out.setdefault(s["id"], []).extend(z)
    return out


def board(f: dict) -> list[dict]:
    """Все звуки с уровнями; первыми — те, что пора тренировать."""
    now = time.time(); have = store.sounds(f); out = []
    for n, s in enumerate(book(f["target"]).values()):
        w = next((x for x in s["steps"] if x["kind"] == "word"), s["steps"][0]); x = have.get(s["id"], {}); lv = x.get("level"); hard = lv is not None and x["n"] > 2 and lv < CLEAN
        rank = 0 if hard and x["due"] <= now else 1 if lv is None or x["n"] < 3 else 2 if x["due"] <= now and lv < 90 else 3
        out.append(dict(id=s["id"], letter=s["letter"], word=w["text"], tr=w["tr"], level=None if lv is None else round(lv), best=x.get("best"), tries=x.get("tries", 0), last=x.get("at"), due=rank < 3, hard=hard, ear=bool(s["ear"]), rank=(rank, lv if rank in (0, 2) else n), **{"as": s["as"]}))
    out.sort(key=lambda q: q["rank"])
    return [{k: v for k, v in q.items() if k != "rank"} for q in out]


def meaning(f: dict, text: str) -> str:
    """Перевод слова: из словарика, иначе из упражнений; не знаем — пусто."""
    k = store.norm(text); w = store.one("select about from word where folder=? and key=?", f["id"], k)
    return (json.loads(w["about"]).get("translation") if w else "") or next((x["tr"] for s in book(f["target"]).values() for x in s["steps"] if store.norm(x["text"]) == k), "")


def today(f: dict) -> dict:
    """Чем заняться сегодня: звук, на котором спотыкаешься, слова на повторение, последняя беседа."""
    B = board(f); z = [i for i in store.slips(f) if i.get("drill") and i["level"] <= 1]; n = {}
    for i in z:
        n.setdefault(i["drill"], []).append(i)
    pick = max((b for b in B if b["id"] in n), key=lambda b: len(n[b["id"]]) * (2 if b["due"] else .5), default=None) or next((b for b in B if b["due"]), B[0])
    mine = n.get(pick["id"], []); sound = {k: pick[k] for k in ("id", "letter", "word", "tr", "level", "ear")}
    if mine:
        i = mine[0]; s = book(f["target"])[pick["id"]]; h = (hint(lang(f["target"]), s, i["heard"]) or {}).get("letter") or lang(f["target"]).LETTER.get(i["heard"], i["heard"]); k = coach.times(len(mine))
        sound |= dict(word=i["word"], tr=meaning(f, i["word"]), why=f"за неделю {k} не то ударение" if s["kind"] == "stress" else f"за неделю {k} пропал" if h == "∅" else f"за неделю {k} вышло «{h}»")
    else:
        sound["why"] = "ещё не пробовали" if pick["level"] is None else "пора повторить" if pick["due"] else "закрепить"
    w = [x["text"] for x in store.words(f) if x["ready"]]; t = store.talks(f)
    return dict(sound=sound, words=dict(n=len(w), list=w[:3]), last=dict(at=t[0]["at"], first=t[0]["first"]) if t else None)


def then(f: dict) -> list[dict]:
    """«Было и стало»: одна и та же фраза своим голосом — первая попытка и лучшая из последних."""
    by = {}; tr = {x["text"]: x["tr"] for s in book(f["target"]).values() for x in s["steps"]}
    for x in store.takes(f, last=2000):
        by.setdefault((x["sound"], x["text"]), []).append(x)
    out = [dict(sound=k[0], text=k[1], tr=tr.get(k[1], ""), was=z[0], now=max(z[1:][-3:], key=lambda x: x["level"])) for k, z in by.items() if len(z) > 1]
    out = [x for x in out if x["now"]["level"] > x["was"]["level"]]; out.sort(key=lambda x: (x["was"]["level"] - x["now"]["level"], -len(x["text"])))
    return [x | {k: {q: x[k][q] for q in ("turn", "at", "level")} for k in ("was", "now")} for x in out[:6]]


def details(f: dict, id_: str, word: str = "") -> dict:
    s = book(f["target"]).get(id_)
    if not s:
        raise FileNotFoundError(id_)
    return dict(id=s["id"], letter=s["letter"], kind=s["kind"], tip=s["tip"], mouth=s["mouth"], voice=s["phones"][0].strip("ˈʲ") not in DEAF, steps=steps(f["target"], s, word), heard=s["heard"], ear=s["ear"], hearing=store.hearing(f, id_), takes=store.takes(f, id_), clean=CLEAN, **{"as": s["as"]})


def beat(L, text: str) -> tuple:
    """Рисунок слова: сколько слогов и какой ударный."""
    v = [p[0] == "ˈ" for _, ps in L.phonemize(text) for p in ps if p in L.VOWELS]; return len(v), v.index(True) if True in v and len(v) > 1 else 0


def check(code: str) -> list[str]:
    """Упражнения против правил чтения: что отмечено не там."""
    bad = []; L = lang(code)
    for s in book(code).values():
        if s["kind"] != "stress" and (x := [p for p in s["phones"] if p not in L.PHONES]):
            bad.append(f"{s['id']}: нет звуков {x}")
        if x := [p for p in s["heard"] if p not in L.PHONES and p != "∅" and p not in {v[0] for v in L.ASK.values()}]:
            bad.append(f"{s['id']}: неоткуда услышать {x}")
        for x in s["steps"]:
            p = places(code, s, x["text"], x["hits"]); said = " ".join("".join(ps) for _, ps in L.phonemize(x["text"]))
            if len(p) != len(x["hits"]) * (len(s["phones"]) if s["seq"] else 1) or len({(a, b) for a, b, _ in p}) != len(p):
                bad.append(f"{s['id']}: «{x['text']}» [{said}] — отмечено {len(x['hits'])}, нашлось {len(p)}")
            elif s["kind"] == "stress":
                for (w, i, h) in p:
                    if L.CODE in ("ru", "uk") and [m.start() for m in re.finditer(f"[{L.VOWEL_LETTERS}]", x["text"].lower())].index(h[0]) != sum(len([q for q in ps if q in L.VOWELS]) for _, ps in L.phonemize(x["text"])[:w]) + [j for j, q in enumerate(L.phonemize(x["text"])[w][1]) if q in L.VOWELS].index(i):
                        bad.append(f"{s['id']}: «{x['text']}» [{said}] — ударение отмечено не там")
        for e in s["ear"]:
            a, b = (["".join(ps) for _, ps in L.phonemize(e[k])] for k in "ab")
            if a == b:
                bad.append(f"{s['id']}: пара «{e['a']} / {e['b']}» звучит одинаково {a}")
            elif L.STRESS and s["kind"] != "stress" and len({beat(L, e[k]) for k in "ab"}) > 1:
                bad.append(f"{s['id']}: пара «{e['a']} / {e['b']}» отличается ещё и ударением {a} {b} — поставь знак")
    return bad


if __name__ == "__main__":
    wrong = 0
    for c in LANGS:
        b = check(c); wrong += len(b); print(c, f"звуков {len(book(c))}, шагов {sum(len(s['steps']) for s in book(c).values())}, пар {sum(len(s['ear']) for s in book(c).values())}", *(b or ["всё сходится"]), sep="\n   ")
    raise SystemExit(wrong > 0)
