"""Беседы без человека: ученика играет модель другой компании, отвечает настоящий репетитор (coach.py и догадка). Читать глазами: out/dialogs/<имя>.md

python lab/dialog.py after                      все ученики, оба языка
python lab/dialog.py after ru молчун спорщик    только эти
python lab/dialog.py luna --model openai/gpt-6-luna
python lab/dialog.py кафе cs уставший --scene cafe
python lab/dialog.py --price                    цена и скорость всех собеседников
python lab/dialog.py --compare before after …   слепое сравнение: два судьи из компаний, которых нет среди собеседников
"""
import argparse, asyncio, collections, json, random, re, statistics as st, sys, time
sys.path.insert(0, "lab")
import httpx
import numpy as np
import report
from tutor import OUT, api, audio, coach, lexicon, models, speech
DIR = OUT / "dialogs"; DIR.mkdir(exist_ok=True)
STUDENT = "moonshotai/kimi-k3.2-flash"; JUDGES = ["x-ai/grok-4.7", "z-ai/glm-5.4"]
WHO = {"молчун": "Сергей, 52 года, электрик. Отвечает одним-тремя словами. Не хамит, просто не привык болтать. Оживает (целое предложение!), только если задели его тему: рыбалка на Днепре, старые ламповые приёмники. На анкетные вопросы отвечает «нормально», «не знаю», «да так».",
       "болтун": "Лена, 34 года, парикмахер. Говорит по три-четыре предложения, перескакивает, вспоминает клиенток, соседку, кота Борю. Любит, когда подхватывают детали её историй, и обижается, когда их пропускают мимо ушей.",
       "уставший": "Игорь, 41 год, водитель автобуса, только что со смены. Сил нет, вопросы раздражают. Хочет просто посидеть и послушать что-нибудь занятное или поворчать про пробки. Если его допрашивают — огрызается.",
       "спорщик": "Марина, 29 лет, юрист. Не соглашается почти со всем, просит обосновать, ловит на общих словах и противоречиях. Уважает того, кто держит своё мнение и отвечает с юмором; поддакивание презирает.",
       "любопытный": "Паша, 19 лет, студент-биолог. Сам засыпает вопросами: почему так, а ты кто, а ты что любишь, а правда ли, что… Проверяет факты и замечает выдумки. Уклончивые ответы его расстраивают.",
       "новичок": "Оксана, 45 лет, бухгалтер, говорит с программой впервые и стесняется. Не знает, о чём говорить, часто теряется: «ой, а что сказать?». Понимает только простые короткие фразы.",
       "скачет": "Тимур, 26 лет, монтажник. Каждые две реплики резко меняет тему: то цена на гречку, то сон про лифт, то футбол. Через несколько реплик возвращается к старому («ну так что я там про лифт говорил?») и проверяет, помнят ли его.",
       "плохо слышно": "Вера, 38 лет, гуляет с собакой у дороги. Говорит обычно, по одному-два предложения: про собаку Тучу, про ремонт балкона, про то, что хочет научиться печь хлеб."}
PLAY = """Ты играешь ученика, который вслух болтает с голосовым репетитором {l}. Ты живой человек, а не помощник.
Кто ты: {w}
{x}
Правила: только слова, которые ученик произносит, — без кавычек, ремарок и смайликов. Живая устная речь: можно запинаться и не договаривать. Реагируй честно: интересно — раскрывайся, скучно или спросили опять то же — отвечай суше и прямо говори об этом. Если репетитор забыл сказанное, соврал или ответил не на то — заметь это. Не будь вежливее, чем живой человек. Не благодари без причины и не закругляй разговор."""
LANG = {"ru": ("русского языка", "Русский для тебя родной."), "cs": ("чешского языка", "Говоришь ПО-ЧЕШСКИ, хотя родной язык русский: простые слова, уровень A2, в каждой второй реплике естественная ошибка русскоязычного (падеж, род, порядок слов, русское слово вместо чешского). Новичок знает совсем мало, уровень A1.")}
FIRST = {"ru": {"молчун": "Привет.", "болтун": "Ой, привет! Слушай, у меня сегодня такая клиентка была, три часа её красили, а она в конце говорит: хочу как раньше!", "уставший": "Привет. Только давай без расспросов, я со смены.", "спорщик": "Ну здравствуй. Говорят, с тобой интересно. Что-то не верится.", "любопытный": "Привет! А ты вообще кто? Ты настоящий?", "новичок": "Здравствуйте… А что говорить-то надо?", "скачет": "Привет! Гречка опять подорожала, ты видел?", "плохо слышно": "Привет! Мы тут с собакой гуляем, она опять в лужу залезла."},
         "cs": {"молчун": "Dobrý den.", "болтун": "Ahoj! Dneska měla jsem v práci jednu paní, tři hodiny barvila jsem jí vlasy, a ona řekla, že chce jako předtím!", "уставший": "Ahoj. Já jsem moc unavený, celý den řídil autobus.", "спорщик": "Dobrý den. Říkají, že s tebou je zajímavě. Já nevěřím.", "любопытный": "Ahoj! A kdo ty jsi? Jsi opravdový člověk?", "новичок": "Dobrý den… Já nevím, co mluvit.", "скачет": "Ahoj! Pohanka zase je dražší, viděl jsi?", "плохо слышно": "Ahoj! Já jsem venku s psem, on zase byl v louže."}}
VOICE = {"ru": "ru-RU-Harper:MAI-Voice-2.1-Flash", "cs": "cs-CZ-Harper:MAI-Voice-2.1-Flash"}
async def ask(h, model, msgs, **kw):
    for k in range(4):
        try:
            r = await h.post(api.URL + "/chat/completions", headers=api.headers(), json={"model": model, "messages": msgs, "usage": {"include": True}, "reasoning": {"effort": "low"}, "max_tokens": 3000, **api.terms(model)} | kw); d = r.json(); api.count(d.get("usage"), model)
            if x := (d["choices"][0]["message"].get("content") or "").strip(): return x
        except (httpx.HTTPError, KeyError, ValueError): await asyncio.sleep(1 + k)
    raise RuntimeError(f"{model} не отвечает")
async def noisy(h, text, c, rng):
    """Как услышит распознавание на улице: голос, поверх него громкий шум дороги."""
    p = [(sr, x) async for sr, x in speech.speak(h, text, "microsoft/mai-voice-2.1-flash", VOICE[c])]
    w = audio.load(audio.wav_bytes(np.frombuffer(b"".join(x for _, x in p), np.int16).astype(np.float32) / 32768, p[0][0]))
    n = np.cumsum(rng.normal(0, 1, len(w))); n = (n - np.convolve(n, np.ones(400) / 400, "same")).astype(np.float32); n = n / n.std() + rng.normal(0, .5, len(w))
    return await speech.transcribe(h, (w + n * w.std() * 1.3).astype(np.float32) * .5, c) or "…"
async def talk(h, c, who, a):
    rng = np.random.default_rng(1); les = coach.Lesson(c); m = models.pick("talk", a.model); out = []; said = FIRST[c][who]; scene = a.scene
    sys_ = PLAY.format(l=LANG[c][0], w=WHO[who], x=LANG[c][1]); seen = [{"role": "system", "content": sys_}, {"role": "user", "content": "(Репетитор на связи, начинай.)"}]
    if a.scene:                                       # в сценке первым говорит репетитор
        said = "".join([x async for x in api.reply(h, [m], les.messages("", scene=a.scene, note=coach.ENTER), wait=12)]).split("###")[0].strip(); les.remember("", said); opening = said
        seen = [{"role": "system", "content": sys_ + "\nВы разыгрываете сценку. " + coach.SCENES[a.scene]["place"] + ". Твоя задача: " + coach.SCENES[a.scene]["task"] + "."}, {"role": "user", "content": said}]; said = await ask(h, STUDENT, seen, temperature=.9)
    for i in range(a.turns):
        seen.append({"role": "assistant", "content": said}); raw = await noisy(h, said, c, rng) if who == "плохо слышно" else said
        t0 = time.time(); text = await lexicon.restore(h, raw, c, 9); t1 = time.time(); full, first = "", None
        async for x in api.reply(h, [m, models.SPARE], les.messages(text, "A1" if who == "новичок" else "A2", scene=scene), wait=12):
            full += x; first = first or (time.time() - t1 if re.search(r"[.!?…]\s|#", full) else None)
        ans, _, tail = full.partition("###"); ans = ans.replace("#", "").strip(); scene = None if coach.EXIT in ans else scene; ans = ans.replace(coach.EXIT, ""); les.remember(text, ans)
        out.append(dict(said=said, raw=raw, text=text, answer=ans, notes=tail.strip(), first=round(first or time.time() - t1, 2))); seen.append({"role": "user", "content": ans})
        if i < a.turns - 1: said = await ask(h, STUDENT, seen, temperature=.9)
    mark = await ask(h, STUDENT, seen + [{"role": "user", "content": "(Разговор окончен. Выйди из роли и честно, как этот человек, ответь по-русски: хочется ли поговорить ещё — оценка 1–10, и одной фразой — что раздражало и что понравилось. Формат: «7. Раздражало: … Понравилось: …»)"}])
    return dict(lang=c, who=who, model=m, turns=out, student=mark, opening=opening if a.scene else "")
def show(d):
    L = [f"## {d['lang']} · {d['who']} · {d['model']}", ""] + ([f"**Репетитор:** {d['opening']}"] if d.get("opening") else [])
    for t in d["turns"]:
        L.append(f"**Ученик:** {t['said']}" + (f"  \n_расслышано:_ {t['raw']}" if t["raw"] != t["said"] else "") + (f"  \n_догадка:_ {t['text']}" if t["text"] != t["raw"] else "")); L.append(f"**Репетитор:** {t['answer']}" + (f"  \n_{t['notes']}_" if t["notes"] else ""))
    return "\n\n".join(L + [f"_Ученик после разговора:_ {d['student']}", ""])
def stats(D):
    A = [t["answer"] for d in D for t in d["turns"]]; q = [x.rstrip().endswith("?") for x in A]; f = sorted(t["first"] for d in D for t in d["turns"]); n = [float(m.group(1).replace(",", ".")) for d in D if (m := re.match(r"\D*(\d+(?:[.,]\d)?)", d["student"]))]
    return f"бесед {len(D)}, реплик {len(A)}: вопросом кончаются {np.mean(q):.0%}, слов в ответе {np.mean([len(x.split()) for x in A]):.0f}, первое предложение {st.median(f):.1f} с (90% ≤ {f[int(len(f) * .9)]:.1f}), догадка меняла текст {sum(t['text'] != t['raw'] for d in D for t in d['turns'])}, ученик ставит {np.mean(n):.1f}"
JUDGE = """Беседы одного и того же ученика с разными голосовыми собеседниками {l}. Ученик: {w}
С кем этому человеку живее и интереснее, к кому он вернётся завтра? Смотри на собеседника: отвечает ли на сказанное, помнит ли детали, есть ли своё мнение и юмор к месту, не допрашивает ли, не говорит ли общими словами, не топчется ли на одной шутке, не выдумывает ли факты и собственную жизнь, верен ли язык. Длину и вежливость не награждай. Используй всю шкалу.

{b}

Верни только JSON: {{"scores": [{{"n": 1, "score": 1-10, "why": "одна фраза"}}]}}"""
async def compare(names):
    X = {n: {(d["lang"], d["who"]): d for d in json.load(open(DIR / f"{n}.json", encoding="utf8"))} for n in names}; plain = lambda d: "\n".join(f"Ученик: {t['said']}\nСобеседник: {t['answer']}" for t in d["turns"]); R = []
    async with httpx.AsyncClient(timeout=180) as h:
        async def one(j, k):
            order = list(names); random.Random(j + str(k)).shuffle(order)
            for _ in range(3):
                s = await ask(h, j, [{"role": "user", "content": JUDGE.format(l=LANG[k[0]][0], w=WHO[k[1]], b="\n\n".join(f"=== БЕСЕДА {i}\n{plain(X[n][k])}" for i, n in enumerate(order, 1)))}], max_tokens=6000)
                try: R.extend((j, k, order[q["n"] - 1], float(q["score"]), q.get("why", "")) for q in json.loads(re.search(r"\{.*\}", s, re.S).group(0))["scores"]); return
                except (AttributeError, ValueError, KeyError, IndexError): pass
        await asyncio.gather(*(one(j, k) for j in JUDGES for k in X[names[0]] if all(k in x for x in X.values())))
    m = lambda n, **f: [r[3] for r in R if r[2] == n and all(f.get(z, v) == v for z, v in (("j", r[0]), ("c", r[1][0])))]; f = lambda z: f"{np.mean(z):4.1f}" if z else "   —"
    for n in sorted(names, key=lambda n: -np.mean(m(n) or [0])):
        T = [t["first"] for d in X[n].values() for t in d["turns"]]; w = min((r for r in R if r[2] == n), key=lambda r: r[3])
        report.model("talk", M, ru=round(np.mean(m(n, c="ru")), 1), cs=round(np.mean(m(n, c="cs")), 1)) if (M := next(iter(X[n].values()))["model"]) in models.TALK and n.startswith("m_") else None
        print(f"{n:18} ru {f(m(n, c='ru'))}  cs {f(m(n, c='cs'))}  (судьи {f(m(n, j=JUDGES[0]))} и {f(m(n, j=JUDGES[1]))}) | первое предложение {st.median(T):.1f} с, у 10% дольше {sorted(T)[int(len(T) * .9)]:.1f} | худшее {w[3]:.0f} {w[1]}: {w[4][:110]}")
    json.dump(R, open(DIR / "judged.json", "w", encoding="utf8"), ensure_ascii=False, indent=1)
async def price(names):
    """Сколько стоит и когда начинает отвечать каждая модель: одни и те же записанные беседы, реплика за репликой."""
    D = {d["lang"]: d for d in json.load(open(DIR / "after.json", encoding="utf8")) if d["who"] == "болтун"}
    async with httpx.AsyncClient(timeout=60) as h:
        async def one(m):
            api.meter.set(cost := dict(usd=0.0)); F = []
            for c, d in D.items():
                les = coach.Lesson(c)
                for t in d["turns"]:
                    t0 = time.time(); full, first = "", None
                    async for x in api.reply(h, [m], les.messages(t["text"]), wait=20):
                        full += x; first = first or (time.time() - t0 if re.search(r"[.!?…]\s|#", full) else None)
                    F.append(first or time.time() - t0); les.remember(t["text"], t["answer"])
            r = dict(sec=round(st.median(F), 1), slow=round(sorted(F)[int(len(F) * .9)], 1), usd1000=round(1000 * cost["usd"] / len(F), 2)); report.model("talk", m, **r); print(m, r, flush=True)
        for r in await asyncio.gather(*map(one, names or models.TALK), return_exceptions=True):
            if r: print("СБОЙ", repr(r)[:200])
async def main(a):
    J = [(c, w) for c in ("ru", "cs") if not (set(a.what) & {"ru", "cs"}) or c in a.what for w in WHO if not (set(a.what) & set(WHO)) or w in a.what]
    async with httpx.AsyncClient(timeout=60, limits=httpx.Limits(max_connections=40)) as h: R = await asyncio.gather(*(talk(h, c, w, a) for c, w in J), return_exceptions=True)
    D = [r for r in R if isinstance(r, dict)]; [print("СБОЙ", j, repr(r)[:200]) for j, r in zip(J, R) if not isinstance(r, dict)]
    json.dump(D, open(DIR / f"{a.name}.json", "w", encoding="utf8"), ensure_ascii=False, indent=1); (DIR / f"{a.name}.md").write_text("\n".join(map(show, D)), encoding="utf8")
    for c in ("ru", "cs"):
        if z := [d for d in D if d["lang"] == c]: print(f"{a.name} {c}:", stats(z))
if __name__ == "__main__":
    p = argparse.ArgumentParser(); p.add_argument("name", nargs="?"); p.add_argument("what", nargs="*"); p.add_argument("--model"); p.add_argument("--scene"); p.add_argument("--turns", type=int, default=12); p.add_argument("--compare", nargs="+"); p.add_argument("--price", nargs="*"); a = p.parse_args()
    asyncio.run(compare(a.compare) if a.compare else price(a.price) if a.price is not None else main(a)); print("потрачено $", round(api.spent["usd"], 3), {k.split("/")[-1]: round(v, 3) for k, v in api.spent["by"].items()})
