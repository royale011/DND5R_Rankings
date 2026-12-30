"""Stratified continuations of the 192 already published H6 checkpoints."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import crag_edition, field_window, grid_policy
from .chain_catalog import require
from .ritual_trials import load, record
from .stone_days import NODE, jobs
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
DEFAULT = {
    "path": "shaft",
    "focus": True,
    "post": False,
    "shelter": True,
    "review": "none",
    "demand": 4000,
    "stance": "firm",
    "retries": 2,
    "stagger": True,
    "front": "defender",
    "equip": True,
    "resources": True,
    "potion": False,
    "alert": False,
}
LATE = {"post": True, "review": "evidence"}
VARIANTS = {
    "line": {"queue": True},
    "line-hurry": {"queue": True, "shelter": False},
    "line-custody": {**LATE, "queue": True, "shelter": False},
    "line-once": {"queue": True, "retries": 0},
    "line-tight": {"queue": True, "tight": True},
    "line-retry": {**LATE, "queue": True},
    "line-strict": {**LATE, "queue": True, "review": "strict"},
    "line-open": {**LATE, "queue": True, "review": "willing"},
    "line-scout": {"queue": True, "front": "scout"},
    "line-alarm": {"queue": True, "alert": True},
    "file": {},
    "stairs": {"path": "stairs"},
    "together": {"stagger": False},
    "prisoners": LATE,
    "screen": {**LATE, "review": "strict"},
    "all": {**LATE, "review": "willing"},
    "escorted": {**LATE, "path": "stairs"},
    "released": {**LATE, "stagger": False},
    "no-pact": {"resources": False},
    "hurry": {"shelter": False},
    "scout": {"front": "scout"},
    "alarm": {"alert": True},
    "nearest": {"focus": False},
    "once": {"retries": 0},
    "old-loan": {"equip": False},
    "chief-aid": {**LATE, "potion": True},
}
PRICE_ARMS = (
    "line",
    "line-scout",
    "line-alarm",
    "line-retry",
    "file",
    "together",
    "prisoners",
    "released",
    "stairs",
)
PRICES = {
    "promise": (0, "firm"),
    "twenty": (2000, "firm"),
    "all-loot": (7200, "firm"),
    "high": (10000, "firm"),
    "counter": (10000, "hesitant"),
    "hostile": (10000, "hostile"),
}


def cases(label):
    return [
        {**DEFAULT, **VARIANTS[label], **q, "grid": mode}
        for q in field_window.cases("1A")
        for mode in grid_policy.MODES
    ]


def work(base, qs, n):
    if not qs:
        return []
    result = jobs([*NODE, str(HERE / "crag_trial.mjs"), str(base)], qs, n, 3)
    rows = [json.loads(gzip.decompress(base64.b64decode(r, validate=True))) for r in result]
    require([x["q"] for x in rows] == qs, "wrong case or missing replay")
    return rows


def pricing(batch):
    return [
        dict(x["q"], demand=price, stance=manner)
        for x in batch
        if any(v["type"] == "presented" for v in x["log"])
        for price, manner in PRICES.values()
    ]


def run(out, n, keys):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16 and set(keys) <= VARIANTS.keys(),
        "external jobs",
    )
    out.mkdir(exist_ok=True)
    if (out / "parent.gz").exists():
        p = out / "code/chapters" / load(out, "parent")
    else:
        p = crag_edition.build(out / "code")
        record(out, "parent", p.name)
    verify_bundle(p, p.name)
    for label in keys or VARIANTS:
        before = work(p, cases(label), n)
        record(out, label, before)
        print(label, len(before), sum(x["reason"] == "delivered" for x in before), digest(before), flush=True)
        if label in PRICE_ARMS:
            after = work(p, pricing(before), n)
            record(out, "cost-" + label, after)
            print("cost-" + label, len(after), digest(after), flush=True)
    verify_bundle(p, p.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
