"""Кого взять собеседником: дешёвые модели против дорогих на одних репликах. Судья не знает, чей ответ.   python lab/tutors.py"""
import collections, json, random, re, statistics as st, sys, time
from concurrent.futures import ThreadPoolExecutor
import httpx
sys.path.insert(0, "lab")
from report import save
from tutor import api, coach
# первый круг, 25.12.2026, слабее: claude-haiku-5.5, qwen4-35b, glm-5.3-flash, mistral-small, deepseek-v4.1-flash (медленно и со сбоями)
MODELS = ["openai/gpt-6-luna", "google/gemini-3.5-flash-lite", "google/gemini-3.1-flash-lite", "deepseek/deepseek-v4.1-flash-1214", "google/gemini-3.8-flash", "openai/gpt-6.3-astra"]
JUDGES = ["openai/gpt-6.3-astra", "anthropic/claude-sonnet-5.6"]       # двое из разных компаний: себя модель хвалит охотнее
LINES = {"ru": ["Вчера я весь день чинил велосипед, но цепь всё равно слетает.", "Он звонит мне каждый день и рассказывает про свою работу.", "Я не знаю, что приготовить на ужин.", "Мы хотим поменять пол в квартире, но боимся шума от соседей.", "Не люблю зиму.", "А ты что думаешь про электросамокаты?"],
         "cs": ["Dobrý den, jmenuju se Petr a učím se česky.", "Včera já jsem šel do obchod a koupil jsem chleba.", "Bydlím v Praze už dva roky, ale ještě nemluvím dobře.", "Mám rád káva bez cukru.", "Nerozumím, můžete to říct pomaleji?", "O víkendu pojedeme na hory."]}
def reply(a):
    m, c, t = a; f, x, u, t0 = None, "", {}, time.time()
    b = {"model": m, "messages": coach.Lesson(c).messages(t, "A2"), "stream": True, "max_tokens": 700, "usage": {"include": True}, "reasoning": {"effort": "low"}, "provider": {"sort": "latency"}}
    try:
        with httpx.Client(timeout=40) as h, h.stream("POST", api.URL + "/chat/completions", headers=api.headers(), json=b) as r:
            if r.status_code != 200: return a, None, 0, 0, r.read().decode()[:150]
            for l in r.iter_lines():
                if not l.startswith("data: {"): continue
                d = json.loads(l[6:]); u = d.get("usage") or u; x += (d["choices"][0]["delta"].get("content") or "") if d.get("choices") else ""
                if not f and re.search(r"[.!?…]\s|#", x): f = time.time() - t0          # готово первое предложение — его уже можно озвучивать
        return a, x.strip(), f or time.time() - t0, u.get("cost") or 0, None
    except Exception as e: return a, None, 0, 0, str(e)[:150]
P = """Ты оцениваешь собеседника для голосового тренажёра языка. Реплика ученика: «{t}»
Требования к ответу: {q}
Ответы разных собеседников (порядок случайный):
{r}
Поставь каждому оценку 1–10: по смыслу ли, живо и естественно ли звучит, верен ли язык, соблюдены ли требования. Верни только JSON: {{"scores":[{{"n":1,"score":7,"flaw":"коротко, что не так, или пусто"}}]}}"""
Q = {"ru": "по-русски, на «ты», 1–2 коротких предложения, без штампов, без слов о произношении", "cs": "по-чешски уровнем A2, 1–2 коротких предложения; если у ученика явная грамматическая ошибка — сначала верная форма, если нет — ничего не исправлять; без слов о произношении; после ### верный перевод на русский"}
def judge(a):
    J, c, t, rs = a; rs = list(rs); random.Random(t + J).shuffle(rs)
    d = api.chat(J, [{"role": "user", "content": P.format(t=t, q=Q[c], r="\n".join(f"{i}. {x}" for i, (_, x) in enumerate(rs, 1)))}], max_tokens=4000, reasoning={"effort": "low"})
    s = json.loads(re.search(r"\{.*\}", d["choices"][0]["message"]["content"], re.S).group(0))["scores"]
    return [(rs[q["n"] - 1][0], c, t, q["score"], q.get("flaw", ""), rs[q["n"] - 1][1], J) for q in s if 0 < q["n"] <= len(rs)]
if __name__ == "__main__":
    J = [(m, c, t) for m in MODELS for c in LINES for t in LINES[c] for _ in range(2)]      # каждую реплику — дважды
    with ThreadPoolExecutor(22) as ex: R = list(ex.map(reply, J))
    B = collections.defaultdict(lambda: [[], []]); n = collections.Counter()
    for (m, c, t), x, *_ in R:
        if x: B[c, t][min(n[m, t], 1)].append((m, x)); n[m, t] += 1
    with ThreadPoolExecutor(24) as ex: S = [s for q in ex.map(judge, [(j, c, t, r) for j in JUDGES for (c, t), z in B.items() for r in z if r]) for s in q]
    out = []
    for m in MODELS:
        ok = [r for r in R if r[0][0] == m and r[1]]; bad = [r for r in R if r[0][0] == m and not r[1]]
        if not ok: print(m, "не работает:", bad[0][4]); continue
        z = {c: round(st.mean(s[3] for s in S if s[0] == m and s[1] == c), 1) for c in LINES}; w = min((s for s in S if s[0] == m), key=lambda s: s[3]); g = [round(st.mean(s[3] for s in S if s[0] == m and s[6] == j), 1) for j in JUDGES]
        o = dict(model=m, ru=z["ru"], cs=z["cs"], first=round(st.median(r[2] for r in ok), 1), slow=round(sorted(r[2] for r in ok)[int(len(ok) * .9)], 1), usd1000=round(1000 * st.mean(r[3] for r in ok), 3), fails=len(bad)); out.append(o)
        print(f"{m:36} ru {z['ru']:4}  cs {z['cs']:4} (судьи {g[0]} и {g[1]}) | первое предложение {o['first']} с, у 10% дольше {o['slow']} с | ${o['usd1000']:.3f} за 1000 реплик | сбоев {len(bad)} | худшее {w[3]}: {w[4][:90]}")
    save("tutors", "models", out); print("потрачено $", round(api.spent["usd"] + sum(r[3] for r in R), 2))
