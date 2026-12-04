"""本地正式规则目录与跨阶基线。所有导出都由版本化的源对象重建。"""
from pathlib import Path
from functools import lru_cache
from fractions import Fraction as F
import csv
import hashlib
import io
import json
import re
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
PILOT=HERE.parent/"functional-pilot"
sys.path.insert(0,str(PILOT))
if str(ROOT) not in sys.path:sys.path.insert(1,str(ROOT))
from dpr.resource_matrix.model import CLASSES, TIER_LEVELS, CN, LANES, proficiency as pb, tier
from measure import WEIGHTS, band, check, attack_chance
from recon_cards import WINDOWS, NAMES as FULL, prepared as full_prepared, wizard_book, wizard_extra, ARCANA

DATA=ROOT/"5etools-src/data"
CNDATA=ROOT/"5etools-cn/data"
DPR=HERE.parent/"dpr-class-matrix/official"
LEVELS=range(1,21)


@lru_cache(None)
def js(name,cn=False):
    file=(CNDATA if cn else DATA)/name
    return json.loads(file.read_text("utf-8-sig")) if file.is_file() else {}


def book(cls):
    return "EFA" if cls=="Artificer" else "XPHB"


@lru_cache(None)
def chassis(cls):
    return next(x for x in js(f"class/class-{cls.lower()}.json")["class"] if x["source"]==book(cls))


def cnpage(cls):
    return "DND5e_chm/艾伯伦：奇械锻炉/第一章/奇械师.htm" if cls=="Artificer" else f"DND5e_chm/玩家手册2024/角色职业/{CLASSES[cls]}/{CLASSES[cls]}.htm"


def stable(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"))


def digest(obj):
    return hashlib.sha256(stable(obj).encode()).hexdigest()


def walk(obj):
    if isinstance(obj,dict):
        yield obj
        for v in obj.values():yield from walk(v)
    elif isinstance(obj,list):
        for v in obj:yield from walk(v)


def clean(txt):
    return re.sub(r"\{@[^ ]+ ([^}|]+)(?:\|[^}]*)?\}",r"\1",str(txt)).strip()


def table(name,caption):
    choices=[t for t in walk(js(f"book/book-{name}.json")) if t.get("caption")==caption and "rows" in t and "colLabels" in t]
    if len(choices)!=1:raise ValueError((name,caption,len(choices)))
    return choices[0]["rows"]


def read(path):
    with path.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))


def publish(name,header,rows,check_only=False):
    stream=io.StringIO(newline="")
    w=csv.writer(stream,lineterminator="\n");w.writerow(header);w.writerows(rows)
    raw=stream.getvalue().encode("utf-8-sig")
    path=HERE/name
    if check_only:
        if not path.is_file() or path.read_bytes()!=raw:raise ValueError(f"需复核 {name}")
    else:path.write_bytes(raw)
    print(name,len(rows))
