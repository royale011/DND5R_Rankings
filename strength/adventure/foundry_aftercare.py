"""Post-combat options at the western door. Leave all unresolved fights in the sample."""

import json
import sys
from collections import Counter, defaultdict
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

from strength.adventure import foundry_home as home
from strength.adventure import grid_policy as grid
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.landro_return import Stream
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/hollow-care-20261227"
PLANS = ("guard", "treat", "wait", "treatWait")
# The first patient is already in the previously checked refuge. Only a
# survivor who has actually reached the door makes the trips. Other mobile
# allies stand aside. Drag one unconscious ally per trip, in that order.
AISLE = {
    "Fighter": ((2, 10), (1, 10), (1, 9)),
    "Rogue": tuple((1, y) for y in range(4, 10)),
    "Wizard": tuple((x, 9) for x in range(6, 0, -1)),
}
SHELTER = ((-2, 9), (-2, 10))


def muster(names, prior):
    routes = []
    dest = iter(SHELTER[int(bool(prior)) :])
    for k in names:
        bed = next(dest)
        # The carrier leads by a square and stops just beyond the bed.
        route = AISLE[k] + ((0, 9), (-1, 9))
        if bed == (-2, 10):
            route += ((-1, 10),)
        route += (bed, (bed[0] - 1, bed[1]))
        routes.append(route)
    return tuple(routes)


def audit(mode, key, routes):
    names, prior = key
    other = set(SHELTER[: int(bool(prior))]) | {home.duel.SPREAD[k] for k in names}
    for k, route in zip(names, routes, strict=True):
        other.remove(home.duel.SPREAD[k])
        grid.consistent(
            route[0] == home.duel.SPREAD[k]
            and route[-2] in SHELTER
            and not other.intersection(route)
            and all(x < 0 or home.duel.valid_lane((x, y)) for x, y in route)
            and all(
                abs(a[0] - b[0]) + abs(a[1] - b[1]) == 1
                and home.duel.distance(a, b, mode) == 5
                for a, b in pairwise(route)
            ),
            "unclear return aisle",
        )
        # Ten turns per casualty including the empty return to the door
        # and one whole action to take hold. One hand free, no double move.
        n = len(route) - 1
        grid.consistent(
            2 * ((n + 7) // 6) + 1 + (n + 2) // 3 <= 10, "cannot finish in a minute"
        )
        other.add(route[-2])
    grid.consistent(
        all(home.duel.distance((-1, 12), p, mode) <= 60 for p in SHELTER),
        "outside spell range",
    )


def names(row):
    inside = tuple(row["patients"].split("|")) if row["patients"] else ()
    prior = row["priorPatient"]
    patients = ((prior,) if prior else ()) + inside
    require(
        len(inside) == int(row["stable"])
        and int(bool(prior)) == int(row["priorStable"])
        and set(patients) <= set(AISLE)
        and len(patients) == len(set(patients)) <= 2
        and row["keeper"] in AISLE
        and row["keeper"] not in patients,
        "no distinct rescuer or patient",
    )
    return patients, inside, prior


def ready(row, plan, *, safe_hours=0, visible=True):
    require(
        plan in PLANS
        and type(safe_hours) is int
        and 0 <= safe_hours <= 4
        and type(visible) is bool
        and row["lifted"] == "True",
        "untreated poison or invalid policy",
    )
    patients, inside, prior = names(row)
    high = int(row["slot2"])
    low = int(row["slot1"])
    require(low >= 0 and high >= 0, "resource debt")
    bot = Stream(int(row["seed"]))
    begin = int(row["learned"]) + 60 * len(inside)
    at = begin
    paid1 = paid2 = 0
    remaining = []
    for p in patients:
        if plan not in ("treat", "treatWait") or not visible or not (low or high):
            remaining.append(p)
            continue
        rank = 1 if low else 2
        if low:
            paid1 += 1
            low -= 1
        else:
            paid2 += 1
            high -= 1
        at += 6
        # One audible, paid Healing Word per turn on a visible living patient.
        require(4 + bot.dice("door/" + p + "/word", 2 * rank, 4) > 0, "no recovery")
    # Keep the time of stabilization bracketed by observations. The unseen
    # duration cannot influence who gets a spell. No rest benefit for others.
    early = late = at
    allowed = not remaining or plan == "guard"
    if remaining and plan in ("wait", "treatWait"):
        for p in remaining:
            delay = 3600 * bot.number("stable/" + p + "/hours", 4)
            early = max(early, (30 if p == prior else int(row["cast"])) + delay)
            late = max(
                late, (int(row["cast"]) if p == prior else int(row["learned"])) + delay
            )
        allowed = late <= begin + 3600 * safe_hours
    return {
        "ready": allowed,
        "earliest": early,
        "latest": late,
        "treated": paid1 + paid2,
        "low": paid1,
        "high": paid2,
        "left": low + high,
        "remaining": len(remaining),
        "guard": int(plan == "guard" and bool(remaining)),
        "moved": len(inside),
    }


def rollup(rows):
    by = defaultdict(Counter)
    paths = {m: {} for m in grid.MODES}
    visit = home.situation("stranger")
    for row in rows:
        if row["lifted"] != "True":
            continue
        m = row["mode"]
        patients, inside, prior = names(row)
        paths[m][inside, prior] = muster(inside, prior)
        for plan, hours in (
            ("guard", 0),
            ("treat", 0),
            ("wait", 1),
            ("wait", 2),
            ("wait", 4),
            ("treatWait", 4),
        ):
            t = ready(row, plan, safe_hours=hours)
            sig = int(row["learned"])
            event = home.COMMISSION(
                0,
                None,
                separated=int(row["cast"]),
                destroyed=int(row["won"]),
                outside_observed=True,
            )
            # One common observation per plan. The escort can ask while
            # others recover. A safe wait includes this patient's own rest
            # only if that rest was in fact completed and uninterrupted.
            given = None
            clock = sig + 60 * t["moved"] + 6 * t["treated"]
            # This test supplies no uninterrupted KO rest. If attempts
            # fail, waiting for others grants no return. The independently
            # verified rest condition is exercised in foundry_home.
            offered = home.TRIP
            checks, _, start = home.ask(
                int(row["seed"]), int(row["knocked"]), clock, offered, 10
            )
            if t["ready"] and start is not None:
                given = home.walk(max(start, t["latest"]), offered)
            scored = visit.receipt(
                given if given is not None else sig, replace(event, delivered=given)
            )
            for batch in (int(row["batch"]), 2):
                key = row["entry"], row["arm"], m, batch, plan, hours
                by[key].update(
                    {
                        "won": 1,
                        "withPatient": int(bool(patients)),
                        "people": len(patients),
                        "moved": t["moved"],
                        "keeper": t["guard"],
                        "low": t["low"],
                        "high": t["high"],
                        "left": t["left"],
                        "needTime": int(t["remaining"] > 0 and not t["guard"]),
                        "ready": int(t["ready"]),
                        "asked": checks,
                        "handed": int(given is not None),
                        "earned": scored.low,
                        "extra": given - sig - offered.seconds
                        if given is not None
                        else 0,
                        "waitLow": t["earliest"] - sig if given is not None else 0,
                        "waitHigh": t["latest"] - sig if given is not None else 0,
                    }
                )
    for key in set.union(*(set(v) for v in paths.values())):
        for mode_paths in paths.values():
            mode_paths.setdefault(key, muster(*key))
    verdict = grid.choose(paths, audit)
    results = []
    for (entry, arm, mode, batch, plan, hours), z in sorted(by.items()):
        n = 1024 if batch == 2 else 512
        require(
            z["handed"] <= z["ready"] <= z["won"] <= n
            and 2 * z["earned"] == z["handed"] + z["won"]
            and z["waitLow"] <= z["waitHigh"] <= z["extra"],
            "lost elapsed time",
        )
        results.append(
            dict(
                entry=entry,
                arm=arm,
                mode=mode,
                batch=batch,
                plan=plan,
                hours=hours,
                n=n,
                **z,
                unresolved=n - z["handed"],
                rankEligible=False,
            )
        )
    return verdict, results


def build(out=None):
    prior = home.PUBLIC / "evidence.json"
    proof = json.loads(prior.read_bytes())
    f, n, h = proof["tables"][0]
    p = home.PUBLIC / f
    rows = data(p)
    require(
        n == len(rows)
        and h == sha(p.read_bytes())
        and proof["code"]["foundry_home.py"] == sha(Path(home.__file__).read_bytes()),
        "replay required",
    )
    spell = read("spells/spells-xphb.json", "/spell/180")
    require(
        spell["name"] == "Healing Word"
        and spell["range"]["distance"]["amount"] == 60
        and spell["time"] == [{"number": 1, "unit": "bonus"}]
        and spell["components"] == {"v": True},
        "other spell",
    )
    home.medicine()
    grid_info, table = rollup(rows)
    meta = {
        "rankEligible": False,
        "grid": grid_info,
        "previous": sha(prior.read_bytes()),
        "script": sha(Path(__file__).read_bytes()),
        "spell": digest(spell),
        "stable": digest(read("book/book-xphb.json", home.trail.landing.BASE + "/5")),
    }
    if out is None:
        old = json.loads((PUBLIC / "evidence.json").read_bytes())
        name, count, checksum = old.pop("report")
        require(
            old == meta
            and name == "care.csv"
            and count == len(table)
            and sha((PUBLIC / name).read_bytes()) == checksum
            and data(PUBLIC / name)
            == [{k: str(v) for k, v in r.items()} for r in table],
            "changed aid",
        )
    else:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "external only",
        )
        out.mkdir()
        meta["report"] = save(out, "care", table)
        (out / "evidence.json").write_bytes(encode(meta))
        print(grid_info, meta["report"])


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
