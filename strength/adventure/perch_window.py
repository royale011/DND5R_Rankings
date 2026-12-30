"""Measure available time and geometric opportunities after the party withdraws.
No enemy decision, spell, extra action, or second trip is credited here."""

import argparse
import heapq
import json
from collections import Counter, defaultdict
from functools import lru_cache
from itertools import pairwise, product
from pathlib import Path

from . import grid_audit as geom
from . import grid_policy as grid
from . import perch_audit as audit
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import encode

SRC = ROOT / "docs/work-notes/adventure-policy-evidence/perch-20261216"
PUBLIC = SRC.with_name("perch-window-20261216")
BOSS = "Sablewing"
STEPS = [v for v in product((-5, 0, 5), repeat=3) if any(v)]


@lru_cache(None)
def squares(p):
    x, y, z = p
    return tuple((x + i, y + j, z) for i, j in product((-5, 0, 5), repeat=2))


def floor_distance(p, target):
    return max(
        0, abs(p[0] - target[0]) - 5, abs(p[1] - target[1]) - 5, abs(p[2] - target[2])
    )


def clear(p, others):
    return all(
        75 <= x <= 175
        and 35 <= y <= 135
        and 0 <= z <= 80
        and not audit.wall((x, y, z))
        and (x, y, z) not in others
        for x, y, z in squares(p)
    )


def swept(a, b):
    return (
        p for p in product(*[set(axis) for axis in zip(a, b, strict=True)]) if p != a
    )


@lru_cache(None)
def approach(m, point, target, others):
    # A full 80 ft flight with no Dash and no resetting diagonal cost.
    # Use the square ruler's lower bound for both searches.
    heap = [(0, 0, 0, (point,))]
    visited = set()
    while heap:
        _, feet, debt, path = heapq.heappop(heap)
        p = path[-1]
        if (p, debt) in visited:
            continue
        visited.add((p, debt))
        if floor_distance(p, target) <= 5:
            return feet, path
        for step in STEPS:
            q = tuple(x + y for x, y in zip(p, step, strict=True))
            diagonal = m == "alternating" and sum(bool(x) for x in step) > 1
            amount = feet + (10 if diagonal and debt else 5)
            residue = debt ^ int(diagonal)
            cost = amount + max(0, floor_distance(q, target) - 5)
            if (
                cost > 80
                or (q, residue) in visited
                or not all(clear(t, others) for t in swept(p, q))
            ):
                continue
            heapq.heappush(heap, (cost, amount, residue, (*path, q)))
    return None, ()


def verify_path(m, point, target, others, cost, path):
    if not path:
        require(cost is None, "lost path")
        return
    changes = 0
    for a, b in pairwise(path):
        diff = geom.diff(a, b)
        grid.consistent(
            max(map(abs, diff)) == 5 and all(clear(t, others) for t in swept(a, b)),
            "through scenery",
        )
        changes += sum(bool(v) for v in diff) > 1
    price = (len(path) - 1 + (changes // 2 if m == "alternating" else 0)) * 5
    grid.consistent(
        point == path[0]
        and price == cost <= 80
        and min(geom.span(geom.diff(t, target), m) for t in squares(path[-1])) <= 5,
        "unpaid flight",
    )


def inspect(m, key, entry):
    arm, seed = key
    row, z = entry
    ending = z["end"]
    seconds = int(row["night"]) - ending["at"]
    table = z["record"]["combat"]
    desk = z["record"]["ending"]
    require(
        z["stage"] == "withdrawn"
        and all(u[1] == "cove" for u in ending["people"])
        and not table["slain"]
        and desk["reason"] == "all travellers back",
        "wrong interruption",
    )
    targets = {v[0]: v for v in table["final"]}
    point = tuple(targets[BOSS][-1])
    others = tuple(
        tuple(v[-1]) for k, v in targets.items() if k.startswith("mantle-") and v[1]
    )
    gem = ending["gems"][1]
    require(gem[2] is None and gem[1] in audit.POS, "not loose")
    lost = next(
        (
            who
            for _, _, who, place, held, *_ in reversed(z["falls"])
            if place == gem[1] and audit.D in held
        ),
        None,
    )
    target = tuple(
        audit.sight.TARGET
        if gem[1] == audit.SPOT and lost == audit.B
        else audit.POS[gem[1]]
    )
    hand = z["reach"]["hand"]
    seen = bool(hand and (hand["signals"][0]["sight"] or hand["signals"][0]["blind"]))
    # The destination here belongs to the referee, never a player policy.
    cost, path = approach(m, point, target, others)
    verify_path(m, point, target, others, cost, path)
    waiting = audit.old.face(seed, "second") + 3
    order = [
        a["role"]
        for a in sorted(
            [*table["order"], {"index": 4, "role": "second", "total": waiting}],
            key=lambda x: (-x["total"], x["index"]),
        )
    ]
    pilot = order.index("pilot")
    remaining = order[pilot + 1 :] + order[:pilot]
    gap = remaining.index("second") < remaining.index(BOSS)
    health = ending["people"]
    data = {
        "n": 1,
        "bothReady": int(
            all(
                x[2] and sum(x[8][3:]) >= 2 and "Dimension Door" in z["reserve"][i]
                for i, x in enumerate(health)
                if i in (0, 2)
            )
        ),
        "allAwake": int(all(x[2] for x in health)),
        "bloodied": int(
            any(
                v[2] * 2 <= start[2]
                for v, start in zip(health, z["initial"]["people"], strict=True)
            )
        ),
        "seenHand": int(seen),
        "beforeDragon": int(gap),
        "sameClock": int(ending["at"] == desk["at"]),
        "firstWindow": int(gap and ending["at"] == desk["at"] and not z["aid"]),
        "landing": int(gem[1] == audit.SPOT),
        "inPlace": int(cost == 0),
        "oneFlight": int(bool(path)),
    }
    return (
        dict(
            grid=m,
            arm=arm,
            seed=seed,
            left=seconds,
            at=gem[1],
            feet=cost,
            path=json.dumps(path, separators=(",", ":")),
            source=row["proof"],
            **data
        ),
        data,
    )


def render(source=SRC):
    import csv as tables

    with (source / "cases.csv").open(encoding="utf-8-sig") as f:
        index = {
            (v["mode"], v["arm"], int(v["seed"])): v
            for v in tables.DictReader(f)
            if v["order"] == "recover"
        }
    data = {m: {} for m in grid.MODES}
    for m, k, plan, seed, stamp, z in map(
        json.loads, (source / "base.jsonl").read_bytes().splitlines()
    ):
        if plan != "recover" or z["stage"] != "withdrawn":
            continue
        item = index[m, k, seed]
        require(
            item["stage"] == "withdrawn" and not int(item["offered"]), "unknown sample"
        )
        data[m][k, seed] = item, z
    out = defaultdict(list)

    def test(m, key, entry):
        if entry:
            out[m].append(inspect(m, key, entry))

    keys = set().union(*data.values())
    chosen = grid.choose(
        {m: {k: g.get(k) for k in sorted(keys)} for m, g in data.items()}, test
    )
    events = []
    totals = defaultdict(Counter)
    least = {}
    for m in grid.MODES:
        if m in chosen["quarantined"]:
            continue
        for row, stats in out[m]:
            key = m, row["arm"]
            totals[key].update(stats)
            least[key] = min(least.get(key, row["left"]), row["left"])
            events.append(row)
    files = {
        "events.csv": csv(events),
        "summary.csv": csv(
            [
                dict(grid=m, arm=k, minSeconds=least[m, k], **d)
                for (m, k), d in totals.items()
            ]
        ),
    }
    files["summary.json"] = encode(
        {
            "rankEligible": False,
            "scope": "after-return-opportunity",
            "grid": chosen,
            "runs": len(events),
            "code": sha((HERE / "perch_window.py").read_bytes()),
            "parent": sha((source / "summary.json").read_bytes()),
            "files": {k: sha(v) for k, v in files.items()},
        }
    )
    return files


def verify():
    files = render()
    require(
        {p.name for p in PUBLIC.iterdir()} == set(files)
        and all((PUBLIC / k).read_bytes() == v for k, v in files.items()),
        "changed window",
    )
    return json.loads(files["summary.json"])


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--generate", type=Path)
    args = a.parse_args()
    if args.generate:
        d = args.generate
        require(
            not d.exists() and not d.resolve().is_relative_to(ROOT),
            "fresh external directory",
        )
        for k, v in render().items():
            write(d / k, v)
    else:
        print(verify()["grid"])
