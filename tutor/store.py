"""Хранилище: люди, приглашения, ключи, папки по паре языков, слова, реплики и записи голоса. Всё в data/tutor.sqlite3 и data/voice/.

python -m tutor.store invite [admin|paid]   ссылка-приглашение (одноразовая, на трое суток): admin — первому человеку на сайте, paid — человек работает на ключах хозяина
python -m tutor.store keys              ключи хозяина сайта, JSON на вводе; хозяин ещё не зашёл — подождут его (зовёт hosting/deploy.ps1 -Keys)
python -m tutor.store export            все беседы одним текстом для разбора агентом: out/journal.md
python -m tutor.store backup <файл>     согласованная копия базы (записи голоса копируй папкой data/voice)
"""
import base64
import contextlib
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import sqlite3
import sys
import threading
import time
from pathlib import Path

from . import DATA, LANGS, NATIVE, OUT, audio

HOME = Path(os.environ.get("LT_HOME") or DATA)
SITE = os.environ.get("LT_SITE") == "1"               # сайт: вход по паролю, у каждого свои ключи. Без этого — один хозяин на своём компьютере
DAY = 86400
TABLES = """
create table if not exists user(id integer primary key, name text, key text unique, pass text, admin int default 0, off int default 0, at int, prefs text default '{}', payer int default 0);
create table if not exists invite(hash text primary key, by int, at int, till int, note text default '', admin int default 0, used int, payer int default 0);
create table if not exists spend(payer int, user int, day int, usd real, primary key(payer, user, day));
create table if not exists session(hash text primary key, user int, at int, till int);
create table if not exists secret(user int, name text, value blob, primary key(user, name));
create table if not exists folder(id integer primary key, user int, native text, target text, at int, prefs text default '{}', unique(user, native, target));
create table if not exists word(id integer primary key, folder int, text text, key text, about text default '{}', at int, due int, step int default 0, unique(folder, key));
create table if not exists turn(id integer primary key, folder int, talk text, n int, at int, key text default '', score int, file text, data text);
create table if not exists mark(turn int, what text, word text default '', on_ int default 1, at int, primary key(turn, what, word));
create table if not exists sound(folder int, want text, heard text, n int default 0, primary key(folder, want, heard));
create table if not exists skill(folder int, sound text, level real, n int default 0, best int, tries int default 0, step int default 0, due int default 0, at int, primary key(folder, sound));
create table if not exists hearing(folder int, sound text, n int default 0, rate real, at int, primary key(folder, sound));
create index if not exists turn_talk on turn(folder, talk, n);
create index if not exists turn_key on turn(folder, at);
"""
_lock = threading.RLock()
_db: sqlite3.Connection | None = None


def db() -> sqlite3.Connection:
    global _db
    if _db is None:
        HOME.mkdir(parents=True, exist_ok=True)
        _db = sqlite3.connect(HOME / "tutor.sqlite3", check_same_thread=False, isolation_level=None); _db.row_factory = sqlite3.Row
        _db.executescript("pragma journal_mode=wal; pragma foreign_keys=off; pragma busy_timeout=5000;" + TABLES)
        for t in ("user", "invite"):                   # базы, начатые до 26.12.2026: тогда каждый платил сам
            if "payer" not in {r["name"] for r in _db.execute(f"pragma table_info({t})")}:
                _db.execute(f"alter table {t} add column payer int default 0")
    return _db


def q(sql: str, *a) -> list[dict]:
    with _lock:
        return [dict(r) for r in db().execute(sql, a).fetchall()]


def one(sql: str, *a) -> dict | None:
    r = q(sql, *a); return r[0] if r else None


def put(sql: str, *a) -> int:
    with _lock:
        c = db().execute(sql, a); return c.lastrowid if sql.startswith("insert") else c.rowcount


@contextlib.contextmanager
def together():
    """Несколько записей разом: или все, или ни одной."""
    with _lock:
        db().execute("begin immediate")
        try:
            yield; db().execute("commit")
        except BaseException:
            db().execute("rollback"); raise


class Refused(Exception):
    """Отказ, который можно показать человеку."""


# ---------- люди ----------
def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _scrypt(password: str, salt: bytes) -> bytes:
    return hashlib.scrypt(password.encode(), salt=salt, n=2 ** 15, r=8, p=1, maxmem=2 ** 26, dklen=32)


def _seal(password: str) -> str:
    if not 10 <= len(password) <= 200:
        raise Refused("Пароль — от 10 знаков")
    s = secrets.token_bytes(16); return base64.b64encode(s + _scrypt(password, s)).decode()


def _fits(password: str, sealed: str | None) -> bool:
    b = base64.b64decode(sealed) if sealed else bytes(48)
    return hmac.compare_digest(_scrypt(password[:200], b[:16]), b[16:]) and bool(sealed)      # считаем и без такого имени: время ответа не выдаёт, есть ли человек


def owner() -> dict:
    """Хозяин своего компьютера: вход не нужен."""
    return one("select * from user where id=1") or one("select * from user where id=?", put("insert into user(id,name,key,admin,at) values(1,'я','',1,?)", int(time.time())))


def invite(by: int | None, note: str = "", admin: bool = False, days: int = 3, payer: int = 0) -> str:
    """payer — чьими ключами будет пользоваться человек; 0 — своими."""
    t = secrets.token_urlsafe(24); now = int(time.time())
    put("insert into invite(hash,by,at,till,note,admin,payer) values(?,?,?,?,?,?,?)", _hash(t), by, now, now + days * DAY, note[:60], int(admin), 0 if admin else payer); return t


def invited(token: str) -> dict:
    r = one("select * from invite where hash=? and used is null and till>?", _hash(token), int(time.time()))
    if not r:
        raise Refused("Приглашение не действует: оно одноразовое и живёт трое суток. Попроси новое")
    return r


def join(token: str, name: str, password: str) -> str:
    name = " ".join(name.split())
    if not 2 <= len(name) <= 40:
        raise Refused("Имя — от 2 до 40 знаков")
    p = _seal(password)
    with together():
        r = invited(token)
        if one("select 1 from user where key=?", name.casefold()):
            raise Refused("Такое имя уже занято")
        u = put("insert into user(name,key,pass,admin,at,payer) values(?,?,?,?,?,?)", name, name.casefold(), p, r["admin"], int(time.time()), r["payer"])
        put("update invite set used=? where hash=?", u, r["hash"])
        if r["admin"]:
            put("update secret set user=? where user=0", u)       # ключи, которые прислали до первого входа
    return session(u)


def login(name: str, password: str) -> str:
    u = one("select * from user where key=? and key<>'' and off=0", " ".join(name.split()).casefold())
    if not _fits(password, u and u["pass"]):
        raise Refused("Имя или пароль не подошли")
    return session(u["id"])


def session(user: int, days: int = 90) -> str:
    t = secrets.token_urlsafe(32); now = int(time.time())
    put("delete from session where till<?", now); put("insert into session values(?,?,?,?)", _hash(t), user, now, now + days * DAY); return t


def who(token: str | None) -> dict | None:
    return one("select user.* from session join user on user.id=session.user where hash=? and till>? and off=0", _hash(token), int(time.time())) if token else None


def logout(token: str):
    put("delete from session where hash=?", _hash(token))


def repass(user: dict, old: str, new: str) -> str:
    """Новый пароль закрывает все прежние входы."""
    if not _fits(old, user["pass"]):
        raise Refused("Прежний пароль не подошёл")
    p = _seal(new)
    with together():
        put("update user set pass=? where id=?", p, user["id"]); put("delete from session where user=?", user["id"])
    return session(user["id"])


# ---------- ключи: на диске только зашифрованными ----------
KEYS = ("OPENROUTER_API_KEY", "ELEVENLABS_API_KEY", "AZURE_SPEECH_KEY", "AZURE_SPEECH_REGION", "PIXABAY_API_KEY", "PEXELS_API_KEY", "ARTIFICIAL_ANALYSIS_API_KEY")


def _box():
    from cryptography.fernet import Fernet
    k = os.environ.get("LT_SECRET"); f = HOME / "secret.key"
    if not k:                                          # без него сохранённые ключи не прочитать: в копию сайта клади отдельно от базы
        if not f.exists():
            HOME.mkdir(parents=True, exist_ok=True); fd = os.open(f, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600); os.write(fd, Fernet.generate_key()); os.close(fd)
        k = f.read_text().strip()
    return Fernet(k)


def set_key(user: int, name: str, value: str):
    if name not in KEYS:
        raise Refused("Такого ключа нет")
    v = value.strip()
    if not v:
        put("delete from secret where user=? and name=?", user, name); return
    if len(v) > 300 or re.search(r"[^\x21-\x7e]", v):
        raise Refused("Это не похоже на ключ: в нём пробелы или русские буквы")
    if name == "AZURE_SPEECH_REGION" and not re.fullmatch(r"[a-z][a-z0-9]{2,29}", v):
        raise Refused("Регион — одно слово латиницей, например northeurope")      # он попадает в адрес запроса: чужой адрес сюда не вписать
    put("insert into secret values(?,?,?) on conflict(user,name) do update set value=excluded.value", user, name, _box().encrypt(v.encode()))


def chief() -> dict:
    """Хозяин сайта; не зашёл ещё ни разу — id 0."""
    return one("select id,name from user where admin=1 and off=0 order by id") or dict(id=0, name="")


def deliver(new: dict) -> str:
    """Ключи с компьютера хозяина. Значений не печатаем."""
    u = chief()
    for k, v in new.items():
        set_key(u["id"], k, str(v))
    return f"Ключей: {len(new)}. " + (f"Они у «{u['name']}»" if u["id"] else "Подождут первого входа хозяина")


def wallet(user: int) -> dict[str, str]:
    r = q("select name,value from secret where user=?", user); b = _box() if r else None
    return {x["name"]: b.decrypt(x["value"]).decode() for x in r}


def purse(user: dict) -> tuple[dict[str, str], frozenset, str]:
    """Чем человек платит: → (ключи, какие из них чужие, кто платит). Свой ключ важнее; чего нет — берём у того, кто взял человека на свой счёт."""
    own = wallet(user["id"]); host = one("select id,name from user where id=? and off=0", user["payer"]) if user["payer"] else None
    if not host:
        return own, frozenset(), ""
    azure = any(k.startswith("AZURE_") for k in own)           # ключ и регион Azure — пара: из разных рук они друг другу не подойдут
    lent = {k: v for k, v in wallet(host["id"]).items() if k not in own and not (azure and k.startswith("AZURE_"))}
    return own | lent, frozenset(lent), host["name"]


def spend(payer: int, user: int, usd: float):
    """Кто на чьих ключах сколько потратил, по дням."""
    put("insert into spend values(?,?,?,?) on conflict(payer,user,day) do update set usd=usd+excluded.usd", payer, user, int(time.time()) // DAY, usd)


# ---------- папка: родной язык → изучаемый ----------
def folder(user: int, native: str, target: str) -> dict:
    if native not in NATIVE or target not in LANGS:
        raise Refused("Такой пары языков нет")
    k = "select * from folder where user=? and native=? and target=?"
    return one(k, user, native, target) or (put("insert into folder(user,native,target,at) values(?,?,?,?)", user, native, target, int(time.time())) and one(k, user, native, target))


def folders(user: int) -> list[dict]:
    return q("select f.*, (select count(*) from word where folder=f.id) words, (select count(*) from turn where folder=f.id and file is not null) said from folder f where user=? order by f.at", user)


def prefs(table: str, id_: int, new: dict | None = None) -> dict:
    """Настройки человека (user) или папки (folder); new дописывается поверх, None убирает."""
    assert table in ("user", "folder")
    with _lock:
        d = json.loads(one(f"select prefs from {table} where id=?", id_)["prefs"])
        if new:
            d = {k: v for k, v in (d | new).items() if v is not None}; s = json.dumps(d, ensure_ascii=False)
            if len(s) > 60000:
                raise Refused("Слишком большие настройки")
            put(f"update {table} set prefs=? where id=?", s, id_)
        return d


# ---------- реплики и записи ----------
norm = lambda t: " ".join(re.findall(r"[^\W_]+(?:['’ʼ-][^\W_]+)*", re.sub("\u0301", "", t).lower().replace("ё", "е").replace("’", "'").replace("ʼ", "'")))
TALK = re.compile(r"[\w-]{1,60}")


def _dir(f: dict, talk: str) -> Path:
    if not TALK.fullmatch(talk):
        raise FileNotFoundError(talk)
    return HOME / "voice" / str(f["user"]) / f"{f['native']}-{f['target']}" / talk


def add(f: dict, talk: str | None, turn: dict, wav=None, sid: str = "", at: int | None = None) -> tuple[str, int, int]:
    """Дописать реплику; → (номер беседы, номер реплики, номер строки). Звук — Opus, около 2 КБ за секунду."""
    at = at or int(time.time()); talk = talk or time.strftime("%Y-%m-%d_%H%M_", time.localtime(at)) + re.sub(r"\W", "", sid)[:8]; d = _dir(f, talk); r = turn.get("result") or {}
    with _lock:
        n = one("select coalesce(max(n),0)+1 n from turn where folder=? and talk=?", f["id"], talk)["n"]
        i = put("insert into turn(folder,talk,n,at,key,score,data) values(?,?,?,?,?,?,?)", f["id"], talk, n, at, f" {norm(r.get('text') or turn.get('text') or '')} ", r.get("score") if r.get("words") else None, json.dumps(turn, ensure_ascii=False))
        for w in r.get("words", ()):
            for p in w["phones"]:
                put("insert into sound values(?,?,?,1) on conflict(folder,want,heard) do update set n=n+1", f["id"], p["want"], p["heard"] if p["verdict"] == "error" else "")
    if wav is not None:
        d.mkdir(parents=True, exist_ok=True); (d / f"{n:03}.ogg").write_bytes(audio.opus(wav)); put("update turn set file=? where id=?", f"{n:03}.ogg", i)
    return talk, n, i


def path(f: dict, turn: int) -> Path:
    r = one("select talk,file from turn where id=? and folder=? and file is not null", turn, f["id"])
    if not r or not (p := _dir(f, r["talk"]) / r["file"]).exists():
        raise FileNotFoundError(turn)
    return p


def read(f: dict, talk: str) -> list[dict]:
    r = q("select * from turn where folder=? and talk=? order by n", f["id"], talk)
    if not r:
        raise FileNotFoundError(talk)
    m = {}
    for x in q("select mark.* from mark join turn on turn.id=mark.turn where folder=? and talk=? and on_=1", f["id"], talk):
        m.setdefault(x["turn"], []).append(dict(mark=x["what"], word=x["word"]))
    return [json.loads(x["data"]) | dict(id=x["id"], n=x["n"], at=x["at"], wav=bool(x["file"]), marks=m.get(x["id"], [])) for x in r]


def talks(f: dict) -> list[dict]:
    """Все беседы, свежие сверху."""
    out = q("""select talk id, min(at) at, count(file) n, round(sum(json_extract(data,'$.usd')),4) usd, round(avg(score)) score, group_concat(distinct json_extract(data,'$.mode')) modes,
                 (select count(*) from mark join turn t on t.id=mark.turn where t.folder=turn.folder and t.talk=turn.talk and on_=1) marks from turn where folder=? and talk not like 'card-%' and talk not like 'drill-%' group by talk order by min(at) desc""", f["id"])
    first = {x["talk"]: x["t"] for x in q("select talk, json_extract(data,'$.heard') t, min(n) from turn where folder=? and file is not null group by talk", f["id"])}
    return [x | dict(first=first.get(x["id"]) or "", modes=(x["modes"] or "").split(",")) for x in out]


def mark(f: dict, turn: int, what: str, word: str = "", on: bool = True):
    if not one("select 1 from turn where id=? and folder=?", turn, f["id"]):
        raise FileNotFoundError(turn)
    put("insert into mark values(?,?,?,?,?) on conflict(turn,what,word) do update set on_=excluded.on_, at=excluded.at", turn, what[:40], word[:60], int(on), int(time.time()))


def delete(f: dict, talk: str | None):
    """Удалить беседу или весь журнал папки вместе с записями."""
    for t in [talk] if talk else [x["talk"] for x in q("select distinct talk from turn where folder=?", f["id"])]:
        d = _dir(f, t)
        with together():
            put("delete from mark where turn in (select id from turn where folder=? and talk=?)", f["id"], t); put("delete from turn where folder=? and talk=?", f["id"], t)
        if d.exists():
            shutil.rmtree(d)


# ---------- слова и статистика ----------
STEPS = (0, 1, 3, 7, 16, 35, 90, 180)                 # через сколько дней спросить снова


def words(f: dict) -> list[dict]:
    now = time.time(); hist = {}
    for t in _takes(f):
        for k, s in t["words"]:
            hist.setdefault(k, []).append((t["at"], s))
    out = []
    for w in q("select * from word where folder=? order by at desc", f["id"]):
        a = json.loads(w["about"]); ks = {w["key"], *map(norm, a.get("forms", ()))}
        h = [s for _, s, _ in said(f, w["text"])] if " " in w["key"] else [s for _, s in sorted(x for k in ks for x in hist.get(k, ()))]
        out.append(w | dict(about=a, ready=w["due"] <= now and bool(a.get("translation") or f["native"] == f["target"]), said=len(h), last=h[-1] if h else None, first=h[0] if h else None))
    return out


def add_word(f: dict, text: str) -> dict:
    text = " ".join(text.split())[:200].strip(" .,;:«»\"")
    if not norm(text):
        raise Refused("Напиши слово или фразу")
    now = int(time.time()); put("insert into word(folder,text,key,at,due) values(?,?,?,?,?) on conflict do nothing", f["id"], text, norm(text), now, now)
    return word(f, one("select id from word where folder=? and key=?", f["id"], norm(text))["id"])


def word(f: dict, id_: int) -> dict:
    w = one("select * from word where id=? and folder=?", id_, f["id"])
    if not w:
        raise FileNotFoundError(id_)
    return w | dict(about=json.loads(w["about"]))


def tell(f: dict, id_: int, new: dict) -> dict:
    a = {k: v for k, v in (word(f, id_)["about"] | new).items() if v is not None}
    put("update word set about=? where id=?", json.dumps(a, ensure_ascii=False), id_); return word(f, id_)


def answer(f: dict, id_: int, know: int) -> dict:
    """Ответ на карточку: 0 — не помню (сначала), 1 — с трудом (тот же срок), 2 — помню (дальше по лесенке)."""
    w = word(f, id_); s = 0 if know == 0 else max(1, w["step"]) if know == 1 else min(len(STEPS) - 1, w["step"] + 1)
    put("update word set step=?, due=? where id=?", s, int(time.time() + (STEPS[s] * DAY if s else 600)), id_); return word(f, id_)


def drop_word(f: dict, id_: int):
    put("delete from word where id=? and folder=?", id_, f["id"])


def _takes(f: dict, since: int = 0) -> list[dict]:
    """Всё сказанное вслух и разобранное: [(слово, балл)] каждой реплики, старые сначала."""
    return [dict(id=x["id"], at=x["at"], score=x["score"], words=[(norm(w["text"]), w["score"]) for w in json.loads(x["w"]) if "score" in w])
            for x in q("select id,at,score,json_extract(data,'$.result.words') w from turn where folder=? and score is not null and at>=? order by at", f["id"], since)]


def said(f: dict, text: str, forms: list = ()) -> list[tuple]:
    """Все разы, когда звучало слово (в любой форме) или фраза: (реплика, балл, {когда, как, начало, конец, что не так}), старые сначала."""
    return sorted((x for t in dict.fromkeys(filter(None, map(norm, (text, *forms)))) for x in _said(f, t.split())), key=lambda x: x[2]["at"])


def _said(f: dict, ks: list[str]) -> list[tuple]:
    out = []
    for x in q("select id,at,file,data from turn where folder=? and score is not null and instr(key,?)>0 order by at", f["id"], f" {' '.join(ks)} "):
        r = json.loads(x["data"])["result"]; ws = r["words"]; flat = [(k, w) for w in ws for k in norm(w["text"]).split()]
        for i in range(len(flat) - len(ks) + 1):
            if [k for k, _ in flat[i:i + len(ks)]] == ks:
                z = [w for _, w in flat[i:i + len(ks)]]; n = [len(w["phones"]) for w in z]
                out.append((x["id"], round(sum(w["score"] * k for w, k in zip(z, n)) / max(1, sum(n))),
                            dict(at=x["at"], text=" ".join(w["text"] for w in z), wav=bool(x["file"]), start=round(max(0, z[0]["phones"][0]["start"] - .08), 2), stop=round(z[-1]["phones"][-1]["end"] + .12, 2), wrong=[q_["text"] for q_ in r.get("issues", []) if q_["red"] and any(ws[q_["i"]] is w for w in z)])))
                break
    return out


def stats(f: dict, days: int = 0) -> dict:
    """Где ошибок больше всего: по словам, по звукам и по дням."""
    since = int(time.time()) - days * DAY if days else 0; W, S, D = {}, {}, {}
    for x in q("select at,score,data from turn where folder=? and score is not null and at>=? order by at", f["id"], since):
        r = json.loads(x["data"])["result"]; d = D.setdefault(time.strftime("%Y-%m-%d", time.localtime(x["at"])), [0, 0]); d[0] += x["score"]; d[1] += 1
        bad = {}
        for i in r.get("issues", []):
            if i["red"]:
                bad.setdefault(i["i"], []).append(i)
        for i, w in enumerate(r["words"]):
            k = norm(w["text"]); z = W.setdefault(k, dict(text=w["text"], n=0, bad=0, sum=0, what={})); z["n"] += 1; z["sum"] += w.get("score", 100); z["bad"] += i in bad
            for b in bad.get(i, ()):
                z["what"][b["text"]] = z["what"].get(b["text"], 0) + 1
            for p in w["phones"]:
                s = S.setdefault(p["want"], [0, 0, {}]); s[0] += 1
                if p["verdict"] == "error":
                    s[1] += 1; s[2][p["heard"]] = s[2].get(p["heard"], 0) + 1
    top = sorted((z for z in W.values() if z["bad"]), key=lambda z: (-z["bad"], z["sum"] / z["n"]))
    return dict(words=[dict(text=z["text"], n=z["n"], bad=z["bad"], score=round(z["sum"] / z["n"]), what=max(z["what"], key=z["what"].get)) for z in top[:40]],
                sounds=[dict(want=k, n=n, bad=b, heard=max(h, key=h.get)) for k, (n, b, h) in sorted(S.items(), key=lambda x: -x[1][1] / (x[1][0] + 8)) if b][:12], days=[dict(day=d, score=round(a / n), n=n) for d, (a, n) in D.items()], said=sum(z["n"] for z in W.values()), known=len(W))


def habits(f: dict) -> dict[str, tuple[int, int, dict]]:
    """Привычки ученика: звук → (сколько раз звучал, сколько раз ошибся, на что менял)."""
    out = {}
    for x in q("select want,heard,n from sound where folder=?", f["id"]):
        n, b, h = out.get(x["want"], (0, 0, {}))
        out[x["want"]] = (n + x["n"], b + (x["n"] if x["heard"] else 0), h | ({x["heard"]: x["n"]} if x["heard"] else {}))
    return out


# ---------- звуки: насколько каждый освоен ----------
def learn(f: dict, levels: dict[str, list[int]], drill: str = ""):
    """Уровень звука — скользящее среднее: разговор двигает его понемногу, тренировка (drill) — заметно. Вышло — спросим через день, три, неделю; не вышло — завтра."""
    now = int(time.time())
    with together():
        for k, z in levels.items():
            x = one("select * from skill where folder=? and sound=?", f["id"], k) or dict(level=None, n=0, best=None, tries=0, step=0, due=now); lv, n = x["level"], x["n"]
            for v in z:
                lv = v if lv is None else lv + max(.35 if k == drill else .08, 1 / (n + 1)) * (v - lv); n += 1
            if k == drill:
                x["best"], x["tries"], got = max(z + [x["best"] or 0]), x["tries"] + 1, min(z) >= 75
                if not got:
                    x["step"], x["due"] = 0, now + DAY
                elif x["due"] - now < DAY / 2:
                    x["step"] = min(len(STEPS) - 1, x["step"] + 1); x["due"] = now + STEPS[x["step"]] * DAY
            put("insert or replace into skill values(?,?,?,?,?,?,?,?,?)", f["id"], k, lv, n, x["best"], x["tries"], x["step"], x["due"], now)


def sounds(f: dict) -> dict[str, dict]:
    return {x["sound"]: x for x in q("select * from skill where folder=?", f["id"])}


def hear(f: dict, sound: str, right: bool):
    """Ответ в упражнении «На слух». rate — доля верных, свежие весят больше."""
    x = one("select n, rate from hearing where folder=? and sound=?", f["id"], sound) or dict(n=0, rate=0.0); n = x["n"] + 1
    put("insert or replace into hearing values(?,?,?,?,?)", f["id"], sound, n, x["rate"] + max(.15, 1 / n) * (right - x["rate"]), int(time.time()))


def hearing(f: dict, sound: str) -> dict | None:
    return one("select n, round(rate * 100) rate from hearing where folder=? and sound=?", f["id"], sound)


def takes(f: dict, sound: str = "", last: int = 12) -> list[dict]:
    """Попытки в тренировке, старые сначала: одного звука или всех."""
    return q("select * from (select id turn, at, json_extract(data,'$.drill') sound, json_extract(data,'$.text') text, json_extract(data,'$.level') level from turn where folder=? and talk like 'drill-%' and (?='' or json_extract(data,'$.drill')=?) order by at desc limit ?) order by at", f["id"], sound, sound, last)


def slips(f: dict, days: int = 7) -> list[dict]:
    """Недавние пометки разбора, свежие сначала: по ним решаем, чем заняться сегодня."""
    return [i | dict(at=x["at"]) for x in q("select at, json_extract(data,'$.issues') z from turn where folder=? and at>? and score is not null order by at desc limit 200", f["id"], int(time.time()) - days * DAY) for i in json.loads(x["z"] or "[]")]


# ---------- прежний журнал и выгрузка ----------
def adopt(old: Path = DATA / "journal"):
    """Журнал первой версии (папки с turns.jsonl) переезжает в базу; сами папки остаются на месте."""
    if SITE or not old.exists() or prefs("user", owner()["id"]).get("adopted"):
        return 0
    n = 0
    for d in sorted(old.glob("*/")):
        if not (g := d / "turns.jsonl").exists():
            continue
        rows = [json.loads(l) for l in open(g, encoding="utf8") if l.strip()]; new = {}
        for t in (x for x in rows if "mark" not in x):
            f = folder(1, "ru", t.get("lang", "ru")); at = int(time.mktime(time.strptime(d.name[:10] + t["at"], "%Y-%m-%d%H:%M:%S"))); w = d / t["wav"] if t.get("wav") else None
            for x in (t.get("result") or {}).get("words", ()):
                x.setdefault("score", 100 if x["verdict"] == "ok" else 80 if x["verdict"] == "maybe" else 50)
            new[t["n"]] = f, add(f, d.name, t, audio.load(w.read_bytes()) if w and w.exists() else None, at=at)[2]; n += 1
        for m in (x for x in rows if "mark" in x):
            if m["n"] in new:
                mark(*new[m["n"]], m["mark"], m.get("word") or "", m.get("on", True))
    prefs("user", 1, dict(adopted=1)); return n


def text(f: dict, talk: str) -> str:
    """Беседа для чтения агентом: что сказано, что понято, что помечено и чем недоволен ученик."""
    out = [f"## {talk} ({f['native']} → {f['target']})", ""]
    for t in read(f, talk):
        if t.get("heard"):
            out.append(f"**{t['n']}. Ученик** ({t['mode']}, придирчивость {t['pick']}): {t['heard']}")
            if t["text"] != t["heard"]:
                out.append(f"- догадка: {t['text']}")
            out += [f"- {'ошибка' if i['red'] else 'возможно'} (серьёзность {i.get('bad', '?')}): {i['word']} — {i['text']}" for i in t.get("issues", [])]
        if t.get("set"):
            out.append(f"- просьба выполнена: {t['set']}")
        said, a, n = t["said"], t.get("after", 0), t.get("fix", 0)      # поправка — в скобках
        out.append(f"**Репетитор** ({t['models']['talk'].split('/')[-1]}): " + (said[:a] + f"[{said[a:a + n].strip()}] " if n else "") + said[a + n if n else 0:].strip())
        out += [f"- !! {m['mark']}" + (f": {m['word']}" if m.get("word") else "") for m in t["marks"]]
        out += [f"- {', '.join(f'{k} {v / 1000:.1f} с' for k, v in t['ms'].items())}; ${t.get('usd', 0):.4f}", ""]
    return "\n".join(out)


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else ""
    if cmd == "invite":
        base = next((o.strip().rstrip("/") for o in os.environ.get("LT_ORIGINS", "").split(",") if o.strip()), "https://адрес-сайта")
        print(f"{base}/#join/{invite(None, admin='admin' in sys.argv, payer=chief()['id'] if 'paid' in sys.argv else 0)}")
    elif cmd == "keys":
        print(deliver({k: v for k, v in json.load(sys.stdin).items() if k in KEYS and v}))
    elif cmd == "backup" and len(sys.argv) == 3:
        with contextlib.closing(sqlite3.connect(sys.argv[2])) as to:
            db().backup(to); print("Копия готова:", to.execute("pragma quick_check").fetchone()[0])
    elif cmd == "export":
        g = OUT / "journal.md"
        g.write_text("# Беседы с репетитором\n\nПометки «!!» поставил сам ученик: «не то» — плохой ответ, «пропустил ошибку» — разбор её не заметил.\n\n" + "\n".join(text(f, t["id"]) for u in ([owner()] if not SITE else []) for f in folders(u["id"]) for t in talks(f)), encoding="utf8"); print(g)
    else:
        print(__doc__)
