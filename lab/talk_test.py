"""Разговор без человека: «ученик» — записанный голос с нарочной ошибкой, потом он повторяет верно. Смотрим события, задержки, цену.   python lab/talk_test.py ru"""
import json, sys, time, urllib.parse, urllib.request
sys.path.insert(0, "lab")
from cases import E, get
U = "http://127.0.0.1:8791"
LINES = {"ru": ["Привет! Как у тебя дела?", "Он зво́нит мне каждый день.", "Он звонит мне каждый день.", "Вчера мы ездили на море."], "cs": ["Dobrý den, jmenuju se Petr a učím se česky.", "Dnes ráno jsem pil černou kavu a četl knihu.", "Dnes ráno jsem pil černou kávu a četl knihu.", "Včera já jsem šel do obchod."]}
def turn(wav, **q):
    r = urllib.request.Request(f"{U}/api/turn?" + urllib.parse.urlencode(q), data=wav); t = time.time(); ev = []
    with urllib.request.urlopen(r, timeout=90) as x:
        for l in x: ev.append((round(time.time() - t, 2), json.loads(l)))
    return ev
if __name__ == "__main__":
    for c in sys.argv[1:] or LINES:
        for strict in (0, 1):
            sid = f"t{time.time()}"; print(f"\n===== {c}, {'просит повторить' if strict else 'по ходу беседы'}")
            for l in LINES[c]:
                ev = turn(get((E, "george", l)).read_bytes(), sid=sid, lang=c, strict=strict); by = lambda k: [e for _, e in ev if e["t"] == k]
                print("\nсказано :", l, "\nуслышал :", *(e["text"] for e in by("heard")))
                for a in by("assess"): print("пометки :", a["data"]["score"], [("!" if q["red"] else "?") + q["word"] + ": " + q["text"] for q in a["data"]["issues"]])
                for e in by("say"): print("ответ   :", f"[{e['text'][:e['fix']]}]" if e["fix"] else "", e["text"][e["fix"]:])
                print("перевод :", *(e["text"] for e in by("notes")), "| звука", round(sum(len(e["pcm"]) * .75 / 2 / e["sr"] for e in by("audio")), 1), "с |", by("done")[-1].get("ms"), "$", by("done")[-1].get("usd"), *by("error"))
