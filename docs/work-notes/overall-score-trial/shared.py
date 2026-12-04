"""综合试算的数据入口与可重复的导出。"""
import csv
import gzip
import io
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
NOTES = HERE.parent
BASE = NOTES / "base-class-trial"
SUB = NOTES / "official-subclass-trial"
ROOT = NOTES.parents[1]
sys.path.insert(0, str(SUB))
from sourcebook import SUBS, CLASSES, groups
from common import TIER_LEVELS, tier

SUBJECTS = {**{c: c for c in CLASSES}, **{k: s.cls for k, s in SUBS.items()}}
TIERS = range(1, 5)
SHELLS = ("混合队", "同阶诗人队")


def rows(path):
    op = gzip.open if path.suffix == ".gz" else open
    with op(path, "rt", encoding="utf-8-sig", newline="") as f:
        yield from csv.DictReader(f)


def write(name, headers, data):
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(headers)
    w.writerows(data)
    raw = buf.getvalue().encode("utf-8-sig")
    path = HERE / name
    if path.suffix == ".gz":
        raw = gzip.compress(raw, compresslevel=6, mtime=0)
    if not path.exists() or path.read_bytes() != raw:
        path.write_bytes(raw)


def scope(key):
    if key in CLASSES:
        return "底盘"
    return "EGW对照" if SUBS[key].source == "EGW" else "官方子职"


def name(key):
    return CLASSES[key] if key in CLASSES else SUBS[key].cn
