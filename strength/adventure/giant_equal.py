"""Two controlled enemy routes, one task. Do not supply any of these pilots to a rank."""

import json
import sys
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import giant_choices as tactics
from strength.adventure import matched_days as scores
from strength.adventure import mission_registry
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/giant-equal-20261227"
ROADS = ("default", "split")
SHARES = (F(0), F(1, 4), F(1, 2), F(3, 4), F(1))


def panel(observations):
    task = mission_registry.current(11, "3A")
    require(
        dict(task.parts)
        == {"stopped/1": F(9, 20), "stopped/2": F(9, 20), "locator": F(1, 10)}
        and task.weight == dict(scores.days(20))[11, "3A"] == F(1, 12),
        "changed task",
    )
    reports = {}
    for q in observations:
        k = q["version"], q["plan"], q["batch"], int(q["seed"]), q["window"]
        require(
            k not in reports
            and k[0] in tactics.posts.PACKS
            and k[1] in tactics.PLANS
            and k[-1] in ROADS
            and q["rankEligible"] == "False"
            and int(q["pending"]) == 0,
            "incomplete engagement",
        )
        for ok, gone in (("first", "firstThrough"), ("second", "secondThrough")):
            require(
                int(q[ok]) in (0, 1)
                and 0 <= int(q[gone]) <= 4
                and (int(q[gone]) == 0) == (q[ok] == "1"),
                "unknown force",
            )
        result = task.value(
            {
                "stopped/1": q["first"] == "1",
                "stopped/2": q["second"] == "1",
                "locator": True if q["map"] == "1" else None,
            }
        )
        require(
            result.scale(100) == scores.Span(F(q["low"]), F(q["high"])), "wrong outcome"
        )
        reports[k] = result
    seeds = {(r["part"], r["seed"]) for r in tactics.posts.base.jobs()}
    full = {
        (v, p, b, n, road)
        for v, p, (b, n), road in product(
            tactics.posts.PACKS, tactics.PLANS, seeds, ROADS
        )
    }
    require(set(reports) == full, "missing opposing route or additional start")
    conditions = defaultdict(list)
    for (v, p, b, n, road), result in reports.items():
        for batch in (b, "both"):
            conditions[v, p, batch, road].append(result)
    out = []
    for v, p, b in product(tactics.posts.PACKS, tactics.PLANS, ("A", "B", "both")):
        n = 8 if b == "both" else 4

        def mean(road, v=v, p=p, b=b, n=n):
            values = conditions[v, p, b, road]
            require(len(values) == n, "missing condition")
            return sum(values, scores.Span.point(0)).scale(F(100, n))

        same, split = map(mean, ROADS)
        for share in SHARES:
            x = scores.road_effect(same, split, split_share=share)
            out.append(
                {
                    "version": v,
                    "plan": p,
                    "batch": b,
                    "starts": n,
                    "splitShare": share,
                    "benchmark": share == F(1, 2) and v == "XMM",
                    "low": x.low,
                    "high": x.high,
                    "sameWeight": task.weight * (1 - share),
                    "splitWeight": task.weight * share,
                    "rankEligible": False,
                }
            )
    return out


def build(out=None):
    tactics.build()
    before = tactics.PUBLIC / "sessions.csv"
    rows = panel(data(before))
    meta = {
        "rankEligible": False,
        "program": sha(Path(__file__).read_bytes()),
        "scorer": sha(Path(scores.__file__).read_bytes()),
        "goal": mission_registry.current(11, "3A").signature,
        "observations": sha(before.read_bytes()),
        "terms": digest(
            [scores.ROAD_TEST.name, *map(str, scores.ROAD_TEST.probabilities)]
        ),
    }
    if out is None:
        old = json.loads((PUBLIC / "evidence.json").read_bytes())
        name, n, h = old.pop("table")
        require(
            old == meta
            and name == "design.csv"
            and n == len(rows) == 90
            and sha((PUBLIC / name).read_bytes()) == h
            and data(PUBLIC / name)
            == [{k: str(v) for k, v in q.items()} for q in rows],
            "design changed",
        )
        return
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external",
    )
    out.mkdir()
    meta["table"] = save(out, "design", rows)
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["table"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
