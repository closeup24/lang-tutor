"""Журнал разговоров: data/journal/<дата>_<номер>/ — turns.jsonl и записи голоса. Только на этом компьютере, в Git не попадает.

python -m tutor.journal                 список бесед
python -m tutor.journal export          все беседы одним текстом для разбора агентом: out/journal.md   (или номер беседы вместо всех)
"""
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

from . import DATA, OUT, audio

DIR = Path(os.environ.get("LT_JOURNAL") or DATA / "journal")
NAME = re.compile(r"\d{4}-\d\d-\d\d_\d{4}_[\w-]{1,40}")


def folder(talk: str) -> Path:
    """Папка беседы. Чужой путь сюда не пройдёт."""
    if not NAME.fullmatch(talk):
        raise FileNotFoundError(talk)
    return DIR / talk


def add(talk: str | None, sid: str, turn: dict, wav=None) -> tuple[str, int]:
    """Дописать реплику; → (номер беседы, номер реплики)."""
    talk = talk or time.strftime("%Y-%m-%d_%H%M_") + re.sub(r"\W", "", sid)[:8]
    d = folder(talk); d.mkdir(parents=True, exist_ok=True); n = len(rows(talk)[0]) + 1
    if wav is not None:
        (d / f"{n:03}.wav").write_bytes(audio.wav_bytes(wav)); turn["wav"] = f"{n:03}.wav"
    write(talk, dict(n=n, at=time.strftime("%H:%M:%S")) | turn)
    return talk, n


def write(talk: str, row: dict):
    with open(folder(talk) / "turns.jsonl", "a", encoding="utf8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def rows(talk: str) -> tuple[list, list]:
    """→ (реплики, отметки)"""
    f = folder(talk) / "turns.jsonl"; a = [json.loads(l) for l in open(f, encoding="utf8")] if f.exists() else []
    return [x for x in a if "mark" not in x], [x for x in a if "mark" in x]


def read(talk: str) -> list:
    """Беседа целиком; последняя отметка важнее прежних, пустая снимает её."""
    turns, marks = rows(talk)
    if not turns:
        raise FileNotFoundError(talk)
    m = {(x["n"], x["mark"]): x for x in marks}
    return [t | {"marks": [x for (n, _), x in m.items() if n == t["n"] and x.get("on", True)]} for t in turns]


def talks() -> list[dict]:
    """Все беседы, свежие сверху."""
    out = []
    for d in sorted(DIR.glob("*/"), reverse=True) if DIR.exists() else ():
        try:
            t = read(d.name)
        except (FileNotFoundError, json.JSONDecodeError):
            continue
        out.append(dict(id=d.name, at=d.name[:10] + " " + d.name[11:13] + ":" + d.name[13:15], n=sum(bool(x.get("heard")) for x in t), usd=round(sum(x.get("usd", 0) for x in t), 4), langs=list(dict.fromkeys(x["lang"] for x in t)), modes=list(dict.fromkeys(x["mode"] for x in t)),
                        first=next((x["heard"] for x in t if x.get("heard")), ""), marks=sum(len(x["marks"]) for x in t)))
    return out


def delete(talk: str | None):
    """Удалить беседу или весь журнал."""
    for d in [folder(talk)] if talk else [x for x in DIR.glob("*/") if NAME.fullmatch(x.name)]:
        shutil.rmtree(d)


def text(talk: str) -> str:
    """Беседа для чтения агентом: что сказано, что понято, что помечено и чем недоволен ученик."""
    out = [f"## {talk}", ""]
    for t in read(talk):
        if t.get("heard"):
            out.append(f"**{t['n']}. Ученик** ({t['lang']}, {t['mode']}, придирчивость {t['pick']}): {t['heard']}")
            if t["text"] != t["heard"]:
                out.append(f"- догадка: {t['text']}")
            out += [f"- {'ошибка' if q['red'] else 'возможно'} (ступень {q['level']}): {q['word']} — {q['text']}" for q in t.get("issues", [])]
        if t.get("set"):
            out.append(f"- просьба выполнена: {t['set']}")
        out.append(f"**Репетитор** ({t['models']['talk'].split('/')[-1]}): " + (f"[{t['said'][:t['fix']].strip()}] " if t.get("fix") else "") + t["said"][t.get("fix", 0):].strip())
        out += [f"- !! {m['mark']}" + (f": {m['word']}" if m.get("word") else "") for m in t["marks"]]
        out += [f"- {', '.join(f'{k} {v / 1000:.1f} с' for k, v in t['ms'].items())}; ${t.get('usd', 0):.4f}", ""]
    return "\n".join(out)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("\n".join(f"{t['id']}  реплик {t['n']}, отметок {t['marks']}, ${t['usd']}  {t['first'][:60]}" for t in talks()) or "Журнал пуст")
    else:
        ids = sys.argv[2:] or [t["id"] for t in talks()]; f = OUT / "journal.md"
        f.write_text("# Журнал разговоров с репетитором\n\nПометки «!!» поставил сам ученик: «не то» — плохой ответ, «пропустил ошибку» — разбор её не заметил.\n\n" + "\n".join(map(text, ids)), encoding="utf8"); print(f"{f}: бесед {len(ids)}")
