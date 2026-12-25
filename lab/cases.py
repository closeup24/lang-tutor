"""Набор «настоящая ошибка в звуке»: нейроголоса читают фразу верно и с нарочно испорченным словом.

Строка: вид ошибки | верная фраза | что прочитать | слово | номер звука (* — ударение) | что должно быть услышано | ожидаемый текст, если не верная фраза.
"""
import hashlib, sys
from concurrent.futures import ThreadPoolExecutor
import numpy as np, soxr
from tutor import DATA, api, audio
DIR = DATA / "errors"; DIR.mkdir(parents=True, exist_ok=True)
SETS = {"cs": """краткий вместо долгого|Mám rád černou kávu.|Mam rád černou kávu.|Mám|1|a
краткий вместо долгого|Chci být doma.|Chci byt doma.|být|1|ɪ
краткий вместо долгого|Prosím vás, kolik to stojí?|Prosim vás, kolik to stojí?|Prosím|4|ɪ
краткий вместо долгого|Letos bylo krásné léto.|Letos bylo krásné leto.|léto|1|ɛ
краткий вместо долгого|Tohle víno je dobré.|Tohle vino je dobré.|víno|1|ɪ
краткий вместо долгого|To je náš nový dům.|To je náš nový dum.|dům|1|u
краткий вместо долгого|Dáte si ještě kávu?|Dáte si ještě kavu?|kávu|1|a
долгий вместо краткого|Mám nový byt v Praze.|Mám nový být v Praze.|byt|1|iː
долгий вместо краткого|Dám si jedno pivo.|Dám si jedno pívo.|pivo|1|iː
долгий вместо краткого|Moje mama tady není.|Moje máma tady není.|mama|1|aː
долгий вместо краткого|To je dobrá voda.|To je dobrá vóda.|voda|1|oː
аканье и иканье|Otevřete prosím okno.|Otevřete prosím akno.|okno|0|a
аканье и иканье|Voda je studená.|Vada je studená.|Voda|1|a
аканье и иканье|Kolik je hodin?|Kalik je hodin?|Kolik|1|a
аканье и иканье|Já nemám čas.|Já nimám čas.|nemám|1|ɪ
ř|Řeka je hluboká.|Reka je hluboká.|Řeka|0|r
ř|Řeka je hluboká.|Žeka je hluboká.|Řeka|0|ʒ
ř|Jsou tam tři lidé.|Jsou tam tri lidé.|tři|1|r
ř|Dobře, děkuji.|Dobše, děkuji.|Dobře|3|ʃ
h|Mám hodně práce.|Mám chodně práce.|hodně|0|x
h|Praha je krásná.|Praga je krásná.|Praha|3|ɡ
h|Nahoře je hrad.|Nahoře je grad.|hrad|0|ɡ
ch|Kde je chleba?|Kde je hleba?|chleba|0|ɦ
ch|To je dobrý nápad, chytrý.|To je dobrý nápad, kytrý.|chytrý|0|k
ď ť ň|Děti jsou venku.|Dety jsou venku.|Děti|0|d
ď ť ň|Nic mi není.|Nyc mi není.|Nic|0|n
ď ť ň|Ty máš hodně času.|Ty máš hodne času.|hodně|3|n
ď ť ň|Kde je ta tichá ulice?|Kde je ta tychá ulice?|tichá|0|t
шипящие|Můj čaj je horký.|Můj caj je horký.|čaj|0|ts
шипящие|Co děláš?|Šo děláš?|Co|0|ʃ
шипящие|Máš čas?|Más čas?|Máš|2|s
звонкость|To je moje žena.|To je moje šena.|žena|0|ʃ
звонкость|Dáme si vodu.|Dáme si votu.|vodu|2|t
звонкость|Bydlím v domě.|Pydlím v domě.|Bydlím|0|p""", "ru": """ударение|Он звонит мне каждый день.|Он зво́нит мне каждый день.|звонит|*|1
ударение|Мы купили вкусные торты.|Мы купили вкусные торты́.|торты|*|2
ударение|Это очень красивый город.|Это очень кра́севый город.|красивый|*|1
ударение|Дай мне новый каталог.|Дай мне новый ката́лак.|каталог|*|2
ударение|Молоко стоит на столе.|Мо́лака стоит на столе.|Молоко|*|1
ударение|Завтра будет хорошая погода.|Завтра будет хорошая по́гада.|погода|*|1
ударение|Наш квартал большой.|Наш ква́ртал большой.|квартал|*|1
ударение|Трава сегодня мокрая.|Тра́ва сегодня мокрая.|Трава|*|1
ударение|Они живут в деревне.|Они живут в де́ривне.|деревне|*|1
ударение|Я забыл договор дома.|Я забыл до́говор дома.|договор|*|1
твёрдый и мягкий|Моя мать сейчас дома.|Моя мат сейчас дома.|мать|2|t
твёрдый и мягкий|Я люблю тебя.|Я лублю тебя.|люблю|0|l
твёрдый и мягкий|Это большой конь.|Это большой кон.|конь|2|n
твёрдый и мягкий|Вот новый стол.|Вот новый столь.|стол|3|lʲ
твёрдый и мягкий|Нет, спасибо.|Нэт, спасибо.|Нет|0|n
твёрдый и мягкий|Мой брат пришёл.|Мой брать пришёл.|брат|3|tʲ
твёрдый и мягкий|Я хочу пить.|Я хочу пит.|пить|2|t
твёрдый и мягкий|Это моё место.|Это моё мэсто.|место|0|m
твёрдый и мягкий|Дело уже сделано.|Дэло уже сделано.|Дело|0|d
г украинское|Вот нога, рука и голова.|Ось моя нога, рука та голова.|нога|2|ɣ|Ось моя нога, рука та голова.
г украинское|Там гора и город.|Це гора, а там город.|гора|0|ɣ|Цэ гора, а там город.
г украинское|Там голуби и гуси.|Ось голуби та гуси, там город.|голуби|0|ɣ|Ось голуби та гуси, там город.
г украинское|Там дорога и город.|Це дорога, а там погода.|дорога|4|ɣ|Цэ дорога, а там погода.
ы и и|Мышка бежит домой.|Мишка бежит домой.|Мышка|1|ˈi
ы и и|Это вкусный сыр.|Это вкусный сир.|сыр|1|ˈi
ы и и|Где ты был вчера?|Где ты бил вчера?|был|1|ˈi
шипящие|Где моя шапка?|Где моя сапка?|шапка|0|s
шипящие|Вот твоя щётка.|Вот твоя шотка.|щётка|0|ʂ
шипящие|Прошёл целый час.|Прошёл целый цас.|час|0|ts
шипящие|Это очень вкусный чай.|Это очень вкусный щай.|чай|0|ɕ
шипящие|Цапля стоит в воде.|Сапля стоит в воде.|Цапля|0|s
шипящие|Жук сидит на листе.|Зук сидит на листе.|Жук|0|z
звонкость|Собака громко лает.|Сопака громко лает.|Собака|2|p
звонкость|Дом стоит у реки.|Том стоит у реки.|Дом|0|t
звонкость|Зуб очень болит.|Суб очень болит.|Зуб|0|s
звонкость|Гора очень высокая.|Кора очень высокая.|Гора|0|k
звонкость|Жара сегодня сильная.|Шара сегодня сильная.|Жара|0|ʂ
р и л|Рыба очень свежая.|Лыба очень свежая.|Рыба|0|l
р и л|Тут стоит красная лампа.|Тут стоит красная рампа.|лампа|0|r
р и л|Рука уже не болит.|Лука уже не болит.|Рука|0|l
г, к, х|Город очень большой.|Хород очень большой.|Город|0|x
г, к, х|Нога уже не болит.|Ноха уже не болит.|Нога|2|x
г, к, х|Хлеб лежит на столе.|Клеб лежит на столе.|Хлеб|0|k
другой гласный|Лес очень большой.|Лис очень большой.|Лес|1|ˈi
другой гласный|Стол совсем чистый.|Стул совсем чистый.|Стол|2|ˈu
другой гласный|Дом стоит у реки.|Дам стоит у реки.|Дом|1|ˈa"""}
SETS = {k: [l.split("|") for l in v.splitlines()] for k, v in SETS.items()}
M, E, G = "microsoft/mai-voice-2.1", "elevenlabs/eleven-v4-turbo", "google/gemini-3.8-flash-lite-tts"
VOICES = {"cs": [(M, "cs-CZ-Harper:MAI-Voice-2.1"), (M, "cs-CZ-Grant:MAI-Voice-2.1"), (E, "sarah"), (E, "george"), (G, "Kore"), (G, "Puck")],
          "ru": [(E, "sarah"), (E, "george"), (M, "ru-RU-Masha:MAI-Voice-2.1"), (M, "ru-RU-Grant:MAI-Voice-2.1")]}
def cases(code, voice): return [s for s in SETS[code] if code == "cs" or voice[0] == E or s[4] != "*" and s[5] != "ɣ"]      # знак ударения и украинский понимает только ElevenLabs
def path(m, v, t): return DIR / (hashlib.sha1(f"{m}|{v}|{t}".encode()).hexdigest()[:16] + ".wav")
def get(a):
    m, v, t = a; p = path(*a)
    if not p.exists():
        d, sr = api.speak(t, m, v); x = np.frombuffer(d[:len(d) // 2 * 2], np.int16).astype(np.float32) / 32768
        p.write_bytes(audio.wav_bytes(soxr.resample(x, sr, 16000) if sr != 16000 else x))
    return p
def fetch(J):
    bad = []
    def one(a):
        try: get(a)
        except Exception as e: bad.append(f"{a}: {e}")
    with ThreadPoolExecutor(20) as ex: list(ex.map(one, J))
    print(f"записей {len(J)}, не вышло {len(bad)}", *bad[:4], sep="\n")
if __name__ == "__main__":
    for c in sys.argv[1:] or SETS: fetch(sorted({(*v, t) for v in VOICES[c] for s in cases(c, v) for t in s[1:3]}))
