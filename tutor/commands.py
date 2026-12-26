"""Просьбы голосом посреди разговора: «не придирайся», «говори медленнее», «давай по-чешски».

Явную просьбу узнаёт код — сразу и бесплатно. Реплику, где есть похожее слово, разбирает дешёвая модель: просит он или рассказывает и о чём просит. Остальные реплики никуда не ходят.
"""
import asyncio
import re

from . import api

MODEL, WAIT = "deepseek/deepseek-v4.1-flash-1214", 1.6
# что изменить → чем это говорят. «=» — ровно столько, «+/-» — на ступень
CORE = [
    ({"pick": "=0"}, r"не придира\w+( ко мне)?|хватит придираться|перестань придираться|не цепля\w+( к словам)?|будь (по)?мягче|(по)?мягче|buď (na mě )?mírn\w+|nehnidopiš|nebuď tak přísn\w+"),
    ({"mode": "chat"}, r"не (поправля|исправля|перебива|прерыва)\w+( меня)?|(хватит|перестань|прекрати|не надо|не нужно) (меня )?(поправлять|исправлять|перебивать)( меня)?|без (поправок|исправлений)|(просто )?(поболта\w+|поговорим просто)|просто (поговорим|побеседуем)|(включи |режим |в )?(обычн\w+ |просто )?бесед\w+|neopravuj( mě)?|nepřerušuj( mě)?|(přestaň|nemusíš) mě opravovat|bez oprav|jen(om)? si povíd\w+|(prostě|jen) si popovíd\w+"),
    ({"pick": "=3", "mode": "fix"}, r"(поправляй|исправляй)( меня)? (всё|все|каждую (мелочь|ошибку)|все ошибки|любую ошибку)|придира\w+( ко (мне|всему))?|opravuj( mě)? (všechno|každou chybu|všechny chyby)"),
    ({"pick": "+1"}, r"(будь |быть )?(по)?строже|buď přísnější|přísněji"),
    ({"mode": "fix"}, r"(поправляй|исправляй)( меня)?( сразу)?|(снова )?(поправляй|исправляй) меня|(поправлять|исправлять)( меня)?|(включи |режим )?(с )?поправк\w+|opravuj mě( hned)?"),
    ({"mode": "drill"}, r"(по)?тренир(уемся|уй меня|оваться|овка)|(начнём|устроим|включи|режим) тренировк\w+|проси (меня )?повторять|(budeme |pojďme |začneme )?(trénovat|trénujme|trénink)"),
    ({"mode": "scene"}, r"(сценк|сценари)\w+( в кафе| у врача| на вокзале| в магазине| на рынке)?|(разыгра\w+|сыграем|устроим|включи|начнём|режим)( \w+)? ?(сценк\w+|сценари\w+)?( в кафе| у врача| на вокзале| в магазине| на рынке| про квартиру)?|(потренируем|представим,? что мы)( сценку)? (в кафе|у врача|на вокзале|в магазине|на рынке)|(zahrajeme|zahrajme|zahrát)( si)?( scénku)?( v kavárně| u lékaře| u doktora| na nádraží| v obchodě)?"),
    ({"rate": "-1"}, r"(говори|говорить|скажи|отвечай)?( \w+)? ?(по)?медленнее|не так быстро|(слишком|очень) быстро( говоришь)?|не торопись|не спеши|(mluv|mluvit|říkej)?( \w+)? ?pomaleji|(moc|příliš) rychle|ne tak rychle|zpomal"),
    ({"rate": "+1"}, r"(говори|говорить|отвечай)?( \w+)? ?(по)?быстрее|(слишком|очень) медленно( говоришь)?|(mluv|mluvit)?( \w+)? ?rychleji|zrychli"),
    ({"rate": "=0"}, r"говори (с )?(обычн|нормальн)\w+( скорост\w+)?|(с )?(обычн|нормальн)\w+ скорост\w+|mluv normálně"),
    ({"voice": "+1"}, r"(смени|поменяй|измени|дай|включи|хочу) (\w+ )?голос|друг(ой|им) голос(ом)?|(změň|jiný|jiným) hlas(em)?"),
    ({"end": "=1"}, r"(за)?(кончим|канчива\w+)( на сегодня| разговор| на этом)?|(на сегодня|пока) (вс[её]|хватит|достаточно)|(skončíme|skončeme|ukončit|dneska stačí|pro dnešek stačí)( pro dnešek)?"),
]
# «давай по-чешски», «перейдём на английский», «mluv rusky», «let's speak Spanish»: по-русски, корень прилагательного, на других языках
TONGUE = {"cs": ("чешск", "česky|na češtinu|do češtiny|czech|чеськ\\w+|checo"), "ru": ("русск", "rusky|na ruštinu|do ruštiny|russian|російськ\\w+|ruso"), "uk": ("украинск", "ukrajinsky|na ukrajinštinu|ukrainian|українськ\\w+|ucraniano"),
          "en": ("английск", "anglicky|na angličtinu|english|англійськ\\w+|inglés"), "es": ("испанск", "španělsky|na španělštinu|spanish|іспанськ\\w+|español")}
CORE += [({"lang": c}, rf"(говори|говорить|поговорим|перейд[её]м|перейди|переходи|переключ\w+|хочу|можем|теперь|учим)( \w+)? (по[- ]{a}и|на {a}\w+)|(по[- ]{a}и|на {a}\w+)( (по)?говори\w*)?|"
                       rf"(mluv|mluvme|pojďme|můžeme|budeme|přepni|speak|let's speak|let's talk|talk|switch to|говори|говорімо|поговоримо|перейдімо на|розмовляймо|habla|hablemos|vamos a hablar)( \w+)? ({b})|({b})( mluv\w*)?") for c, (a, b) in TONGUE.items()]
CORE = [(d, re.compile(r)) for d, r in CORE]
NEED = re.compile(r"давай|можешь|можно|пожалуйста|теперь|лучше|хочу|prosím|pojď|teď|můžeš|můžeme|radši|let's|please|давай(те)?|хочу|vamos|por favor|будь ласка")          # одно «по-чешски» — это ответ, а не просьба
FILL = re.compile(r"\b(слушай|слышишь|послушай|ну|а|и|но|да|так|вот|ладно|хорошо|окей|ок|пожалуйста|теперь|тогда|лучше|можешь|можно|мог(ла)? бы|давай(те)?|немного|чуть|чуть-чуть|сейчас|дальше|со мной|опять|снова|меня|мне|ты|уже|прошу|маша|лев|харпер|грант|hele|poslouchej|no|a|tak|dobře|prosím( tě| vás)?|teď|můžeš|mohl[a]? bys|trochu|raději|radši|se mnou|ty|jo|pojď(me)?|my)\b")
# объяснение к просьбе новой темой не считается
WHY = re.compile(r"\W*(я )?(ничего )?(не (успеваю|понимаю|понял|поняла|разобрал\w*|расслышал\w*)|устал[а]?|запутал\w+|сбиваюсь|спасибо|это (бесит|мешает|сбивает)|nerozumím|nestíhám|děkuj\w+|díky|jsem unaven\w+|to mě ruší)( \w+)?\W*")
SCENE = {"cafe": "кафе|kavárn|restaurac", "doctor": "врач|доктор|lékař|doktor", "station": "вокзал|поезд|nádraží|vlak", "shop": "магазин|рын|obchod|trh", "flat": "квартир|byt"}
NET = re.compile(r"придир|поправ|исправ|ошиб|строж|мягч|ж[её]стч|жале|косяк|мелоч|занудств|замечани|медлен|быстр|скорост|тормоз|помедл|потих|ускор|тороп|чешск|русск|сцен|сыгра|разыгр|потренир|трениров|размин|голос|останавлив|перебив|прерыва|закончим|oprav|chyb|přísn|připom|pomal|rychl|normáln|česk|češtin|rusk|ruštin|scén|zahr|trén|procvič|hlas|zastav|přeruš|maličk|skonč"
                 r"|украинск|английск|испанск|повільн|швидш|виправл|помил|суворіш|українськ|англійськ|іспанськ|чеськ|російськ|закінч|розігра|тренува|slow|fast|speed|correct|mistake|strict|interrupt|english|spanish|czech|russian|ukrainian|voice|role|practi[sc]e|finish|stop|despacio|rápid|corrig|corrij|error|estrict|interrump|español|inglés|checo|ruso|ucraniano|termin|practi[qc]|escena", re.I)
KEYS = {"мягче": {"pick": "-1"}, "только важное": {"pick": "=0"}, "строже": {"pick": "+1"}, "каждую ошибку": {"pick": "=3", "mode": "fix"}, "не поправлять": {"mode": "chat"}, "поправлять сразу": {"mode": "fix"}, "тренировка": {"mode": "drill"}, "сценка": {"mode": "scene"},
        "медленнее": {"rate": "-1"}, "быстрее": {"rate": "+1"}, "обычная скорость": {"rate": "=0"}, "чешский": {"lang": "cs"}, "русский": {"lang": "ru"}, "украинский": {"lang": "uk"}, "английский": {"lang": "en"}, "испанский": {"lang": "es"}, "другой голос": {"voice": "+1"}, "закончить": {"end": "=1"}}
ASK = """Человек вслух говорит с голосовым репетитором языка, чаще всего — просто о жизни. Его реплика: «{t}»
Обращается ли он этой репликой к самому репетитору с просьбой изменить, как идёт разговор? Возможные просьбы:
мягче (меньше придирок); только важное; строже; каждую ошибку; не поправлять (не перебивать, дать договорить); поправлять сразу; тренировка; сценка (разыграть роли); медленнее; быстрее; обычная скорость; чешский, русский, украинский, английский, испанский (дальше говорить на этом языке); другой голос; закончить.
Если он рассказывает о себе или других, цитирует кого-то, отвечает на вопрос, спрашивает о языке или слове — ответ «нет».
Ответь только названием просьбы из списка или словом «нет»."""


def find(text: str) -> tuple[dict, bool]:
    """→ (что изменить, точно ли это просьба)."""
    out, rest = {}, 0; low = text.lower().replace("ё", "е"); need = bool(NEED.search(low))
    for part in re.split(r"[.,!?;:…—–]+| но | а то | потому что | protože ", text.lower()):
        p = " ".join(re.sub(r"[^\w\s-]", " ", part).split())
        if not p:
            continue
        bare = " ".join(FILL.sub(" ", p).split())
        hit = next((d for d, r in CORE if r.fullmatch(p) or bare and r.fullmatch(bare)), None)
        if hit and "lang" in hit and not need and len(p.split()) < 2:
            hit = None
        if hit:
            out |= hit
            if hit.get("mode") == "scene":
                out |= scene_of(low)
        elif bare and not WHY.fullmatch(p):
            rest += len(p.split())
    return out, bool(out) and not rest


def scene_of(text: str) -> dict:
    return next(({"scene": k} for k, r in SCENE.items() if re.search(r, text.lower())), {})


async def recognise(http, text: str) -> dict:
    d, sure = find(text)
    if sure or not NET.search(text) or len(text.split()) > 18:
        return d if sure else {}
    q = {"model": MODEL, "messages": [{"role": "user", "content": ASK.format(t=text)}], "max_tokens": 500, "reasoning": {"effort": "low"}, "usage": {"include": True}, **api.terms(MODEL)}
    try:
        r = (await asyncio.wait_for(http.post(api.URL + "/chat/completions", headers=api.headers(), json=q), WAIT)).json(); api.count(r.get("usage"))
        k = KEYS.get((r["choices"][0]["message"].get("content") or "").lower().strip(" .«»\"\n"), {})
        return k | (scene_of(text) if k.get("mode") == "scene" else {})
    except Exception:                                 # не успели узнать — считаем обычной репликой
        return {}


def apply(d: dict, now: dict) -> dict:
    """Просьба и нынешние настройки → только то, что и правда меняется."""
    top = dict(pick=3, rate=2); low = dict(pick=0, rate=-3); out = {}
    for k, v in d.items():
        if k in top:
            new = int(v[1:]) if v[0] == "=" else max(low[k], min(top[k], int(now.get(k, 0)) + int(v)))
        else:
            new = v
        if new != now.get(k) or k in ("scene", "voice", "end"):
            out[k] = new
    return out
