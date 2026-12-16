"""Pre-registered first-divergence screen. Replay a negative control for every disposition."""

import json

from . import tabletop_cases as cases
from . import tabletop_run as run
from .field_profiles import require
from .validation import digest

CONTROLS = ("silent", "alarmOnly", "loud")
ALL = (*cases.STYLES, *CONTROLS)


def scout(r):
    return r["source"]["probe"] if "source" in r else r["route"]


def opening(r):
    return r.get("source", r)["first"]


def quick(f):
    def once(op):
        return sum(x[3] == op for x in f["receipts"]) == 1

    return (
        f["stop"] == "returned"
        and not f["log"]["alarm"]
        and once("hide")
        and once("unlock")
    )


def eligibility(r):
    route = scout(r)
    if not route:
        return ()
    detail = route["lookout"]
    if detail.get("alarm"):
        return ALL[1:]
    if quick(opening(r)) and any(
        e["action"] == "search" for w in detail["windows"] for e in w["turns"]
    ):
        return ("extended",)
    return ()


def screen(rows):
    branches = {}
    checks = set()
    for m, j, r in rows:
        key = cases.identity(m, j)
        require(
            key not in branches and j[2] == "standard", "duplicate or conditional input"
        )
        labels = eligibility(r)
        # First no-contact opening of each type is actually run under
        # another setting. Its final result must match byte for byte.
        check = (m, j[3], j[0], j[1], bool(scout(r)))
        if not labels and check not in checks:
            checks.add(check)
            labels = ("open",)
        branches[key] = labels
    return branches


def load(path, mode, keys=None):
    head = json.loads((path / "complete.json").read_bytes())
    require(head[0] == digest(cases.fingerprint(mode)), "unbound input")
    for (m, uid, native, group), h in zip(
        cases.schedule(mode, keys), head[1], strict=True
    ):
        require(h[:3] == [m, uid, native], "wrong input grid")
        for i, pin in zip(range(0, len(group), run.STRIDE), h[-1], strict=True):
            a, b, rows = json.loads((path / f"{h[-2]}-{i}.json").read_bytes())
            jobs = group[i : i + run.STRIDE]
            require(
                [a, b] == pin
                and digest(rows) == b
                and a == digest([j[-1] for j in jobs]),
                "broken row",
            )
            yield from ((m, j, r) for j, r in zip(jobs, rows, strict=True))


def select(path, mode):
    return screen(load(path, mode))
