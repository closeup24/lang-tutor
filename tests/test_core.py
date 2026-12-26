"""Не стало ли хуже: правила чтения, правила репетитора и ловля ошибок на готовых записях (записи делает lab/cases.py). Около 30 с."""
import asyncio
import json
import sys
import time

import httpx
import pytest

sys.path.insert(0, "lab")
from tutor import LANGS, api, assess, audio, coach, commands, cs, diary, lang, lexicon, ready, ru, speech  # noqa: E402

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


STRESS = fake("звонит", stress=dict(want=2, heard=1, verdict="error", score=9, bad=85))
sound = lambda v, score, w="дом": coach.issues(fake(w, phones=[dict(want="d", heard="t", verdict=v, kind="sound", score=score, bad=assess.severity(score, v), start=0, end=.1)]), "ru")


def test_lesson_corrects_then_praises():
    q = coach.issues(STRESS, "ru"); le = coach.Lesson("ru")
    assert "звони\u0301т" in q[0]["text"] and "зво\u0301нит" in q[0]["text"]
    say, stop = le.judge(STRESS, q, "drill")
    assert stop and "звони\u0301т" in say and "второй слог" in say
    assert le.repeats("Он звонит мне") and not le.repeats("Не знаю")
    assert le.judge(dict(words=[dict(text="звонит", verdict="ok", stress=None, phones=[])]), [], "drill")[0] in coach.GOOD["ru"]


@pytest.mark.parametrize("slow, thought, want", [(0, "точный", "точный"), (0, "", "быстрый"), (9, "точный", "быстрый")])
def test_quick_guess_covers_late_and_empty(slow, thought, want):
    async def ask(think):
        await asyncio.sleep(slow if think else 0); return thought if think else "быстрый"
    assert asyncio.run(api.soonest(ask, .1)) == want


def test_second_opinion_reads_any_answer():
    said = lambda t: speech.verdict(dict(choices=[dict(message=dict(content=t))]))
    assert said('```json\n{"accuracy": 70, "word": "звонит", "heard": "звОнит"}\n```') == dict(word="звонит", heard="звОнит") and said('{"accuracy": 100, "word": null}')["word"] == ""
    with pytest.raises(ValueError):
        said("Всё верно!")


def test_english_guess_compares_sounds_not_letters():
    assert lexicon.accept("Close the door, it's called", "Close the door, it's cold", "en") == "Close the door, it's cold"
    assert lexicon.accept("Close the door, it's called", "Close the door, it's windy", "en") == "Close the door, it's called"


@pytest.mark.parametrize("code, text", [("ru", "Счастье, лёд и ружьё у подъезда"), ("uk", "Їжак ґаздує, дзвін і щастя під дощем"), ("cs", "Příliš žluťoučký kůň úpěl ďábelské ódy"), ("en", "Her number, water after dinner, the usual measure of a little boy"), ("es", "El niño pequeño llegó a Guadalajara con un perro y dos quesos")])
def test_lawful_variants_are_known_sounds(code, text):
    L = lang(code); known = {*L.PHONES, *L.FOLD, "∅"}; words = [p for _, p in L.phonemize(text)]
    assert not {q for w, ps in enumerate(words) for i in range(len(ps)) for q in L.allowed(words, w, i)} - known


def test_little_words_are_forgiven():
    """«Что» и «jsem» в живой речи глотают и носители: та же ошибка в них весит меньше, а ударение — столько же."""
    p = dict(want="ʂ", heard="s", verdict="error", kind="sound", score=9, bad=82, start=0, end=.1)
    a, b = (coach.issues(fake(w, phones=[p]), "ru")[0]["bad"] for w in ("дом", "что"))
    assert a - b == coach.EASE and set(coach.LITTLE) == set(LANGS)


def test_modes_and_strictness():
    q = coach.issues(STRESS, "ru")
    assert all(coach.Lesson("ru").judge(STRESS, q, m, 3) == ("", False) for m in ("chat", "scene"))     # в беседе не перебиваем
    le = coach.Lesson("ru"); assert [bool(le.judge(STRESS, q, "fix", 1)[0]) for _ in range(6)] == [True, False, True, False, False, False]      # не подряд и одно слово не больше двух раз
    assert [[bool(coach.Lesson("ru").judge(fake("дом"), sound(v, s), "fix", p)[0]) for p in range(4)] for v, s in (("error", 9), ("error", 5), ("error", 3.5), ("maybe", 9))] == [[1, 1, 1, 1], [0, 1, 1, 1], [0, 0, 1, 1], [0, 0, 0, 1]]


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


@pytest.fixture
def base(tmp_path, monkeypatch):
    """Чистое хранилище в отдельной папке."""
    from tutor import store
    monkeypatch.setattr(store, "HOME", tmp_path); monkeypatch.setattr(store, "_db", None); return store


def heard(*words, bad=()):
    """Готовый разбор фразы: слова по 0,5 с, у слов из bad — ошибка в первом звуке."""
    w = [dict(text=t, score=40 if t in bad else 100, phones=[dict(want="h", heard="ɡ" if t in bad else "h", verdict="error" if t in bad else "ok", start=i / 2, end=i / 2 + .4)]) for i, t in enumerate(words)]
    return dict(text=" ".join(words), words=w, score=round(sum(x["score"] for x in w) / len(w)), issues=[dict(i=i, word=t, text="нужно h", red=True, level=0) for i, t in enumerate(words) if t in bad])


def test_journal(base, monkeypatch):
    """Беседа пишется и читается, отметку можно снять, чужой путь и чужая папка не проходят, удаляется только названная беседа (само удаление подменено)."""
    import numpy as np
    gone = []; monkeypatch.setattr(base.shutil, "rmtree", gone.append); u = base.owner()["id"]; f = base.folder(u, "ru", "cs"); other = base.folder(u, "ru", "en")
    row = dict(lang="cs", mode="fix", pick=1, heard="Praga je krásná.", text="Praha je krásná.", said="Má tam být h. Ahoj!", fix=14, ms={"всё": 1200}, usd=.004, models=dict(talk="a/b"), issues=[dict(word="Praha", text="нужно h", red=True, level=0)])
    t, n, i = base.add(f, None, dict(row), np.zeros(1600, np.float32), "../../x"); assert n == 1 and base.path(f, i).parent.parent.parent == base.HOME / "voice" / str(u)
    j = base.add(f, t, dict(row))[2]
    for on in (True, False, True):
        base.mark(f, j, "не то", on=on)
    base.mark(f, i, "пропустил ошибку", "je"); base.mark(f, i, "пропустил ошибку", "je", False)
    assert [[m["mark"] for m in x["marks"]] for x in base.read(f, t)] == [[], ["не то"]] and base.talks(f)[0]["marks"] == 1
    assert "!! не то" in diary.text(f, t) and "[Má tam být h.] Ahoj!" in diary.text(f, t)
    for bad in (lambda: base.path(other, i), lambda: base.mark(other, i, "не то"), lambda: base.read(other, t), lambda: base.delete(f, "../x"), lambda: base.delete(f, "..")):
        with pytest.raises(FileNotFoundError):
            bad()
    base.delete(other, None); assert not gone and base.talks(f)
    base.delete(f, t); assert [g.name for g in gone] == [t] and not base.talks(f)


def test_export(base):
    """Экспорт: всё своё из всех папок, свежее сверху; видно, что скрыла придирчивость, на чём сбой и о чём спорят; чужого нет; одну беседу можно взять отдельно."""
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    import site_api
    me, t0 = base.owner()["id"], 1_782_500_000; f, g = base.folder(me, "ru", "cs"), base.folder(me, "ru", "en"); other = base.folder(base.put("insert into user(name,key,at) values('Б','б',0)"), "ru", "cs"); one = "2026-06-26_1853_a"
    with pytest.raises(base.Refused):
        diary.export(me)
    r = heard("Praha", "je", bad=["Praha"]); r["issues"][0] |= dict(bad=60, level=2)
    row = dict(mode="fix", pick=1, rate=0, level="A2", heard="Praga je", text="Praha je", said="Ano. Praha. Líbí se ti?", after=5, fix=7, notes="Да.\nНравится?", result=r, issues=r["issues"], ms={"всё": 1200}, usd=.004, models=dict(talk="a/b"))
    base.add(f, one, row, at=t0); k = base.add(f, one, row | dict(mode="chat", cut=1, errors=["Голос молчит"], set={"rate": -1}), at=t0 + 60)[2]; base.mark(f, k, "зря"); base.mark(f, k, "не то")
    base.add(g, "2026-06-26_1910_b", dict(mode="scene", scene="cafe", pick=1, heard="", text="", said="Hello!", ms={}, usd=0, models={}), at=t0 + 1000); base.add(other, "2026-06-26_2000_c", row | dict(heard="чужое", text="чужое"), at=t0 + 4000)
    base.add(f, "card-2026-06-26", dict(mode="card", heard="hrad", text="hrad", said="", ms={}, issues=[], result=heard("hrad")), at=t0 + 2000); base.add(f, "drill-2026-06-26", dict(mode="sound", drill="ř", level=43, heard="řeka", text="řeka", said="", ms={}, issues=r["issues"], result=heard("řeka")), at=t0 + 3000)
    base.prefs("folder", f["id"], dict(own="говори о поездах")); d = diary.export(me, tz="Europe/Kyiv"); s = d["text"]
    assert [d[k] for k in ("talks", "turns", "drill", "card")] == [2, 3, 1, 1] and "чужое" not in s and "говори о поездах" in s
    at = [s.index(x) for x in ("## Тренировка 26.06.2026", "«ř» в «řeka»: 43 из 100", "## Карточки", "«hrad»: 100 из 100", "## Беседа 26.06.2026 22:10 (ru → en)", "(Кафе)", "Hello!", "## Беседа 26.06.2026 21:53 (ru → cs)", "понято как: Praha je", "60, скрыта: Praha — нужно h", "Ano. [Praha.] Líbí se ti?", "перевод: Да. / Нравится?", "Теперь: режим «Беседа»", "успев услышать предложений: 1", "- звуки: Praha: h", "сбой: Голос молчит", "!! зря", "!! не то")]
    assert at == sorted(at) and s.count("- звуки:") == 1 and diary.export(me, tz="../../etc/passwd")["talks"] == 2
    d = diary.export(me, f, one); assert (d["talks"], d["turns"], d["drill"]) == (1, 2, 0) and "Hello!" not in d["text"]
    async def go():
        app = web.Application(middlewares=[site_api.door]); app.add_routes([web.get("/api/export", site_api.export)])
        async with TestClient(TestServer(app)) as c:
            return [((x := await c.get("/api/export?" + q)).status, await x.text()) for q in ("tz=Europe/Kyiv", f"pair=ru-cs&talk={one}", f"pair=ru-en&talk={one}", "talk=../x")]
    z = asyncio.run(go()); assert [x[0] for x in z] == [200, 200, 404, 404] and json.loads(z[0][1])["text"].split("\n", 3)[3] == s.split("\n", 3)[3] and "Hello!" not in z[1][1]


def test_words_remember_every_take(base):
    """Слово в любой форме и фраза находят все прошлые произнесения по порядку; карточка идёт по лесенке; у другой папки всё своё."""
    u = base.owner()["id"]; f = base.folder(u, "ru", "cs"); other = base.folder(u, "ru", "en")
    for at, r in ((100, heard("Praha", "je", "krásná", bad=["Praha"])), (200, heard("bydlím", "v", "Praze")), (300, heard("Praha", "je", "velká"))):
        base.add(f, "a", dict(result=r, text=r["text"], usd=0), at=at)
    w = base.add_word(f, " praha. "); assert not base.words(f)[0]["ready"], "без перевода повторять нечего"; base.tell(f, w["id"], dict(forms=["Praze"], translation="Прага")); assert base.add_word(f, "Praha")["id"] == w["id"]
    assert [(s, x["text"]) for _, s, x in base.said(f, "praha", ["Praze"])] == [(40, "Praha"), (100, "Praze"), (100, "Praha")]
    assert [s for _, s, _ in base.said(f, "Praha je")] == [70, 100] and base.said(f, "raha") == []
    z = base.words(f)[0]; assert (z["said"], z["first"], z["last"], z["ready"]) == (3, 40, 100, True)
    assert [base.answer(f, w["id"], k)["step"] for k in (2, 2, 1, 0, 1)] == [1, 2, 2, 0, 1] and not base.words(f)[0]["ready"]
    assert base.words(other) == [] and base.said(other, "Praha") == []
    d = base.stats(f); assert d["words"][0]["text"] == "Praha" and (d["words"][0]["n"], d["words"][0]["bad"]) == (2, 1) and base.habits(f)["h"][:2] == (9, 1)


def test_people(base):
    """Вход только по одноразовому приглашению; отключённый и чужая сессия не проходят; ключи лежат зашифрованными."""
    t = base.invite(None, admin=True); s = base.join(t, "Анна", "длинный пароль"); u = base.who(s); assert u["name"] == "Анна" and u["admin"]
    for bad in (lambda: base.join(t, "Пётр", "длинный пароль"), lambda: base.join(base.invite(1), "анна", "длинный пароль"), lambda: base.join(base.invite(1), "Пётр", "коротко"), lambda: base.join(base.invite(1, days=-1), "Пётр", "длинный пароль"),
                lambda: base.login("Анна", "не тот пароль"), lambda: base.login("Никто", "длинный пароль"), lambda: base.set_key(u["id"], "PATH", "x"), lambda: base.set_key(u["id"], "AZURE_SPEECH_REGION", "evil.example/#"), lambda: base.set_key(u["id"], "OPENROUTER_API_KEY", "два слова")):
        with pytest.raises(base.Refused):
            bad()
    base.set_key(u["id"], "OPENROUTER_API_KEY", "sk-проверка".replace("проверка", "test")); assert base.wallet(u["id"]) == {"OPENROUTER_API_KEY": "sk-test"} and base.wallet(99) == {}
    assert b"sk-test" not in b"".join(p.read_bytes() for p in base.HOME.glob("tutor.sqlite3*")) and s.encode() not in b"".join(p.read_bytes() for p in base.HOME.glob("tutor.sqlite3*"))
    s2 = base.repass(u, "длинный пароль", "ещё длиннее пароль"); assert base.who(s) is None and base.who(s2) and base.who("") is None
    base.put("update user set off=1 where id=?", u["id"]); assert base.who(s2) is None


def test_site_never_spends_server_keys(monkeypatch):
    monkeypatch.setenv("OPENROUTER_API_KEY", "server"); assert api.env("OPENROUTER_API_KEY") == "server"
    monkeypatch.setenv("LT_SITE", "1"); assert api.env("OPENROUTER_API_KEY") is None
    t = api.wallet.set({"OPENROUTER_API_KEY": "mine"}); assert api.env("OPENROUTER_API_KEY") == "mine"; api.wallet.reset(t)


@pytest.mark.parametrize("t,native,target,want", [("А как это сказать?", "ru", "uk", "ru"), ("Добре, дякую", "ru", "uk", "uk"), ("Я не знаю, як це сказати", "uk", "ru", "uk"), ("Как будет собака?", "ru", "en", "ru"), ("What is собака", "ru", "en", "en"), ("Да", "ru", "ru", "ru")])
def test_which_language(t, native, target, want):
    """Говорить можно на обоих языках пары; поправляем только изучаемый."""
    from tutor import which
    assert which(t, native, target) == want


@pytest.mark.parametrize("code", LANGS)
def test_every_language_is_complete(code):
    """У каждого языка есть фразы, указания, голоса; правила чтения дают только известные звуки."""
    from tutor import lang, models
    L = lang(code); known = {*L.PHONES, *L.FOLD}
    assert all(k in coach.SPEAK for k in LANGS) and len(models.VOICES[code]) >= 6 and lexicon.SAMPLES[code] and all(code in getattr(coach, t) for t in ("OPEN", "AGAIN", "GOOD", "ALMOST", "DONE", "TIPS"))
    assert {p for t in lexicon.PHRASES[code] for _, ps in L.phonemize(t) for p in ps} <= known


def test_personal_strictness():
    """Постоянная ошибка заметнее, случайная пометка в обычно верном звуке — слабее."""
    q = lambda: [dict(want="h", heard="ɡ", kind="sound", bad=60, level=2)]
    assert coach.personal(q(), {})[0]["bad"] == 60 and coach.personal(q(), {"h": (10, 5, {"ɡ": 5})})[0]["bad"] == 72 and coach.personal(q(), {"h": (100, 1, {"ɡ": 1})})[0]["bad"] == 48


def test_models_page(monkeypatch):
    """Наборы собраны из существующих моделей; без ключа модель видна и сказано, чего не хватает; не мерили — силы нет."""
    from tutor import models
    keys = {"OPENROUTER_API_KEY"}; monkeypatch.setattr(api, "env", lambda k: "x" if k in keys else None)
    for s in models.SETS.values():
        assert all(s[k] in models.STAGES[k] for k in models.STAGES) and all(any(v[0] == s["voice"] for v in models.VOICES[c].values()) for c in models.VOICES)
    p = models.page({"models": {"talk": {models.BEST["talk"]: dict(ru=8.6, usd1000=2.5, sec=1.4)}}}); t = {m["id"]: m for m in p["stages"]["talk"]}
    assert t[models.BEST["talk"]]["best"] and t[models.BEST["talk"]]["score"] == {"ru": 8.6} and round(t[models.BEST["talk"]]["hour"], 2) == .3 and not t["openai/gpt-6.2-sol"]["score"]
    assert not any(m["need"] for m in p["stages"]["stt"]); keys.clear(); assert all(m["need"] == "Нужен ключ OpenRouter" for m in models.page({})["stages"]["talk"])


def test_never_dear(monkeypatch):
    """Любой запрос к текстовой модели — обычный тариф и потолок цены; у моделей с одной ценой потолок равен ей."""
    from tutor import models
    for m in [*models.TALK, *models.GUESS]:
        t = api.terms(m); v = models.TALK.get(m) or models.GUESS[m]; p = t["provider"]["max_price"]
        assert t["service_tier"] == "default" and t["provider"].get("sort") == "latency" and (p["prompt"], p["completion"]) == pytest.approx(tuple(1e6 * x for x in v.get("cap", v["usd"])))
    monkeypatch.setattr(models, "sellers", lambda stage, m: [dict(tag="fast/fp8", inp=1e-6, out=2e-6)]); t = api.terms(models.BEST["talk"] + "@fast/fp8")
    assert t["model"] == models.BEST["talk"] and t["provider"] == {"only": ["fast/fp8"], "max_price": {"prompt": 1, "completion": 2}}            # выбранный поставщик и не дороже показанного
    src = "".join(open(f, encoding="utf8").read() for f in ("tutor/api.py", "tutor/lexicon.py", "tutor/commands.py", "tutor/cards.py", "lab/dialog.py")); assert src.count('/chat/completions"') == src.count("**terms(") + src.count("**api.terms(") == 6
    assert isinstance(api.failed("Собеседник", "OpenRouter", 404, "No endpoints found that satisfy the max price for this request"), api.TooDear)


def test_work_begins_on_the_pause(base, monkeypatch):
    """Фраза отдана на паузе — реплика приходит без записи и берёт готовое. Заговорил дальше — начатое брошено, а его цена учтена. Запись потерялась — страница узнаёт и шлёт её целиком."""
    import numpy as np
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    import server
    began = []
    async def hears(wav, stop=None): began.append(stop); await asyncio.sleep(.01); return f"слои {len(wav)}"
    async def says(http, wav, *a): api.meter.get()["usd"] += .001; return f"текст {len(wav)}"
    async def body(req): return np.zeros(int(await req.read()), np.float32)
    for f, k, v in ((server, "layers", hears), (server, "body_wav", body), (server.speech, "transcribe", says)): monkeypatch.setattr(f, k, v)
    monkeypatch.setitem(server.A, "cs", 1); monkeypatch.setattr(server, "HTTP", None, raising=False); server.EARLY.clear()
    @web.middleware
    async def me(req, handler): req["user"] = base.owner(); return await handler(req)
    async def turn(req): a = await server.phrase(req); return web.json_response([len(a["wav"]), await a["f"], a["text"] and await a["text"], round(a["cost"]["usd"], 6), a["stop"].is_set()])
    async def go():
        app = web.Application(middlewares=[me]); app.add_routes([web.post("/early", server.h_early), web.post("/turn", turn)])
        async with TestClient(TestServer(app)) as c:
            async def post(u, n): r = await c.post(u + ("&" if "?" in u else "?") + "pair=ru-cs", data=str(n)); return await r.json() if r.status == 200 else r.status
            await post("/early?id=1&stt=", 100); assert await post("/turn?early=1", "") == [100, "слои 100", "текст 100", .001, False]       # договорил
            await post("/early?id=2&stt=", 100); await asyncio.sleep(.03); await post("/early?id=3&stt=", 200); assert began[1].is_set() and not began[2].is_set()
            assert await post("/turn?early=2", "") == 409 and await post("/turn?early=3", "") == [200, "слои 200", "текст 200", .002, False]      # заговорил дальше: пригодилось второе, заплачено за оба
            await post("/early?id=4", 100); assert await post("/turn", 300) == [300, "слои 300", None, 0, False] and began[-2].is_set() and not server.EARLY      # продолжил до конца записи; без распознавания (тренировка)
            assert await post("/turn?early=4", "") == 409
            await post("/early?id=5&tab=a&stt=", 100); await post("/early?id=6&tab=b&stt=", 200); assert [(await post(f"/turn?early={i}&tab={t}", ""))[0] for i, t in ((5, "a"), (6, "b"))] == [100, 200]      # две вкладки друг другу не мешают
    asyncio.run(go())


def test_one_count_at_a_time(monkeypatch):
    """Ждать результат бросили — счёт всё равно дойдёт до конца, и до тех пор следующий не начнётся: вдвоём им не хватило бы памяти."""
    import server
    monkeypatch.setattr(server, "GPU", asyncio.Lock()); now = []; most = []
    def count(): now.append(1); most.append(len(now)); time.sleep(.08); now.pop()
    async def go():
        t = asyncio.create_task(server.alone(count)); await asyncio.sleep(.03); t.cancel(); await asyncio.gather(t, return_exceptions=True); assert t.cancelled() and server.GPU.locked(); await server.alone(count)
    asyncio.run(go()); assert most == [1, 1]


def test_another_person_in_the_next_tab(base, monkeypatch):
    """В соседней вкладке вошёл другой человек: страница прежнего получает отказ, а не пишет в чужой журнал."""
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    import site_api
    async def go():
        app = web.Application(middlewares=[site_api.door]); app.add_routes([web.get("/api/me", site_api.me)])
        async with TestClient(TestServer(app)) as c:
            me = (await (await c.get("/api/me")).json())["user"]["id"]; return [(await c.get(f"/api/me?me={x}")).status for x in (me, me + 1)]
    assert asyncio.run(go()) == [200, 401]


def test_hearing_can_be_dropped():
    """Остановка срабатывает между слоями: слабый сервер не дослушивает ненужное."""
    import threading
    import numpy as np
    from tutor import recognizers as R
    if not (R.FULL.exists() or R.SMALL.exists()): pytest.skip("слух не скачан")
    x = np.random.default_rng(0).normal(0, .05, 16000).astype(np.float32); stop = threading.Event(); X = R.pxeus(); n = []
    h = X.m.encoder.encoders[3].register_forward_hook(lambda *a: (n.append(1), stop.set()) and None)
    try:
        with pytest.raises(R.Enough): X.layers(x, stop)
    finally: h.remove()
    assert n == [1] and X.layers(x).shape[0] == 4


def test_seller_failure_in_plain_words():
    assert "кончились деньги" in str(api.failed("Голос", "OpenRouter", 402, "{…}")) and "ключ не подошёл" in str(api.failed("Голос", "Azure", 401, ""))


def test_keys_wait_for_owner(base):
    """Ключи, присланные до первого входа, достаются хозяину, а не первому попавшему."""
    assert "Подождут" in base.deliver({"OPENROUTER_API_KEY": "sk-test"}) and "sk-test" not in base.deliver({"OPENROUTER_API_KEY": "sk-test"})
    guest = base.who(base.join(base.invite(None), "Гость", "длинный пароль")); assert base.wallet(guest["id"]) == {}
    boss = base.who(base.join(base.invite(None, admin=True), "Анна", "длинный пароль")); assert base.wallet(boss["id"]) == {"OPENROUTER_API_KEY": "sk-test"} and base.wallet(0) == {}
    assert "Анна" in base.deliver({"AZURE_SPEECH_REGION": "northeurope"}) and len(base.wallet(boss["id"])) == 2


def test_guest_on_owner_keys(base):
    """Человек «за мой счёт» сразу работает на ключах хозяина; свой ключ важнее; пару Azure из разных рук не собираем; передумал хозяин — ключей нет."""
    boss = base.who(base.join(base.invite(None, admin=True), "Анна", "длинный пароль")); full = {"OPENROUTER_API_KEY": "sk-boss", "AZURE_SPEECH_KEY": "az-boss", "AZURE_SPEECH_REGION": "northeurope", "ELEVENLABS_API_KEY": "el-boss"}
    s = base.join(base.invite(boss["id"], payer=boss["id"]), "Гость", "длинный пароль"); see = lambda: base.purse(base.who(s)); assert see() == ({}, frozenset(), "Анна")      # ключи хозяин ещё не прислал
    base.deliver(full); assert see() == (full, frozenset(full), "Анна") and base.purse(boss) == (full, frozenset(), "")
    g = base.who(s)["id"]; base.set_key(g, "OPENROUTER_API_KEY", "sk-own"); base.set_key(g, "AZURE_SPEECH_REGION", "westeurope")
    assert see() == ({"OPENROUTER_API_KEY": "sk-own", "AZURE_SPEECH_REGION": "westeurope", "ELEVENLABS_API_KEY": "el-boss"}, {"ELEVENLABS_API_KEY"}, "Анна")
    base.put("update user set off=1 where id=?", boss["id"]); assert see()[1:] == (frozenset(), ""); base.put("update user set off=0, payer=0"); assert "ELEVENLABS_API_KEY" not in see()[0]
    alone = base.who(base.join(base.invite(boss["id"]), "Сам", "длинный пароль")); assert base.purse(alone) == ({}, frozenset(), "") and not base.invited(base.invite(1, admin=True, payer=1))["payer"]


def test_old_base_learns_who_pays(base):
    """База, начатая раньше, получает новый столбец, люди остаются и платят сами."""
    import sqlite3
    base.HOME.mkdir(parents=True, exist_ok=True); c = sqlite3.connect(base.HOME / "tutor.sqlite3")
    c.executescript("create table user(id integer primary key, name text, key text unique, pass text, admin int default 0, off int default 0, at int, prefs text default '{}'); create table invite(hash text primary key, by int, at int, till int, note text default '', admin int default 0, used int); insert into user(name,key,admin) values('Анна','анна',1); insert into invite(hash,till) values('x',9999999999)"); c.close()
    assert base.one("select name,payer from user") == dict(name="Анна", payer=0) and base.one("select payer from invite")["payer"] == 0


def test_owner_pays_and_sees_it(base, monkeypatch):
    """Сайт целиком: приглашение «за мой счёт» → человек вошёл, всё подключено, значений ключей ему не показали, расход виден хозяину, переключатель забирает ключи сразу."""
    import asyncio
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    import site_api
    monkeypatch.setenv("LT_SITE", "1"); monkeypatch.setattr(base, "SITE", True); boss = base.join(base.invite(None, admin=True), "Анна", "длинный пароль"); base.deliver({"OPENROUTER_API_KEY": "sk-boss"})

    async def go():
        app = web.Application(middlewares=[site_api.door]); app.add_routes(site_api.R)

        async def buy(_): api.count({"cost": .25}); api.count({"cost": 0}); return web.Response(text=api.env("OPENROUTER_API_KEY") or "нет")
        app.router.add_get("/api/buy", buy)
        async with TestClient(TestServer(app)) as c:
            async def ask(who, path, d=None):
                r = await (c.get(path, headers={"Cookie": f"lt={who}"}) if d is None else c.post(path, json=d, headers={"Cookie": f"lt={who}"})); t = await r.text(); return json.loads(t) if t[:1] in "{[" else t
            t = (await ask(boss, "/api/people", dict(invite="Другу", paid=True)))["token"]; assert (await (await c.get("/api/invited?token=" + t)).json()) == dict(note="Другу", paid=True)
            z = (await ask(boss, "/api/people"))["invites"][0]; await ask(boss, "/api/people", dict(pending=z["id"], paid=False)); assert not base.invited(t)["payer"]; await ask(boss, "/api/people", dict(pending=z["id"], paid=True))
            guest = base.join(t, "Гость", "длинный пароль"); g = base.who(guest)["id"]; me = await ask(guest, "/api/me")
            assert me["host"] == "Анна" and me["keys"]["OPENROUTER_API_KEY"] == "хозяина" and "sk-boss" not in json.dumps(me) and (await ask(boss, "/api/me"))["keys"]["OPENROUTER_API_KEY"] == "свой"
            assert [await ask(w, "/api/buy") for w in (guest, guest, boss)] == ["sk-boss"] * 3
            row = lambda d: {x["name"]: (x["paid"], x["usd"]) for x in d["people"]}; assert row(await ask(boss, "/api/people")) == {"Анна": (0, .25), "Гость": (1, .5)}
            assert "только хозяин" in await ask(guest, "/api/people", dict(user=g, paid=True))
            await ask(boss, "/api/people", dict(user=g, paid=False)); assert await ask(guest, "/api/buy") == "нет" and (await ask(guest, "/api/me"))["host"] == ""
    asyncio.run(go())


def test_guest_is_told_whom_to_ask():
    """Кончились деньги или предел: хозяину — где пополнить, гостю — кому сказать, без ссылок в чужой кабинет."""
    say = lambda status, text="{…}", who="OpenRouter": str(api.failed("Собеседник", who, status, text)); assert "openrouter.ai/settings/credits" in say(402) and "предела расходов" in say(403, "Key limit exceeded") and "подожди" in say(402, "openrouter_in_flight_budget") and "прав" in say(403)
    a, b = api.lent.set(frozenset({"OPENROUTER_API_KEY"})), api.host.set("Анна")
    try: assert all("платит: Анна" in t and "openrouter.ai" not in t for t in (say(401), say(402), say(403, "Key limit exceeded"))) and "Анна" not in say(429) and "Анна" not in say(401, who="ElevenLabs")
    finally: api.lent.reset(a); api.host.reset(b)


# ---------- тренировка звуков ----------
@pytest.mark.parametrize("code", LANGS)
def test_drills_match_reading_rules(code):
    """В каждом упражнении отмеченные буквы и правда звучат нужным звуком, пары на слух различаются, у каждого звука есть слог или слово и фраза."""
    from tutor import drills
    assert drills.check(code) == [] and len(drills.book(code)) >= 8 and all({"word", "phrase"} <= {x["kind"] for x in s["steps"]} for s in drills.book(code).values())


def test_level_scale():
    """Чистота: 75 — так говорят 97 носителей из 100; чем вероятнее другой звук, тем ниже."""
    q = (-6, -3, 0, 2, 5); z = [assess.level(q, x) for x in (-9, -6, -3, 0, 2, 5, 9, 14, 99)]
    assert z == [97, 97, 92, 84, 75, 55, 30, 5, 5]
    a = object.__new__(assess.Assessor); a.lim = dict(th=1, word=dict(th=2)); assert [a.limits([["a"]] * n)["th"] for n in (1, 2, 3)] == [2, 2, 1]


def told(*words):
    """Разбор для тренировки: [(слово, [(звук, уровень, что послышалось)])]."""
    return dict(issues=[], words=[dict(text=w, beat=None, stress=None, phones=[dict(want=p, heard=h or p, verdict="error" if h else "ok", kind="sound" if h else "", level=v, long=None, start=i / 10, end=i / 10 + .1) for i, (p, v, h) in enumerate(ps)]) for w, ps in words])


def test_drill_judges_only_its_sound():
    """Уровень — у отмеченного звука, подсказка — под то, что послышалось вместо него; сказано совсем другое — не судим."""
    from tutor import drills
    s = drills.book("cs")["ř"]; w = next(x for x in s["steps"] if x["kind"] == "word"); ps = cs.phonemize(w["text"])[0][1]; hit = drills.places("cs", s, w["text"], w["hits"])[0][1]
    say = lambda v, h="", rest=95: drills.judge("cs", s, w["text"], told((w["text"], [(p, v if i == hit else rest, h if i == hit else "") for i, p in enumerate(ps)])))
    good, bad = say(88), say(40, "ʒ"); assert good["got"] and good["level"] == 88 and not good["tip"] and not bad["got"] and bad["level"] == 40 and bad["letter"] == s["heard"]["ʒ"]["letter"] and bad["tip"] == s["heard"]["ʒ"]["tip"]
    assert say(40, "ʒ", rest=10)["why"] == "other" and drills.judge("cs", s, w["text"], dict(words=[]))["why"] == "quiet"
    all_ = told((w["text"], [(p, 95, "") for p in ps])); see = lambda **k: drills.judge("cs", s, w["text"], all_ | k).get("why"); full = " ".join(ps)
    assert [see(heard=full), see(heard=""), see(heard=full, rival=9), see(heard=full, gap=20), see(heard="a", gap=20)] == [None, "quiet", "other", "other", "quiet" if len(ps) > 3 else "other"]      # другое слово упражнения подходит лучше; не похоже ни на что; почти тишина


def test_silence_and_other_words_are_not_praised():
    """Настоящим слухом: тишина и шорох — «не расслышал», соседнее слово того же упражнения — «другое слово», хотя нужный звук в нём есть."""
    import numpy as np
    from tutor import drills
    if "cs" not in ready() or not drills.sample("cs", "čaj").exists(): pytest.skip("слух или образцы не скачаны")
    s = drills.book("cs")["č"]; a = assess.Assessor("cs"); T = [x["text"] for x in s["steps"]]; r = np.random.default_rng(1)
    say = lambda x, text: drills.judge("cs", s, text, a(np.concatenate([np.zeros(3200, np.float32), x, np.zeros(3200, np.float32)]), text, False, None, drills.aim("cs", s, text), T))
    x = audio.load(drills.sample("cs", "čaj")); assert say(x, "čaj")["got"] and say(x, "černý")["why"] == "other"
    assert say(np.zeros(16000, np.float32), "čaj")["why"] == "quiet" and say(r.normal(0, .003, 16000).astype(np.float32), "čaj")["why"] == "quiet"


def test_drill_aims_at_usual_swaps():
    """В тренировке звук сравнивают с его обычными подменами: общая мерка спорит, только если вышло совсем другое; «мил» вместо «мыл» — ошибка, а не «не расслышал»."""
    from tutor import drills
    s = drills.book("ru")["ы"]; g = drills.aim("ru", s, "мыл"); assert g["at"] == {(0, 1)} and set(g["to"]) == set(s["heard"]) and drills.aim("ru", next(x for x in drills.book("ru").values() if x["kind"] == "stress"), "мыл") is None
    say = lambda own, near, side=95, h="ˈa": drills.judge("ru", s, "мыл", told(("мыл", [("m", side, "mʲ" if side < 50 else ""), ("ˈɨ", own, "" if own > 74 else h), ("ɫ" if "ɫ" in ru.PHONES else "l", 95, "")])) | dict(aim=[(0, 1, near, "ˈi")]))
    assert say(95, 20)["heard"] == "ˈi" and not say(95, 20)["got"] and say(65, 90)["got"] and say(40, 90)["heard"] == "ˈa" and not say(5, 5, 5, "ˈi")["unsure"] and say(5, 5, 5)["unsure"]
    a = object.__new__(assess.Assessor); a.at = {"i": 0, "ˈi": 1, "ˈɨ": 2, "ɨ": 3}; assert a.swaps("ˈɨ", ["i", "ɨ"]) == [0, 1]


@pytest.mark.parametrize("code", LANGS)
def test_any_issue_leads_to_a_drill(code):
    """Какой бы ни была пометка — чужой звук, пропуск, долгота, слог ударения, — поиск тренировки не падает, а ударение ведёт к ударению."""
    from tutor import drills
    L = lang(code); word = L.phonemize(drills.book(code)[next(iter(drills.book(code)))]["steps"][1]["text"])[0][0]
    for want in L.PHONES:
        for heard in ["∅", *list(L.PHONES)[::7]]:
            drills.of(code, dict(kind="missing" if heard == "∅" else "sound", want=want, heard=heard, word=word))
    if L.STRESS:
        assert drills.book(code)[drills.of(code, dict(kind="stress", want=2, heard=1, word=word))]["kind"] == "stress"


def talker(base, monkeypatch, wait=0, broken=False):
    """Разговор на подставных моделях: ученик говорит «Praga», слух думает wait секунд, broken — собеседник не отвечает."""
    import numpy as np
    from aiohttp import web
    import server
    async def gives(x): return x
    async def slow(*a, **k): await asyncio.sleep(wait); return dict(words=[], issues=[dict(word="Praga", show="Praga", kind="sound", level=0, bad=90, red=True, text="нужно h", say="Praha.")], text="Praga je krásná")
    async def reply(*a, **k):
        if broken: raise RuntimeError("Собеседник молчит")
        for s in ("Ano, moc hezké město, viď. ", "Byla jsem tam v létě. ", "A co se ti líbí?", " ### Да"): yield s
    async def voice(http, s, *a): yield 16000, b"\0" * 320
    for f, k, v in ((server, "analyse", slow), (server, "layers", lambda *a: gives(None)), (server, "body_wav", lambda r: gives(np.zeros(16000, np.float32))), (server.speech, "transcribe", lambda *a: gives("Praga je krásná")), (server.speech, "speak", voice),
                    (server.lexicon, "restore", lambda h, t, *a: gives(t)), (server.commands, "recognise", lambda *a: gives(None)), (server.api, "reply", reply), (server.drills, "levels", lambda *a: {})):
        monkeypatch.setattr(f, k, v)
    monkeypatch.setitem(server.A, "cs", 1); monkeypatch.setattr(server, "HTTP", None, raising=False)
    @web.middleware
    async def me(req, handler): req["user"] = base.owner(); return await handler(req)
    app = web.Application(middlewares=[me]); app.add_routes([web.post("/t", server.h_turn)]); return app


async def tell(c, q):
    return [json.loads(x) for x in (await (await c.post("/t?pair=ru-cs&lang=cs&pick=1&" + q)).text()).splitlines()]


@pytest.mark.parametrize("mode, wait", [("fix", 0), ("fix", .9), ("drill", .9)])
def test_correction_finds_its_place(base, monkeypatch, mode, wait):
    """Разбор готов — поправка звучит первой. Ещё считается (сервер без видеокарты) — собеседник сначала откликается на смысл, вопрос оставляет на конец. «С повтором» разбора ждёт всегда."""
    from aiohttp.test_utils import TestClient, TestServer
    async def go():
        async with TestClient(TestServer(talker(base, monkeypatch, wait))) as c: return await tell(c, f"mode={mode}&sid={mode}{wait}")
    z = asyncio.run(go()); say = next(x for x in z if x["t"] == "say"); fix = say["text"][say["after"]:say["after"] + say["fix"]]; heard = " ".join(x["text"].strip() for x in z if x["t"] == "audio")
    assert not [x for x in z if x["t"] == "error"] and "Praha" in fix and heard == say["text"]      # что слышно, то и на экране
    assert (say["text"].endswith("líbí?") and say["text"][:say["after"]].strip() == ("Ano, moc hezké město, viď. Byla jsem tam v létě." if wait else "")) if mode == "fix" else say["text"] == fix.strip()
    page = diary.text(base.folder(1, "ru", "cs"), next(x for x in z if x["t"] == "done")["talk"]); assert f"[{fix.strip()}]" in page


def test_correction_sounds_even_if_companion_fails(base, monkeypatch):
    """Собеседник не ответил, а слух ещё думает: поправку всё равно услышим, реплика попадёт в журнал."""
    from aiohttp.test_utils import TestClient, TestServer
    async def go():
        async with TestClient(TestServer(talker(base, monkeypatch, .5, broken=True))) as c: return await tell(c, "mode=fix&sid=broken")
    z = asyncio.run(go()); get = lambda t: next(x for x in z if x["t"] == t); assert "Praha" in get("say")["text"] and any(x["t"] == "audio" for x in z) and "молчит" in get("error")["text"] and get("done")["turn"]
    assert "молчит" in base.read(base.folder(1, "ru", "cs"), get("done")["talk"])[0]["errors"][0]


def test_deaf_moment_leaves_a_trace(base, monkeypatch):
    """Распознавание не ответило: ученик видит почему, и в журнале остаётся, что случилось; пустой записью голоса это не считается."""
    from aiohttp.test_utils import TestClient, TestServer
    import server
    async def deaf(*a): raise RuntimeError("Распознавание молчит")
    async def go():
        app = talker(base, monkeypatch); monkeypatch.setattr(server.speech, "transcribe", deaf)
        async with TestClient(TestServer(app)) as c: return await tell(c, "mode=fix&sid=deaf&cut=2")
    z = asyncio.run(go()); f = base.folder(1, "ru", "cs"); t = base.read(f, z[-1]["talk"])[0]
    assert [x["t"] for x in z] == ["error", "done"] and t["errors"] == ["Распознавание молчит"] and t["cut"] == 2 and not t["wav"] and "сбой: Распознавание молчит" in diary.text(f, z[-1]["talk"])


def test_interrupted_answer_stays_interrupted(base, monkeypatch):
    """Перебили, пока слух думал: прежний ответ не возвращается ни в память собеседника, ни на экран."""
    from aiohttp.test_utils import TestClient, TestServer
    import server
    async def go():
        async with TestClient(TestServer(talker(base, monkeypatch, .6))) as c:
            old = asyncio.create_task(tell(c, "mode=fix&sid=cut")); await asyncio.sleep(.4); new = await tell(c, "mode=fix&sid=cut&cut=0"); return await old, new
    old, new = asyncio.run(go()); H = server.TALK[(base.owner()["id"], "cut")].hist
    assert not [x for x in old if x["t"] in ("say", "done")] and new[-1]["t"] == "done" and [x["content"] for x in H if x["role"] == "assistant"][0] == "…(перебит)" and len(H) == 4


def test_lost_connection_does_not_double_the_record(base, monkeypatch):
    """Связь оборвалась на последнем слове: реплика уже в журнале, второй раз её не пишем."""
    from aiohttp import web
    from aiohttp.test_utils import TestClient, TestServer
    real = web.StreamResponse.write
    async def write(self, data):
        if b'"t": "done"' in data: raise ConnectionResetError
        await real(self, data)
    async def go():
        app = talker(base, monkeypatch); monkeypatch.setattr(web.StreamResponse, "write", write)
        async with TestClient(TestServer(app)) as c: await tell(c, "mode=fix&sid=lost")
    asyncio.run(go()); assert [t["n"] for t in base.talks(base.folder(1, "ru", "cs"))] == [1]


def test_voice_of_any_rate():
    """Голоса звучат в разных частотах, а Opus знает не все: образец хранится и читается при любой, той же длины и высоты."""
    import io
    import numpy as np
    import soundfile as sf
    for sr in (16000, 22050, 24000, 44100, 48000):
        y, r = sf.read(io.BytesIO(audio.opus(np.sin(2 * np.pi * 440 * np.arange(sr) / sr).astype(np.float32) / 2, sr))); assert abs(len(y) / r - 1) < .05 and abs(np.abs(np.fft.rfft(y)).argmax() * r / len(y) - 440) < 3, sr


@pytest.mark.parametrize("code", LANGS)
def test_any_letter_has_a_known_sound(code):
    """Köln, Łódź, Erdoğan: чужая буква не роняет разбор — каждый звук из правил чтения известен слуху."""
    L = lang(code); known = {*L.PHONES, *L.FOLD}; s = [chr(c) for a, b in ((0x41, 0x250), (0x400, 0x530)) for c in range(a, b) if chr(c).isalpha()]
    assert not {p: w for w in (*s, *(f"m{c}k" for c in s), "Köln", "Müller", "Łódź", "Erdoğan", "Ångström", "Señor", "façade") for _, ps in L.phonemize(w) for p in ps if p not in known}


def test_failure_in_plain_words(capsys):
    """Своё сообщение — как есть, ошибка программы — простыми словами, а след остаётся в журнале сервера."""
    from tutor import api
    assert api.plain(RuntimeError("Нет ключа")) == "Нет ключа" and "Сбой" in api.plain(KeyError("i")) and "KeyError" in capsys.readouterr().err and "Связь" in api.plain(ConnectionError("x"))


def test_long_takes_fit_into_memory():
    """На сервере 1,9 ГБ: варианты считаются порциями с тем же ответом; память о прошлых записях ограничена."""
    import numpy as np
    import server
    from tutor import score
    r = np.random.default_rng(1)
    lp = np.log(r.dirichlet(np.ones(12), 400)).astype(np.float32); ids = r.integers(1, 12, 40).tolist(); sp = score.align(lp, ids); a = score.margins(lp, ids, sp, "cpu"); one, score.PORTION = score.PORTION, 2000
    try: assert np.allclose(a, score.margins(lp, ids, sp, "cpu"), atol=1e-4) and a.shape == (40, 12)
    finally: score.PORTION = one
    server.LAST.clear(); [server.remember(str(k), np.zeros(58 * 16000, np.float32), {}, 1) for k in range(30)]; assert list(server.LAST) == [str(k) for k in range(20, 30)]; server.LAST.clear()


def test_drill_sound_of_two():
    """«Ou» — один звук для ученика и два для слуха: судим оба, буквы на экране — одни."""
    from tutor import drills
    s = drills.book("cs")["ou"]; p = drills.places("cs", s, "koupit"); assert s["seq"] and [q[:2] for q in p] == [(0, 1), (0, 2)] and p[0][2] == p[1][2] == [1, 3]
    assert drills.places("cs", s, "kopit") == [] and drills.of("cs", dict(kind="sound", want="u", heard="∅", word="koupit")) == "ou" and drills.of("cs", dict(kind="sound", want="o", heard="a", word="kopit")) != "ou"


def test_skill_grows_and_comes_back(base):
    """Чисто — звук вернётся через день, три, неделю; не вышло — завтра; разговор двигает уровень понемногу; «На слух» помнит долю верных."""
    from tutor import drills
    f = base.folder(base.owner()["id"], "ru", "cs"); days = lambda: round((base.sounds(f)["ř"]["due"] - base.time.time()) / base.DAY); ago = lambda: base.put("update skill set due=0")
    base.learn(f, {"ř": [40]}, "ř"); assert days() == 1 and base.sounds(f)["ř"]["step"] == 0
    base.learn(f, {"ř": [90]}, "ř"); x = base.sounds(f)["ř"]; assert 40 < x["level"] < 90 and (x["best"], x["tries"]) == (90, 2) and days() == 1
    due = []
    for _ in range(3):
        ago(); base.learn(f, {"ř": [90]}, "ř"); due.append(days())
    assert due == sorted(due) and due[-1] > due[0] and base.sounds(f)["ř"]["level"] > 75
    lv = base.sounds(f)["ř"]["level"]; base.learn(f, {"ř": [20]}); assert 0 < lv - base.sounds(f)["ř"]["level"] < 25
    ago(); base.learn(f, {"ř": [30]}, "ř"); assert days() == 1 and next(b for b in drills.board(f) if b["id"] == "ř")["level"] < 75
    assert base.hearing(f, "ř") is None; [base.hear(f, "ř", r) for r in (True, False, True, True)]; h = base.hearing(f, "ř"); assert h["n"] == 4 and 50 < h["rate"] < 100
    d = drills.details(f, "ř", "tři"); assert d["steps"][0]["text"] == "tři" and d["steps"][0]["hit"] == [1, 2] and d["hearing"]["n"] == 4 and drills.today(f)["sound"]["id"]


@pytest.mark.parametrize("code", LANGS)
def test_every_drill_has_a_voice(code):
    """Образцы записаны заранее: без них тренировка молчит. Допускаем один пропуск из пятидесяти."""
    from tutor import drills
    need = [x["text"] for s in drills.book(code).values() for x in s["steps"]]; have = [drills.sample(code, t).exists() for t in need]
    if not any(have):
        pytest.skip("образцы не скачаны")
    assert sum(have) / len(have) > .98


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
