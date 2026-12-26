"""Separate a broken common projection from the validated two-ruler execution."""

import json
import math
import sys
import tempfile
from collections import Counter
from itertools import pairwise, product
from pathlib import Path

from strength.storage import ROOT

from . import grid_policy
from . import well_care as last
from . import well_grid as run
from . import well_paired as paired
from . import well_road as legacy
from .chain_catalog import require
from .chapter_trials import save
from .cordon_grants import roll
from .live_pilot import sha
from .margin_review import LABELS
from .ritual_trials import load
from .validation import digest, verify_bundle

HERE = Path(__file__).parent
main = last.main
audit = paired.audit
SIDES = main.SIDES
MODES = grid_policy.MODES
address = paired.panel.address
ARMS = run.ARMS
LIMITS = {
    "Rapier": 5,
    "Shortbow": 80,
    "Magic Missile": 120,
    "Sacred Flame": 60,
    "Ray of Frost": 60,
    "Eldritch Blast": 120,
    "Ref Dagger": 5,
    "Ref Shortbow": 80,
    "Javelin": 120,
    "Scimitar": 5,
    "Multiattack": 5,
}


def floor(room, p):
    x, y, z = p
    if any(n % 5 for n in p):
        return False
    if z == 0:
        return -10 <= x <= (60 if room == "road" else 20) and -15 <= y <= 15
    return room == "h6" and (p == (25, 0, 5) or x == 30 and z == 10 and -5 <= y <= 5)


def distance(mode, a, b):
    axes = sorted([abs(u - v) for u, v in zip(a, b, strict=True)])
    return axes[-1] + (5 * (axes[-2] // 10) if mode == "alternating" else 0)


def trace(mode, seed, r):
    verify = grid_policy.consistent
    room = r["room"]
    units = {tuple(v["xy"]): v for v in r["units"]}
    point = tuple(r["point"])
    verify(
        len(units) == len(r["units"])
        and point not in units
        and floor(room, point)
        and all(floor(room, p) for p in units),
        "occupied endpoint",
    )
    if r["kind"] == "start":
        if room == "h6":
            verify(
                units[30, 0, 10]["id"] == "guide" and units[30, -5, 10]["id"] == "Yeemik",
                "different H6 start",
            )
        return
    path = list(map(tuple, r["path"]))
    verify(path[-1] == point and path[0] not in units and all(floor(room, p) for p in path), "invalid path")
    phase = 0
    for (a, b), cost in zip(pairwise(path), r["steps"], strict=True):
        axes = [abs(i - j) for i, j in zip(a, b, strict=True)]
        verify(max(axes) == 5, "skipped movement")
        if axes[2]:
            verify(all(p[2] or p == (20, 0, 0) for p in (a, b)), "missed stairs")
        occupied = units.get(b, {})
        verify(not occupied.get("block") and not occupied.get("hostage"), "walked through an opponent")
        if not r["disengage"]:
            verify(
                not any(
                    v.get("block") and distance(mode, a, u) <= 5 < distance(mode, b, u)
                    for u, v in units.items()
                ),
                "unpaid departure",
            )
        diag = axes.count(5) >= 2 and mode == "alternating"
        verify(
            cost == 5 + 5 * bool(axes[2] or occupied.get("rough")) + 5 * int(diag and phase),
            "different movement cost",
        )
        phase ^= int(diag)
    verify(sum(r["steps"]) == r["feet"] <= r["limit"], "overspent movement")
    options = r["peers"]
    require(
        options
        and sorted(set(options)) == options
        and r["pick"] == roll(seed, len(options), "front-landing", room, r["round"], r["actor"], r["goal"])
        and options[r["pick"] - 1] == "/".join(map(str, point)),
        "selected location changed",
    )


def care_dice(x):
    """Audit completed checks only. Clock time can change costs but is not a random address."""
    counts = Counter()
    stable = {}
    for e in x["log"]:
        if e["type"] != "aid":
            continue
        if e["kit"]:
            require(e["die"] is None and "order" not in e and e["ok"], "kit used a random check")
            continue
        key = e["scene"], e["id"], e["target"]
        counts[key] += 1
        address = (*key, counts[key])
        require(
            key[0] in ("h6", "h8", "shaft-foot", "h7")
            and key[1] != key[2]
            and e["order"] == counts[key]
            and e["die"] == roll(x["q"]["seed"], 20, "crag-deal", "medicine", *address),
            "bad medicine sequence",
        )
        stable[address] = e["die"]
    return stable


def geometry(mode, key, x):
    care_dice(x)
    audit.surface(mode, key, x)
    for r in x["front"]:
        trace(mode, x["q"]["seed"], r)
    for room, actor, weapon, target, feet, *_ in x["combat"]:
        grid_policy.consistent(
            room in ("road", "h6") and actor != target and 0 < feet <= LIMITS[weapon] and feet % 5 == 0,
            "invalid attack range",
        )


def basis(out):
    return {
        p.name: sha(p.read_bytes())
        for p in [
            HERE / f
            for f in (
                "well_geometry.py",
                "well_floor.mjs",
                "well_floor.js.inc",
                "well_grid.py",
                "well_road.mjs",
                "well_road.py",
                "well_survey.js.inc",
            )
        ]
        + [out / "care.json"]
    }


def diagnostics(first, second, work):
    detail = []
    seen = set()
    for name, home in (("initial", first), ("repeat", second)):
        for side in SIDES:
            rows = load(work, name + "-" + side)
            for obj, old in zip(rows, load(home, side + "-event"), strict=True):
                q = obj["q"]
                require(
                    old["q"] == q
                    and old["first"] == obj["first"]
                    and old["began"] == obj["start"]
                    and old["answered"] == obj["answered"],
                    "changed observation",
                )
                for _, _, _, _, p, r, _, v in obj["collisions"]:
                    require(0 <= v < 5 and abs(math.dist(p, r) - v) < 1e-8, "false warning")
                common = {k: v for k, v in obj.items() if k != "q"}
                key = (side, q["level"], q["seed"], digest(common))
                if q["grid"] == "alternating":
                    require(key in seen, "not a shared prefix")
                    seen.remove(key)
                    continue
                seen.add(key)

                def overlap(room, why, obj=obj):
                    return int(any(u[0] == room and u[1] == why and u[-1] < 1e-8 for u in obj["collisions"]))

                detail.append(
                    {
                        "panel": name,
                        "level": q["level"],
                        "side": side,
                        "seed": q["seed"],
                        "atRoad": overlap("road", "move"),
                        "startH6": overlap("h6", "start"),
                        "inH6": overlap("h6", "move"),
                        "reachesZero": int(bool(obj["zero"])),
                        "countZero": len(obj["zero"]),
                        "oldMelee": int(obj["won"] and any(t[-1] for t in obj["defeats"])),
                        "proof": digest(common),
                    }
                )
    require(not seen, "missing ruler")
    return detail


def won_road(x):
    """Only these archived two-cart runs have this exact independent receipt.

    The sealed harness calls the *H6* defeat flag "lost". At this junction
    the two staffed carts can pass only once all hostiles are gone. Both
    always proceed on a win. Check coverage against the independent H6 entry
    stamp for this historical cohort only. Future runs record road.lost.
    """
    receipt = x["goals"][0]
    require(receipt is None or receipt == 1, "partial convoy outside this cohort")
    crossed = receipt == 1
    reached = any(e["kind"] == "start" and e["room"] == "h6" for e in x["front"])
    require(crossed == reached, "unbound road outcome, read the native road receipt")
    return crossed


def summarize(archive, trace_rows):
    out = []
    for panel, grid, level, side in product(main.SETS, MODES, (1, 2), SIDES):

        def match(x, panel=panel, level=level, side=side):
            return (x["panel"], x["level"], x["side"]) == (panel, level, side)

        a = [v for v in archive if match(v)]
        b = [v for v in trace_rows if match(v) and v["grid"] == grid]
        require(len(a) == len(b) == (96 if panel == "initial" else 256), "scope")
        out.append(
            dict(
                panel=panel,
                grid=grid,
                level=level,
                side=side,
                n=len(a),
                **{
                    k: sum(v[k] for v in a)
                    for k in ("atRoad", "startH6", "inH6", "reachesZero", "countZero", "oldMelee")
                },
                **{
                    k: sum(v[k] for v in b)
                    for k in ("moves", "attacks", "starts", "melee", "rogue", "replacement", "both", "won")
                },
            )
        )
    return out


def build(first, second, work, parents, runhome, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    last.public(out)
    faults = diagnostics(first, second, work)
    codes = load(runhome, "links")
    previous = load(parents, "links")
    with tempfile.TemporaryDirectory(dir=runhome) as temp:
        for k, version in codes.items():
            verify_bundle(runhome / "programs" / version, version)
            require(
                run.build(Path(temp), parents / "programs" / previous["shared-" + k]).name == version,
                "new arena",
            )
        for k, version in load(first, "links").items():
            p = legacy.branch(Path(temp), first / "programs" / version)
            verify_bundle(work / "code" / p.name, p.name)
    book = {}
    records = []
    falls = []
    front = []
    measures = {}
    by_arm = {}
    eligible = paired.panel.cohort(runhome)
    baseline = {s: load(runhome, s + "-exit") for s in SIDES}
    for arm in ARMS:
        batches = {m: {} for m in MODES}
        by_arm[arm] = {}
        for side in SIDES:
            tag = side + "-" + arm
            raw = load(runhome, tag)
            expected = run.cases(side) if arm == "exit" else paired.questions(baseline[side], eligible, arm)
            require([r["q"] for r in raw] == expected, "incomplete replay")
            book[tag] = [len(raw), digest(raw)]
            by = {address(x["q"]): x for x in raw}
            home = by_arm[arm][side] = {}
            for old in baseline[side]:
                q = old["q"]
                l, seed, m = address(q)
                key = l, seed, m
                x = by.get(key, old)
                group = "initial" if main.panel(seed) in ("a", "b") else "repeat"
                if key not in by:
                    require(not paired.panel.witnessed(old), "unmeasured intervention")
                elif arm != "exit":
                    require(
                        x["front"] == old["front"]
                        and x["combat"] == old["combat"]
                        and paired.initial_path(x) == paired.initial_path(old),
                        "future decision leaks into opening",
                    )
                if arm == "exit":
                    victims = {
                        v[1]
                        for v in x["combat"]
                        if v[0] == "road" and v[2] in ("Ref Dagger", "Rapier") and v[5] and v[6] == 0
                    }
                    starts = [u for u in x["front"] if u["kind"] == "start"]
                    won = won_road(x)
                    require(starts and starts[0]["room"] == "road", "missing start")
                    front.append(
                        {
                            "panel": group,
                            "level": l,
                            "seed": seed,
                            "side": side,
                            "grid": m,
                            "moves": len(x["front"]) - len(starts),
                            "attacks": len(x["combat"]),
                            "starts": int(len(starts) > 1),
                            "won": int(won),
                            "melee": int(bool(victims) and won),
                            "rogue": int(won and "rogue" in victims),
                            "replacement": int(won and "wizard" in victims and side == "ref"),
                            "both": int(won and len(victims) > 1),
                            "movement": digest(x["front"]),
                            "actions": digest(x["combat"]),
                        }
                    )
                home[key] = x
                batches[m][side, l, seed] = x
                row, injuries = audit.inspect(x, side, arm)
                records.append({"panel": group, **row})
                falls.extend({"panel": group, **v} for v in injuries)
        for key, x in by_arm[arm]["full"].items():
            y = by_arm[arm]["ref"][key]
            paired.study.paired(x, y, "event")
        measures[arm] = grid_policy.choose(batches, geometry)
        by_arm[arm].clear()
        print(arm, book["full-" + arm][0], flush=True)
    teams, net, deltas = paired.plans(records)
    history = main.lane_results.initial.old.read(out / "ledger.csv")
    for label, stat in product(main.SETS, ("direction", "withOpen")):
        c = Counter(x[stat] for x in deltas if x["panel"] == label and x["part"] == "all")
        history.append(
            dict(scope="well-grid-" + label + "-" + stat, n=sum(c.values()), **{k: c[k] for k in LABELS})
        )
    scores = summarize(faults, front)
    mode = "alternating" if any(v["primary"] == "alternating" for v in measures.values()) else "square"
    info = {
        "rankEligible": False,
        "primary": mode,
        "basis": basis(out),
        "prior": "quarantined",
        "reason": "shared road and H6 endpoint occupancy",
        "programs": codes,
        "raw": book,
        "geometry": measures,
        "executed": sum(t[0] for t in book.values()),
        "rows": len(records),
        "files": [
            save(out, "retired", faults, compress=True),
            save(out, "front", front, compress=True),
            save(out, "space", scores),
            save(out, "active", records, compress=True),
            save(out, "falls", falls),
            save(out, "delivery", net),
            save(out, "comparison", deltas),
            save(out, "summary", teams),
            save(out, "directions-current", history),
        ],
    }
    (out / "clearance.json").write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    public(out)


def public(folder=main.PUBLIC):
    last.public(folder)
    info = json.loads((folder / "clearance.json").read_bytes())
    require(
        not info["rankEligible"]
        and info["basis"] == basis(folder)
        and info["prior"] == "quarantined"
        and info["rows"] == 22528
        and set(info["geometry"]) == set(ARMS)
        and info["executed"] == sum(n for n, h in info["raw"].values()),
        "mismatched layout",
    )
    require(
        info["primary"] == MODES[int(any(v["primary"] == "alternating" for v in info["geometry"].values()))],
        "different ruler",
    )
    require(
        {k for k, n, h in info["files"]}
        == {
            "retired.csv.gz",
            "front.csv.gz",
            "space.csv",
            "active.csv.gz",
            "falls.csv",
            "delivery.csv",
            "comparison.csv",
            "summary.csv",
            "directions-current.csv",
        },
        "missing artifact",
    )
    for file, n, h in info["files"]:
        p = folder / file
        require(
            sha(p.read_bytes()) == h and len(main.lane_results.initial.old.read(p)) == n, "changed " + file
        )
    return info


if __name__ == "__main__":
    build(*(Path(s) for s in sys.argv[1:]))
