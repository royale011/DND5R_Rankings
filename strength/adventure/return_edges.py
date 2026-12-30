"""Test the ledge boundary in both grids, including the separate fresh-start census."""

import sys
from pathlib import Path

from . import return_follow as trial
from .chain_catalog import require
from .ritual_trials import load

RULES = {"solo": "single", "outer": "mouth"}
PEOPLE = trial.day.PEOPLE


def fall(x):
    if not x["west"]:
        return None
    events = [
        e
        for area in (x.get("westHistory", []) + [x["west"]])
        for e in area["log"]
        if e["kind"] == "collapse"
    ]
    require(len(events) <= 1, "not an irreversible collapse")
    return events[0] if events else None


def calls(x):
    event = fall(x)
    if not event:
        return
    # The only read of the scene is the position before anyone saves.
    require(x["q"]["edgeRule"] == "slope", "wrong anchor")
    occupied = {
        tuple(at[:2])
        for name, at in zip(PEOPLE, event["before"], strict=True)
        if name not in event["passed"]
    }
    for mode, pt in (("solo", (10, 6)), ("outer", (11, 6))):
        if pt in occupied:
            yield mode, dict(x["q"], edgeRule=RULES[mode])


def verify(x, y):
    require(
        x["contact"] == y["contact"]
        and x["exit"] == y["exit"]
        and x["road"] == y["road"]
        and x["obstacles"] == y["obstacles"]
        and x.get("first") == y.get("first"),
        "earlier choice affected",
    )
    a, b = fall(x), fall(y)
    require(
        a
        and b
        and all(
            a[k] == b[k]
            for k in (
                "at",
                "round",
                "before",
                "passed",
                "id",
                "rolled",
                "harm",
                "snake",
            )
        ),
        "different collapse",
    )
    before = {t["id"]: t for t in a["people"]}
    after = {t["id"]: t for t in b["people"]}
    require(
        len(set(before) ^ set(after)) == 1
        and all(before[id] == after[id] for id in before.keys() & after.keys()),
        "changed shared saves",
    )


def run(work, west, guard, n):
    roots = trial.branches(work, west, guard)
    dest = work / "boundary"
    programs = load(work / "follow", "links")
    for key, folder in roots.items():
        for label, tag, rows in trial.parts(folder):
            if not label.startswith("fresh-"):
                continue
            qs = [q for x in rows for _, q in calls(x)]
            if qs:
                trial.ridge.control.launch(
                    dest,
                    work / "follow",
                    key + "-" + label,
                    programs[key + "-" + tag],
                    qs,
                    n,
                )


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2], sys.argv[3], int(sys.argv[4]))
