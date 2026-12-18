"""Current candidate schedule. Earlier bank_review and chain_windows are frozen reproductions.

Only the current selection determines what may be queued for a new review.
Do not count archival controls, old cross-level slots or both choices in AUD as extra days.
"""

import csv
import json
import sys
from dataclasses import replace
from fractions import Fraction as F
from pathlib import Path

from strength.storage import ROOT

from . import bank_review as archive
from . import chain_windows
from .chain_catalog import require
from .live_pilot import sha

HERE = Path(__file__).parent
# Stable source identity as well as a human-facing key. No blanket JttRC exclusion.
REVIEWS = HERE / "case_reviews.json"


def disposition(review):
    """Judge the recorded scope, not sentiment. A verified repair takes precedence."""
    require(review["scope"] in ("local", "whole") and review["issue"].strip(), "unscoped question")
    reports = review["reports"]
    require(type(reports) is list and all(u.startswith("https://") for u in reports), "invalid discussion")
    outcomes = set()
    for fix in review["alternatives"]:
        require(
            fix["origin"] in ("original", "community", "project")
            and fix["finding"].strip()
            and fix["scope"] in ("same", "new-goal", "rewrite", "rebuild")
            and fix["result"] in ("converged", "partial", "pending"),
            "unreviewed remedy",
        )
        # A stable answer to a changed question or a newly designed scenario
        # does not validate the original mission. Check the remaining remedies.
        if fix["scope"] == "same":
            outcomes.add(fix["result"])
    if "converged" in outcomes:
        return "retain"
    if review["scope"] == "local":
        return "isolate"
    if not reports or not outcomes or "pending" in outcomes:
        return "pending"
    return "archive"


def reviews():
    records = json.loads(REVIEWS.read_bytes())
    require(len({r["key"] for r in records}) == len(records), "duplicate case review")
    return {r["key"]: dict(r, decision=disposition(r)) for r in records}


DECISIONS = reviews()
EXCLUDED = {k: (r["book"], r["chapter"]) for k, r in DECISIONS.items() if r["decision"] == "archive"}
FIRST = ("militia", "censer")
# Admitted only to the extended trial. Never convert the archived component
# tests or an alternate choice of entrance into a new whole-day score.
PROMOTED = {"colossus": ("veor", 4, 13)}


def source(row):
    path = row["source"].split("/")
    require(path[:4] == ["", "adventureData", "0", "data"] and len(path) > 4, "invalid chapter path")
    return row["book"].lower(), int(path[4])


def archive_only(row):
    return row["key"] in EXCLUDED or source(row) in EXCLUDED.values()


def screen(rows):
    require(len(rows) == len({v["key"] for v in rows}), "duplicate selection")
    out = []
    blocked = {identity: DECISIONS[key]["issue"] for key, identity in EXCLUDED.items()}
    for r in rows:
        identity = source(r)
        review = DECISIONS.get(r["key"])
        if review:
            require(identity == (review["book"], review["chapter"]), "wrong case review")
        if identity in blocked:
            r = dict(r, use="仅供复盘", limit=blocked[identity])
        elif r["key"] == "pyarados":
            r = dict(
                r,
                goal="争取民团结盟",
                limit="指挥官及至少一名其他民团成员生还，战斗结束后确认结盟。香炉先行只作同一位置的替换对照。",
            )
        elif r["key"] in PROMOTED:
            require(
                (*identity, r["level"]) == PROMOTED[r["key"]] and not r["overlap"],
                "review chapter or field overlap",
            )
            r = dict(
                r,
                use="模拟题量",
                goal="进入兰德罗并实际取得第三块碎片",
                limit="定位后从入口选择开始。保留前段实耗、同调与预警。实际取得即升级，撤离和返程另记。",
            )
        out.append(r)
    return tuple(out)


def candidates():
    raw = archive.candidates()
    require(DECISIONS.keys() | PROMOTED.keys() <= {row["key"] for row in raw}, "missing reviewed source")
    return screen(raw)


def validate(plan, rows):
    """Refuse a stale plan even if the caller has changed an entry's label."""
    admitted = {r["key"]: r for r in rows if r["use"] == "模拟题量" and not archive_only(r)}
    expected = {(r["level"], k) for k, r in admitted.items() if r["level"] in plan.levels}
    require(
        {(d.level, d.key) for d in plan.cases if d.status == "candidate"} == expected, "stale candidate set"
    )
    for d in plan.cases:
        require(
            d.key not in EXCLUDED and d.chain not in EXCLUDED and not set(d.outcomes).intersection(EXCLUDED),
            "archived case",
        )
        if d.status == "candidate":
            require(d.book == admitted[d.key]["book"].lower(), "different book")
            if d.key == "pyarados":
                require(
                    (d.chain, d.outcomes)
                    in (("pyarados-militia", ("ally-with-militia",)), ("pyarados-censer", ("take-censer",))),
                    "two missions or wrong order",
                )
            else:
                require((d.chain, d.outcomes) == (d.key, (d.key,)), "unregistered task")
    original = archive.schedule(plan.tier, rows)
    require(
        plan.levels == original.levels
        and sorted((d for d in plan.cases if d.status != "candidate"), key=lambda r: (r.level, r.key))
        == list(original.cases),
        "stale reference set",
    )
    return plan


def plan(tier, *, first="militia"):
    require(first in FIRST, "choose a chapter opening")
    rows = candidates()
    # Use the old level audit and both existing alternative-start checks, with
    # the current list supplied before allocation. A missing level stays open.
    selected = chain_windows.plan(rows, tier, first=first)
    return validate(replace(selected, excluded=tuple(EXCLUDED)), rows)


def unique(cases):
    return len({(d.book, d.chain) for d in cases})


def overview(p):
    weights = p.allocation()
    return {
        "tier": p.tier,
        "slots": len(p.cases),
        "chains": unique(p.cases),
        "references": unique(d for d in p.cases if d.status == "reference"),
        "candidates": unique(d for d in p.cases if d.status == "candidate"),
        "measured": unique(d for d in p.cases if d.status == "measured"),
        "gaps": list(p.gaps),
        "allocated": str(sum(weights.values())),
        "books": {k: str(v) for k, v in sorted(p.book_mass().items())},
    }


def emit(folder, name, rows):
    f = folder / (name + ".csv")
    with f.open("w", encoding="utf-8-sig", newline="") as h:
        writer = csv.DictWriter(h, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    return [len(rows), sha(f.read_bytes())]


def projections():
    rows = candidates()
    plans = [plan(t) for t in range(1, 5)]
    before = archive.schedule(3, archive.candidates(), extend=True)
    current = plans[2]
    alternate = plan(3, first="censer")
    require(current.allocation() == alternate.allocation(), "order changed allocation")
    removed = {(r["level"], r["key"]) for r in rows if archive_only(r)}
    added = {(r["level"], r["key"]) for r in rows if r["key"] in PROMOTED and not archive_only(r)}
    require(
        ({(c.level, c.key) for c in before.cases} - removed) | added == current.allocation().keys(),
        "unexpected selection change",
    )
    require(
        all(
            v == before.allocation()[k]
            for k, v in current.allocation().items()
            if k[0] not in {lv for lv, _ in removed | added}
        ),
        "other levels changed",
    )
    require(all(not p.gaps and sum(p.allocation().values()) == 1 for p in plans), "gap in draft")
    levels = []
    slots = []
    for p in plans:
        for level in p.levels:
            days = [r for r in p.cases if r.level == level]
            levels.append(
                {
                    "tier": p.tier,
                    "level": level,
                    "count": len(days),
                    "tasks": " / ".join(x.key for x in days),
                    "levelShare": str(F(1, len(p.levels))),
                    "each": str(p.allocation()[level, days[0].key]) if days else "",
                }
            )
            for d in days:
                slots.append(
                    {
                        "tier": p.tier,
                        "level": level,
                        "key": d.key,
                        "source": d.book,
                        "chain": d.chain,
                        "outcomes": " / ".join(d.outcomes),
                        "status": d.status,
                        "share": str(p.allocation()[level, d.key]),
                    }
                )
    return {"candidates": rows, "levels": levels, "allocation": slots}, {
        "eligibleForRating": False,
        "current": [overview(p) for p in plans],
        "priorTier3": overview(before),
        "archiveOnly": sorted(EXCLUDED),
        "addedToTrial": sorted(k for _, k in added),
        "decisions": {k: r["decision"] for k, r in DECISIONS.items()},
        "originalTier3": overview(archive.schedule(3, rows)),
        "inputs": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                REVIEWS,
                archive.SOURCE,
                archive.EXTRA,
                archive.chain_catalog.SHORTLIST,
                Path(archive.__file__),
                Path(chain_windows.__file__),
                HERE / "day_bank.py",
                HERE / "companion_levels.json",
            )
        },
    }


def build(folder):
    require(not folder.resolve().is_relative_to(ROOT.resolve()), "external workspace required")
    tables, report = projections()
    folder.mkdir()
    report["files"] = {k: emit(folder, k, v) for k, v in tables.items()}
    (folder / "selection.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf8"
    )
    return report


if __name__ == "__main__":
    print(build(Path(sys.argv[1]))["current"][2])
