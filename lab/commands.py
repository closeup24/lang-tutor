"""Просьбы голосом: узнаёт ли код и не принимает ли обычную речь за просьбу.   python lab/commands.py"""
import asyncio, json, sys
sys.path.insert(0, "lab")
import httpx
from report import save
from tutor import OUT, api, commands
YES = {"pick": "Не придирайся.|Слушай, не придирайся ко мне, пожалуйста.|Будь помягче.|Можешь быть построже?|Придирайся ко всему.|Поправляй всё.|Исправляй каждую ошибку.|Опять придираешься, хватит придираться!|Nebuď tak přísná.|Opravuj všechno, prosím.|Buď přísnější.",
       "mode": "Не поправляй меня.|Хватит меня поправлять, давай просто поболтаем.|Давай без поправок.|Поправляй меня.|Давай потренируемся.|Давай разыграем сценку в кафе.|Давай сценку у врача.|Слушай, а давай просто поговорим.|Не перебивай меня, я сбиваюсь.|Можешь меня поправлять?|Neopravuj mě, prosím.|Pojďme trénovat.|Zahrajeme si scénku v kavárně?|Přestaň mě opravovat.|Opravuj mě.",
       "rate": "Говори медленнее.|Можешь говорить помедленнее? Я не успеваю.|Не так быстро, пожалуйста.|Слишком быстро говоришь.|Говори побыстрее.|Помедленнее, пожалуйста.|Говори, пожалуйста, чуть медленнее, я ничего не понял.|Говори с обычной скоростью.|Mluv pomaleji, prosím.|Můžeš mluvit pomaleji? Nerozumím.|Ne tak rychle.|Mluv rychleji.",
       "lang": "Давай по-чешски.|А теперь давай поговорим по-чешски.|Перейдём на чешский.|Давай перейдём на русский.|Говори по-русски, пожалуйста.|Давай лучше по-русски, я устал.|Můžeme mluvit rusky?|Pojďme mluvit česky.|Переключись на чешский.",
       "voice": "Смени голос.|Можно другой голос?|Давай другим голосом.|Změň hlas, prosím.", "end": "Давай закончим на сегодня.|На сегодня хватит.|Заканчиваем.|Dneska stačí."}
NO = """Жена говорит: не придирайся.|Начальник вечно придирается ко мне.|Он говорит медленнее, чем я.|Я люблю, когда говорят медленно.|Учитель меня всё время поправлял.|Поправляй шапку, а то упадёт.|Мой сын уже хорошо говорит по-чешски.|По-чешски.|Как это будет по-чешски?|Я учу чешский уже два года.
Мы давно не говорили по-русски.|В кафе вчера было пусто.|Мы вчера разыграли брата.|Я тренируюсь три раза в неделю.|Сегодня была тренировка по футболу.|У неё очень красивый голос.|Он сменил голос, когда вырос.|Быстрее всего доехать на метро.|Поезд идёт медленнее автобуса.|Не спеши выключать чайник, говорит мама.
Мы закончили ремонт вчера.|Давай сварим борщ.|Давай поговорим о футболе.|Давай расскажу про кота.|Хочу другую работу.|Не перебивай аппетит, говорила бабушка.|Врач сказал не торопиться.|Я сказал ему: говори медленнее, а он не слушает.|На сегодня у меня ещё два заказа.|Хватит мне одной кошки.
Мне надо быть строже с детьми.|Она слишком быстро ездит.|Он быстро говорит, я не всё понял.|Можешь посоветовать кино?|Поправь меня, если я ошибаюсь, но это в Праге.|Просто мы с ним разные.|Я просто устал.|Хорошо поболтали с соседкой.|По-русски он почти не говорит.|Мы перешли на другую сторону.
Děti mluví rychleji než já.|Můj bratr mluví česky dobře.|Můj šéf mě pořád opravuje.|Učitelka mluvila moc rychle.|Vlak jede pomaleji.|Trénuju každý den.|Hrajeme fotbal v sobotu.|Má hezký hlas.|Skončil jsem v práci v pět.|Česky.|Učím se česky dva roky.|Máma říká, nebuď tak přísný.
Dneska jsem mluvil jenom rusky.|Pojďme do kavárny.|Byl jsem u doktora.|Auto je rychlejší.|Opravuju staré rádio.|Musím opravit kolo.|Jak se to řekne česky?|Nemluvím moc dobře.""".replace("\n", "|").split("|")
async def main():
    J = [(k, t) for k, v in YES.items() for t in v.split("|")] + [(None, t) for t in NO]
    if (OUT / "held.json").exists(): J += [tuple(x) for x in json.load(open(OUT / "held.json", encoding="utf8"))]        # чужие фразы: их придумала другая модель
    gate = asyncio.Semaphore(16)
    async with httpx.AsyncClient(timeout=30) as h:
        async def one(t):
            async with gate: return await commands.recognise(h, t)
        R = await asyncio.gather(*(one(t) for _, t in J))
    miss = [(t, r) for (k, t), r in zip(J, R) if k and not (k in r or k in ("pick", "mode") and ("mode" in r or "pick" in r))]; false = [(t, r) for (k, t), r in zip(J, R) if not k and r]; n = sum(k is not None for k, _ in J)
    print(f"просьб узнано {n - len(miss)} из {n}, обычных фраз принято за просьбу {len(false)} из {len(J) - n}; решил код {sum(bool(commands.find(t)[1]) for k, t in J if k)}, спросили модель {sum(bool(commands.NET.search(t)) and not commands.find(t)[1] for _, t in J)}; ${api.spent['usd']:.4f}")
    print("не узнано:", *miss, sep="\n   "); print("зря:", *false, sep="\n   "); save("commands", "all", dict(yes=n - len(miss), of=n, false=len(false), plain=len(J) - n))
if __name__ == "__main__": asyncio.run(main())
