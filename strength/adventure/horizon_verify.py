"""Recompute all published contrasts without consulting a live ranking."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import (
    contribution,
    horizon_staff as staff,
    horizon_loadouts as loads,
    horizon_trials as trials,
    horizon_pressure as fire,
)
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import encode, digest

ARCHIVE = ROOT / "docs/work-notes/adventure-policy-evidence/horizon-20261213"
LOCK = {
    "staff.json": "aa8ba4ef553ff458fea94880d21b3f4cc53db70820c3d20a96b9074ad9f4a34a",
    "horizon.json": "ffa1d8d4637f0466f2b8d92202c2d239a9764979eae47111199153bbb6796f0b",
    "pressure.json": "24335d218e32b97cee1440078060c6ee13f155027db9b14bba3626f206d8c13b",
    "choices.csv": "426f471d69efb73c518b215dd90702b0b311fcfebde5884f277e5f40f5b19202",
    "loadouts.csv": "10506b6cbb70890ab3fa73ff7881445a4197f33c5c1304f95ba1f70efe4ba889",
}


def read_run(path, key, driver):
    obj = json.loads((path / (key + ".json")).read_bytes())
    plan = obj["plan"]
    raw = (path / (key + ".jsonl")).read_bytes()
    rows = list(map(json.loads, raw.splitlines()))
    require(
        raw == b"".join(encode(r) + b"\n" for r in rows)
        and digest(rows) == obj["observations"],
        "changed trial records",
    )
    require(
        plan["rankEligible"] is False
        and all(
            sha((HERE / name).read_bytes()) == check
            for name, check in plan["program"].items()
        ),
        "runtime drift",
    )
    seeds = [a + i for a in driver.FIRST for i in range(driver.SIZE)]
    require(seeds == plan["seeds"], "changed seeds")
    if key == "horizon":
        require(
            plan["cases"] == driver.cases(0) and not plan["probe"],
            "different horizon plan",
        )
        readings = driver.summary(rows, seeds)
    else:
        require(
            plan["example"] == driver.cases(0) and plan["clock"] == list(driver.CLOCKS),
            "different pressure plan",
        )
        readings = {"results": driver.measure(rows, seeds)}
    require(
        encode(obj) == encode(dict(plan=plan, observations=digest(rows), **readings)),
        "report differs",
    )
    return plan, len(rows)


def verify(path=ARCHIVE, cards=None):
    for f, h in LOCK.items():
        require(sha((path / f).read_bytes()) == h, "review evidence revision: " + f)
    a, day_count = read_run(path, "horizon", trials)
    b, fire_count = read_run(path, "pressure", fire)
    require(
        a["edition"] == b["edition"] and not set(a["seeds"]) & set(b["seeds"]),
        "mixed editions or reused seed sets",
    )
    extra = json.loads((path / "staff.json").read_bytes())
    staff_rows = list(map(json.loads, (path / "staff.jsonl").read_bytes().splitlines()))
    control = list(map(json.loads, (path / "pressure.jsonl").read_bytes().splitlines()))
    plan = extra["plan"]
    require(
        plan["parent"] == b["edition"]
        and plan["prior"] == digest(control)
        and plan["seeds"] == list(staff.SEEDS)
        and plan["cases"] == staff.cases(0)
        and all(sha((HERE / f).read_bytes()) == v for f, v in plan["programs"].items())
        and digest(staff_rows) == extra["observations"]
        and staff.measure(staff_rows, control) == extra["results"],
        "staff intervention mismatch",
    )
    data, summary = contribution.report()
    require(
        (path / "contribution.csv").read_bytes() == data
        and (path / "contribution.json").read_bytes() == encode(summary),
        "different exact pairs",
    )
    if cards is not None:
        choices, totals = loads.render(cards)
        require(
            choices == (path / "loadouts.csv").read_bytes()
            and totals == (path / "choices.csv").read_bytes(),
            "different spell plans",
        )
    return dict(
        days=day_count,
        fire=fire_count,
        extra=len(staff_rows),
        exact=summary["readings"],
        replayedLists=cards is not None,
        rankingEligible=False,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cards", type=Path)
    print(verify(cards=parser.parse_args().cards))
