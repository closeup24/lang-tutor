"""Итоги проверок для страницы («Проверь сам» и список моделей): каждая проверка пишет свою часть в web/quality.json."""
import json, datetime
from tutor import ROOT
F = ROOT / "web/quality.json"
def save(code, part, data):
    d = json.load(open(F, encoding="utf8")) if F.exists() else {}
    d.setdefault(code, {})[part] = data; d["date"] = datetime.date.today().isoformat()
    json.dump(d, open(F, "w", encoding="utf8", newline="\n"), ensure_ascii=False, indent=1, sort_keys=True, allow_nan=False)
def model(stage, name, **data):
    """Итог одной модели: сила по языкам (ru, cs), sec, usd1000. Её увидят в списке моделей."""
    d = json.load(open(F, encoding="utf8")); d.setdefault("models", {}).setdefault(stage, {}).setdefault(name, {}).update(data)
    json.dump(d, open(F, "w", encoding="utf8", newline="\n"), ensure_ascii=False, indent=1, sort_keys=True, allow_nan=False)
