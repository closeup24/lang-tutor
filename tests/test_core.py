"""Не стало ли хуже: правила чтения, правила репетитора и ловля ошибок на готовых записях (записи делает lab/cases.py). Около 30 с."""
import asyncio
import json
import sys

import httpx
import pytest

sys.path.insert(0, "lab")
from tutor import api, coach, commands, cs, lexicon, ru  # noqa: E402

CS = {"rozhodnutí": "r o z ɦ o d n u c iː", "tři": "t r̝̊ ɪ", "řeka": "r̝ ɛ k a", "hrad": "ɦ r a t", "děkuji": "ɟ ɛ k u j ɪ", "město": "m ɲ ɛ s t o", "politika": "p o l ɪ t ɪ k a",
      "chléb": "x l ɛː p", "kde": "ɡ d ɛ", "policie": "p o l ɪ ts ɪ j ɛ", "většina": "v j ɛ tʃ ɪ n a", "banka": "b a ŋ k a", "dívka": "ɟ iː f k a", "auto": "a u t o"}
RU = {"молоко": "м а л а к о́", "звонит": "з в а нь и́ т", "что": "ш т о́", "сегодня": "сь и в о́ д нь а", "конечно": "к а нь э́ ш н а", "его": "й и в о́", "дуб": "д у́ п", "сделать": "зь дь э́ л а ть", "ёлка": "й о́ л к а",
      "счастье": "щ а́ сь ть й и", "моется": "м о́ й и ц а", "интернет": "и н т ы р нь э́ т", "женщина": "ж э́ нь щ и н а", "много": "м н о́ г а", "жить": "ж ы́ ть", "нет": "нь э́ т"}


@pytest.mark.parametrize("w,p", CS.items())
def test_reading_cs(w, p):
    assert " ".join(cs.phonemize(w)[0][1]) == p


@pytest.mark.parametrize("w,p", RU.items())
def test_reading_ru(w, p):
    assert " ".join(ru.LETTER[x] for x in ru.phonemize(w)[0][1]) == p


def test_prepositions():
    assert " ".join(p for _, ps in cs.phonemize("k babičce v parku") for p in ps).startswith("ɡ b a b ɪ tʃ")
    assert cs.phonemize("v parku")[0][1] == ["f"] and ru.phonemize("в парке")[0][1] == ["f"] and ru.phonemize("к другу")[0][1] == ["ɡ"]


def test_homograph_and_numbers():
    v = dict(zip(ru.words_of(t := "Замок стоит на горе, а звонок звонит всё громче."), ru.variants(t)))
    assert len(v["Замок"]) == 1 and len(v["звонит"]) == 2        # за́мок и замо́к законны оба, зво́нит — нет
    assert "+" not in ru._parse("по-прежнему")[0][1][:2] and list(ru.variants("по-прежнему")[0])[0] == 0
    assert ru.phonemize("по-прежнему")[0][1].count("ˈɛ") == 1 and "ˈo" not in ru.phonemize("по-прежнему")[0][1]
    assert ru.yo("Все ушли домой.") == [True, False, False]
    assert [w for w, _ in ru.phonemize("Мне 25 лет.")] == ["Мне", "двадцать", "пять", "лет"]


def fake(word, **kw):
    return dict(words=[dict(text=word, verdict="error", stress=kw.get("stress"), phones=kw.get("phones", []))])


@pytest.mark.parametrize("fault", ["пусто", "ошибка", "молчит", "500"])
def test_spare_model_answers_when_first_fails(fault, monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "x"); asked = []
    line = lambda d: ("data: " + json.dumps(d) + "\n\n").encode()

    async def answer(req):
        asked.append(json.loads(req.content)["model"])
        if asked[-1] == "main":
            if fault == "молчит":
                await asyncio.sleep(2)
            return httpx.Response(500 if fault == "500" else 200, content=line({"error": {"code": 502}}) if fault == "ошибка" else line({"choices": [{"delta": {"content": ""}}]}))
        return httpx.Response(200, content=line({"choices": [{"delta": {"content": "При"}}]}) + line({"choices": [{"delta": {"content": "вет"}}]}))

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(answer)) as h:
            return "".join([x async for x in api.reply(h, ["main", "spare"], [], wait=.3)])
    assert asyncio.run(go()) == "Привет" and asked == ["main", "spare"]


def test_network_key_is_not_sent(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "network"); assert "Authorization" not in api.headers()
    monkeypatch.setenv("OPENROUTER_API_KEY", "abc"); assert api.headers()["Authorization"] == "Bearer abc"


def test_guess_is_checked_by_rules():
    f = lambda a, b, c="ru": lexicon.accept(a, b, c)
    assert f("Мишка бежит домой.", "Мышка бежит домой.") == "Мышка бежит домой."
    assert f("Сапока ест сладкий тольт", "Собака ест сладкий торт") == "Собака ест сладкий торт"
    assert f("Он бил по мячу", "Она била по мячу") == "Он бил по мячу"                             # правка грамматики
    assert f("Налей мне сок", "Налей мне чай") == "Налей мне сок" and f("Да", "Да, конечно") == "Да"  # другое слово, другая длина
    assert f("Praga je krásná", "Praha je krásná", "cs") == "Praha je krásná"
    assert f("Piju kávu s mléko", "Piju kávu s mlékem", "cs") == "Piju kávu s mléko" and f("Já mluvit česky", "Já mluvím česky", "cs") == "Já mluvit česky"      # грамматику догадка не трогает
    assert f("To je mala ryba", "To je malá ryba", "cs") == "To je malá ryba"


def test_repeat_is_recognised():
    le = coach.Lesson("ru"); le.wait = dict(word="Мышка", kind="sound", say="", tries=1, phrase="Мышка бежит домой.")
    assert le.again("Мишка бежит домой") == "Мышка бежит домой." and le.again("мишка") == "Мышка" and le.again("Мишка живёт в лесу") is None


STRESS = fake("звонит", stress=dict(want=2, heard=1, verdict="error", score=9))
sound = lambda v, score, w="дом": coach.issues(fake(w, phones=[dict(want="d", heard="t", verdict=v, kind="sound", score=score, start=0, end=.1)]), "ru")


def test_lesson_corrects_then_praises():
    q = coach.issues(STRESS, "ru"); le = coach.Lesson("ru")
    assert "звони\u0301т" in q[0]["text"] and "зво\u0301нит" in q[0]["text"]
    say, stop = le.judge(STRESS, q, "drill")
    assert stop and "звонит" in say and "второй слог" in say
    assert le.repeats("Он звонит мне") and not le.repeats("Не знаю")
    assert le.judge(dict(words=[dict(text="звонит", verdict="ok", stress=None, phones=[])]), [], "drill")[0] in coach.GOOD["ru"]


def test_modes_and_strictness():
    q = coach.issues(STRESS, "ru")
    assert all(coach.Lesson("ru").judge(STRESS, q, m, 3) == ("", False) for m in ("chat", "scene"))     # в беседе не перебиваем
    le = coach.Lesson("ru"); assert [bool(le.judge(STRESS, q, "fix", 1)[0]) for _ in range(6)] == [True, False, True, False, False, False]      # не подряд и одно слово не больше двух раз
    assert [[bool(coach.Lesson("ru").judge(fake("дом"), sound(v, s), "fix", p)[0]) for p in range(4)] for v, s in (("error", 9), ("error", 5), ("error", 1), ("maybe", 9))] == [[1, 1, 1, 1], [0, 1, 1, 1], [0, 0, 1, 1], [0, 0, 0, 1]]


def test_dialog_moves():
    le = coach.Lesson("ru"); assert le.move("Привет") == "начало"
    le.remember("Я чинил велосипед весь день", "И как, поехал?")
    assert le.move("А ты умеешь чинить?") == "ответ" and le.move("Он уже старый и скрипит на поворотах") not in coach.ASKS      # два вопроса подряд — допрос
    le.move("Не спрашивай меня, расскажи сам что-нибудь"); assert le.quiet and all(le.move("Мне просто хочется тебя послушать сейчас") not in coach.ASKS for _ in range(12))
    m = le.messages("Да", me=("Лев", "м"), scene="cafe"); assert "официант" in m[0]["content"] and m[-1]["content"] == "Да"


@pytest.mark.parametrize("t,want", [("Не придирайся!", {"pick": "=0"}), ("Говори помедленнее, пожалуйста", {"rate": "-1"}), ("Давай по-чешски", {"lang": "cs"}), ("Давай потренируемся", {"mode": "drill"}), ("Поправляй всё", {"pick": "=3", "mode": "fix"}), ("Mluv pomaleji, prosím", {"rate": "-1"}),
                                    ("Давай сыграем сценку в кафе", {"mode": "scene", "scene": "cafe"}), ("Мама говорит быстро, а папа медленно", None), ("Начальник вечно ко мне придирается", None), ("По-чешски", None), ("Вчера я тренировался в зале", None)])
def test_commands(t, want):
    d, sure = commands.find(t); assert (d if sure else None) == want


def test_command_changes_only_what_differs():
    now = dict(mode="chat", pick=0, rate=-3, lang="ru")
    assert commands.apply({"pick": "-1"}, now) == {} and commands.apply({"rate": "+1", "lang": "cs"}, now) == {"rate": -2, "lang": "cs"}
    assert coach.done("ru", {"rate": -2}, now) == coach.DONE["ru"]["rate+"] and coach.done("ru", {}, now) == coach.DONE["ru"]["same"]


@pytest.fixture(scope="module", params=["ru", "cs"])
def results(request):
    import exam
    from cases import VOICES
    keep = dict(VOICES)
    VOICES["cs"] = keep["cs"][:2]
    yield request.param, exam.run(request.param)
    VOICES.update(keep)


def test_catches_mistakes(results):
    import exam
    code, R = results
    assert sum(exam.look(b, s)[0] for s, _, _, b in R) / len(R) >= .9


def test_does_not_nag(results):
    import exam
    v = [q for _, _, g, _ in results[1] for q in exam.flags(g)]
    assert sum(x == "error" for x in v) / len(v) <= .02 and sum(x != "ok" for x in v) / len(v) <= .05
