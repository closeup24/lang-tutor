# /// script
# requires-python = ">=3.12"
# dependencies = ["pyarrow"]
# ///
"""Записи живых учеников для lab/learners.py и lab/aim_learners.py → data/ocean, data/evaldio (0,8 ГБ).   uv run tools/people.py

Английский — speechocean762 (CC BY 4.0), чешский — EvaldioData 1.0 (CC BY-NC-SA 4.0). Отдельно от fetch.py: таблицу английского набора читает pyarrow, а самому репетитору он не нужен.
"""
import pickle
import pyarrow.parquet as pq
from fetch import HF, R, get, sha

OCEAN = f"{HF}/datasets/mispeech/speechocean762/resolve/06385584fad212b26134c656fdd3ccf9f093f33e/data"
SUM = {"test": "c951056c8bbc52f776b571c0d02f46b6753f49774a8526f130fcf89400736e98", "train": "b06fe00f49d2c02c7239677714c68502706e914e029bc01d8e8c6c52416326a7"}
EVALDIO = ("https://lindat.mff.cuni.cz/repository/bitstreams/21ecf8af-af87-4d03-8727-f8edfbd8778c/download", "ca95f79c1226c314caf3c31704f42e511af8f15dafd49f91cbc899d419a539f7")


def checked(u, p, s):
    f = get(u, p)
    if sha(f) != s: f.unlink(); raise SystemExit(f"{p}: контрольная сумма не сошлась, файл удалён")
    return f


for part, s in SUM.items():
    to = R / f"data/ocean/{part}.pkl"
    if to.exists(): continue
    f = checked(f"{OCEAN}/{part}-00000-of-00001.parquet", f"data/ocean/{part}.parquet", s); rows = pq.read_table(f).to_pylist()
    for x in rows: x["wav"] = x.pop("audio")["bytes"]
    t = to.with_suffix(".part"); t.write_bytes(pickle.dumps(rows)); t.replace(to); f.unlink(); print(f"{to.name}: {len(rows)} фраз", flush=True)
checked(EVALDIO[0], "data/evaldio/evaldio.zip", EVALDIO[1]); print("готово")
