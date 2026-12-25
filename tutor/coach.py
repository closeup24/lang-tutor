"""Правила репетитора. Что исправлять, какими словами и когда похвалить — решает код; модель только поддерживает беседу.

Так исправление всегда совпадает с измерением, ничего не выдумывается, а модели хватает самой дешёвой.
"""
import re

from . import lang, lexicon

ORDINAL = ["первый", "второй", "третий", "четвёртый", "пятый", "шестой"]
OPEN = {"ru": ["Поправлю одно слово: {w}.", "Маленькая поправка: {w}.", "Обрати внимание: {w}."], "cs": ["Malá oprava: {w}.", "Správně je: {w}.", "Pozor na slovo {w}."]}
AGAIN = {"ru": "Повтори, пожалуйста, всю фразу.", "cs": "Zopakuj to, prosím, celé."}
GOOD = {"ru": ["Да, теперь верно!", "Отлично, вот так.", "Теперь правильно."], "cs": ["Ano, teď je to správně!", "Výborně, přesně tak.", "Teď je to dobře."]}
ALMOST = {"ru": "Уже ближе, но ещё не совсем: {w}.", "cs": "Už je to lepší, ale ještě ne úplně: {w}."}

SYSTEM = {
    "ru": """Ты — живой, доброжелательный собеседник. Разговор голосом, по-русски. Обращайся только на «ты», никогда на «вы».
Отвечай на смысл реплики: 1–2 коротких разговорных предложения, чаще всего с одним простым вопросом в конце. Говори конкретно, по теме сказанного, без общих слов и штампов вроде «знакомая история». Не приписывай собеседнику чувств, пола и фактов, которых он не называл. Если спросили твоё мнение — выскажи его.
Только то, что произносится вслух: без разметки, списков, скобок, смайликов и знаков ударения.
За произношением следит другая программа: исправления произношения она уже говорит сама. Сам о произношении, ударениях и звуках не говори никогда, похвалы за речь не давай. Текст реплики получен распознаванием, мелкие странности в нём не обсуждай.""",
    "cs": """Ты — живой, доброжелательный репетитор чешского для русскоязычного ученика. Уровень ученика: {level}. Разговор голосом.
Отвечай по-чешски на смысл реплики: 1–2 коротких разговорных предложения словами этого уровня, чаще всего с одним простым вопросом в конце. Конкретно, по теме сказанного, без штампов. Не приписывай ученику фактов, которых он не называл.
Если в реплике явная грамматическая ошибка — начни с правильной короткой формы («Správně: …»), одну самую важную. Если ошибки нет, ничего не исправляй.
Только то, что произносится вслух: без разметки, скобок и смайликов.
За произношением следит другая программа, её исправления уже сказаны. Сам о произношении, звуках и долготе не говори никогда. Текст реплики получен распознаванием, мелкие странности не обсуждай.
После ответа — строка ### и на следующей строке перевод твоего ответа на русский. Больше ничего."""}
REPEAT = "(Ученик повторил фразу по просьбе репетитора, это уже отмечено. Ответь на её смысл и продолжай беседу.)"

SOFT = "мягко: середина языка прижата к нёбу, как перед «и»"
HARD = "твёрдо: язык ниже и дальше от нёба"
LOUD, MUTE = "звонко: с голосом, горло дрожит", "глухо: один воздух, без голоса"
TIPS = {
    "ru": {"ʂ": "язык поднят и отодвинут от зубов, губы вперёд", "ʐ": "как «ш», но с голосом", "ɕ": "долгий мягкий свист, язык ближе к зубам, чем для «ш»", "tɕ": "коротко и мягко: «ть» и сразу «щ»", "ts": "коротко: «т» и сразу «с»",
           "s": "кончик языка у нижних зубов", "z": "как «с», но с голосом", "r": "кончик языка дрожит у верхних зубов", "l": "кончик языка упёрт в верхние зубы", "ɡ": "язык касается нёба и резко отрывается, без придыхания", "x": "язык не касается нёба, только трётся воздух",
           "ˈɨ": "язык отодвинут назад, губы не растянуты", "ˈi": "язык впереди, губы растянуты", "ˈo": "губы кругом", "ˈa": "рот открыт широко", "ˈu": "губы трубочкой", "ˈɛ": "язык впереди, рот полуоткрыт", "a": "без ударения «о» звучит как короткое «а»"},
    "cs": {"r̝": "язык дрожит, как для «р», и одновременно «ж»", "ɦ": "лёгкий звонкий выдох, мягче украинского «г»", "x": "как русское «х»", "ɡ": "язык касается нёба и отрывается", "ʃ": "мягче русского «ш»", "ʒ": "мягче русского «ж»", "tʃ": "твёрже русского «ч»", "ts": "коротко: «т» и сразу «с»",
           "c": "как «ть»", "ɟ": "как «дь»", "ɲ": "как «нь»", "t": "твёрдое, как в «том»", "d": "твёрдое, как в «дом»", "n": "твёрдое, как в «нос»", "a": "чистое «а», без ослабления", "o": "чистое «о» даже без ударения", "ɛ": "как «э»", "ɪ": "короткое «и», после твёрдых тоже «и», не «ы»", "u": "чистое «у»",
           "r": "как русское «р»", "l": "между «л» и «ль»"}}


def _nth(word, k):
    """Слово со знаком ударения на k-м слоге (с единицы)."""
    v = [m.start() for m in re.finditer("[аеёиоуыэюя]", word.lower())]
    return word[:v[k - 1] + 1] + "\u0301" + word[v[k - 1] + 1:] if 0 < k <= len(v) else word


def issues(r, code) -> list[dict]:
    """Разбор → пометки по словам: что сказать на экране (text, tip) и вслух (say). Сначала самые важные."""
    L, out = lang(code), []
    nm = lambda p: L.LETTER.get(p, p)
    hard_of, soft_of = getattr(L, "HARD_OF", {}), getattr(L, "SOFT_OF", {})
    for i, w in enumerate(r["words"]):
        def add(kind, x, text, tip, say, weight):
            out.append(dict(word=w["text"], i=i, kind=kind, red=x["verdict"] == "error", text=text, tip=tip, say=say, rank=(x["verdict"] == "error") * 100 + weight + min(x["score"], 20)))
        if s := w["stress"]:
            n = len(re.findall("[аеёиоуыэюя]", w["text"].lower()))
            place = "последний" if s["want"] == n and n > 2 else ORDINAL[s["want"] - 1]
            add("stress", s, f"ударение: нужно {_nth(w['text'], s['want'])}, прозвучало {_nth(w['text'], s['heard'])}", "ударный слог длиннее и чётче, остальные короче", f"Ударение на {place} слог.", 30)
        for p in w["phones"]:
            if p["verdict"] == "ok":
                continue
            a, b, x, y = p["want"], p["heard"], nm(p["want"]), nm(p["heard"])
            if p["kind"] == "missing":
                add("missing", p, f"звук {x} пропал", "", f"Не теряй звук «{x}»." if code == "ru" else f"Chybí tam {x}.", 0)
            elif p["kind"] == "length":
                long = a in L.LONG; ms = round((p["end"] - p["start"]) * 1000)
                fact = f" ({ms} мс)" if (ms <= 150 if long else ms >= 90) else ""
                add("length", p, f"нужно {x}, прозвучало {y}{fact}", "тяни примерно вдвое дольше краткого" if long else "коротко, не тяни", f"Samohláska {x} je tady dlouhá." if long else f"Samohláska {x} je tady krátká.", 20)
            else:
                tip = TIPS[code].get(a, "")
                if soft_of.get(b) == a:
                    tip, say = SOFT, f"Звук «{nm(b)}» здесь мягкий."
                elif hard_of.get(b) == a:
                    tip, say = HARD, f"Звук «{x}» здесь твёрдый."
                else:
                    if L._VOICING.get(a) == b:
                        tip = LOUD if a in L._DEV else MUTE
                    say = f"Нужен звук «{x}», а не «{y}»." if code == "ru" else f"Má tam být {x}, ne {y}."
                add("sound", p, f"нужно {x}, прозвучало {y}", tip, re.sub("\u0301| \\(.*?\\)", "", say), 10)
    return sorted(out, key=lambda x: -x["rank"])


class Lesson:
    """Память одного разговора: история для модели, слово «на повторении», сколько раз каждое уже правили."""

    def __init__(self, code: str):
        self.code, self.hist, self.wait, self.count, self.n = code, [], None, {}, 0

    def repeats(self, text: str) -> bool:
        """Ученик повторяет слово, которое просили повторить?"""
        return bool(self.wait) and self.wait["word"].lower() in [w.lower() for w in lang(self.code).words_of(text)]

    def again(self, text: str) -> str | None:
        """Ученика просили повторить, и он повторяет: какую фразу ждём. Даже если распознавание опять записало слово с ошибкой."""
        if not self.wait or not self.wait.get("phrase"):
            return None
        ws = lang(self.code).words_of
        a, b = ws(text), ws(self.wait["phrase"])
        if len(a) == len(b) and all(map(lexicon.near, a, b)):
            return self.wait["phrase"]
        return self.wait["word"] if len(a) == 1 and lexicon.near(a[0], self.wait["word"]) else None

    def messages(self, text: str, level: str) -> list[dict]:
        return [{"role": "system", "content": SYSTEM[self.code].replace("{level}", level)}, *self.hist[-16:], {"role": "user", "content": text + ("\n" + REPEAT if self.repeats(text) else "")}]

    def judge(self, r, found, strict: bool) -> tuple[str, bool]:
        """→ (что сказать об ошибке до ответа, остановиться ли и ждать повтора)."""
        self.n += 1
        old, self.wait = self.wait, None
        if old and (same := [w for w in r["words"] if w["text"].lower() == old["word"].lower()]):
            if not any(q["kind"] == old["kind"] and q["word"].lower() == old["word"].lower() for q in found):
                return GOOD[self.code][self.n % 3], False
            if old["tries"] < 2 and strict:
                self.wait = old | {"tries": old["tries"] + 1}
                return ALMOST[self.code].format(w=same[0]["text"]) + " " + old["say"] + " " + AGAIN[self.code], True
        for q in found:                               # только красные, одно за реплику, одно слово — не больше двух раз
            k = q["word"].lower()
            if q["red"] and self.count.get(k, 0) < 2:
                self.count[k] = self.count.get(k, 0) + 1
                self.wait = dict(word=q["word"], kind=q["kind"], say=q["say"], tries=1, phrase=r.get("text", ""))
                return OPEN[self.code][self.n % 3].format(w=q["word"]) + " " + q["say"] + (" " + AGAIN[self.code] if strict else ""), strict
        return "", False

    def remember(self, text: str, said: str):
        self.hist += [{"role": "user", "content": text}, {"role": "assistant", "content": said or "…"}]
