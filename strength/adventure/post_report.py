"""At the same fort openings count everyone, including the garrison already stationed there."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import sha
from strength.adventure.validation import encode
from strength.storage import ROOT

if __package__:
    from . import post_census as trial
else:
    import post_census as trial

DAYS = trial.days
PUBLIC = DAYS.OUTPUT.parent / "garrison-20261225"
FILE = "personnel.json.gz"
SHARES = (0, 25, 50, 75, 100)


def check(raw, state):
    branch, dead, stable, up, withdrawn, safe, cleared, turn, stop, hp = state
    require(
        all(
            type(x) is int and 0 <= x <= 255
            for x in (dead, stable, up, withdrawn, safe)
        )
        and branch in (-1, 0, 1)
        and not dead & (stable | up | withdrawn)
        and not stable & up
        and not withdrawn & 31
        and safe == ((stable | up) if cleared else withdrawn & (stable | up))
        and cleaned_bool(cleared)
        and type(turn) is int
        and turn > 0
        and (hp > 0) == bool(up & 1),
        "invalid garrison",
    )
    s, body, left, hands, *_ = raw
    require(
        bool(hands) == bool(body[1][trial.field.RESULT.index("delivery")]),
        "missing receipt",
    )
    if hands:
        _, _, _, h, others, _, gone = hands[0]
        require(
            len(hands) == 1
            and cleared
            and hp == h > 0
            and set(gone)
            == {k for i, k in enumerate(trial.PEOPLE) if withdrawn & (1 << i)}
            and set(others)
            == {k for i, k in enumerate(trial.PEOPLE) if i and safe & (1 << i)},
            "false receipt",
        )
    m = Counter(
        visits=1,
        meet=int(bool(hands)),
        clear=cleared,
        commander=int(bool(dead & 1)),
        commandSafe=int(bool(safe & 1)),
        fallen=int(stop == "fallen"),
        insideDead=(dead & 31).bit_count(),
        courtDead=(dead & 224).bit_count(),
        stationDead=dead.bit_count(),
        stationSafe=safe.bit_count(),
        stationOpen=8 - dead.bit_count() - safe.bit_count(),
        patrolLost=left[3].bit_count(),
        roadLoss=s[1].bit_count(),
        recovered=s[0].bit_count(),
        exposed=left[0].bit_count(),
        deceased=(left[3].bit_count() + dead.bit_count()),
    )
    # Neither positive HP on an insecure board nor a last-known position is certified safety.
    require(not (left[0] & ~s[0]) and not (left[3] & ~s[0]), "earlier death")
    return m


def cleaned_bool(x):
    return type(x) is int and x in (0, 1)


def trade_grid():
    rows = data(DAYS.OUTPUT / "trade.csv")
    return {(r["grid"], r["batch"], int(r["index"])): r for r in rows}


def evaluate(records):
    totals = defaultdict(Counter)
    pairs = defaultdict(Counter)
    seen = 0
    for seq, (case, actors) in enumerate(trial.checked_rows()):
        seed, visited = records[seq]
        require(seed == case[0], "different seed")
        for pack, (expected, _, g, cover, defend) in zip(visited, actors, strict=True):
            ix, mode, x, y = pack
            require([ix, mode] == [expected, g], "changed seat")
            a, b = check(cover, x), check(defend, y)
            seen += 1
            require(
                a["recovered"] == b["recovered"] and a["exposed"] == b["exposed"],
                "different parties",
            )
            unresolved_a = a["stationOpen"] + (a["exposed"] - a["patrolLost"]) * (
                1 - a["clear"]
            )
            unresolved_b = b["stationOpen"] + (b["exposed"] - b["patrolLost"]) * (
                1 - b["clear"]
            )
            change = b["deceased"] - a["deceased"]
            clear_pair = a["clear"] * b["clear"]
            diff = Counter(
                bothClear=clear_pair,
                clearedGuard=clear_pair * (b["stationDead"] - a["stationDead"]),
                clearedPatrol=clear_pair * (b["patrolLost"] - a["patrolLost"]),
                guardFloor=b["stationDead"] - a["stationDead"] - a["stationOpen"],
                guardCeiling=b["stationDead"] - a["stationDead"] + b["stationOpen"],
                minDiff=change - unresolved_a,
                maxDiff=change + unresolved_b,
                spared=(x[1] & ~y[1]).bit_count(),
                lost=(y[1] & ~x[1]).bit_count(),
                newlySafe=(y[5] & ~x[5]).bit_count(),
                formerlySafe=(x[5] & ~y[5]).bit_count(),
                deathDiff=b["stationDead"] - a["stationDead"],
                safetyDiff=b["stationSafe"] - a["stationSafe"],
                openDiff=b["stationOpen"] - a["stationOpen"],
                patrolDiff=b["patrolLost"] - a["patrolLost"],
                allDiff=b["deceased"] - a["deceased"],
                commanderDiff=b["commander"] - a["commander"],
                commanderSafeDiff=b["commandSafe"] - a["commandSafe"],
                delivery=b["meet"] - a["meet"],
                addedMeeting=int(b["meet"] > a["meet"]),
                addedMeetingCommanderLostBefore=int(
                    b["meet"] > a["meet"] and a["commander"]
                ),
            )
            for batch in ("ab"[seq // 286], "all"):
                key = (g, batch, ix)
                pairs[key].update(diff)
                totals[key, "stand"].update(a)
                totals[key, "defend"].update(b)
    require(
        seen == 15319 and len(records) == 572 and len(pairs) == 246,
        "different station coverage",
    )
    ledger = trade_grid()
    result = []
    effects = []
    for key, d in sorted(pairs.items()):
        grid, batch, i = key
        a, b = (totals[key, x] for x in ("stand", "defend"))
        checkrow = ledger[key]
        require(
            a["visits"] == b["visits"] == int(checkrow["meetings"])
            and d["delivery"] == int(checkrow["gained"]) - int(checkrow["lost"])
            and d["patrolDiff"] == int(checkrow["additional"]) - int(checkrow["spared"])
            and d["allDiff"] == d["deathDiff"] + d["patrolDiff"]
            and d["deathDiff"] == d["lost"] - d["spared"]
            and d["safetyDiff"] == d["newlySafe"] - d["formerlySafe"]
            and d["safetyDiff"] + d["openDiff"] + d["deathDiff"] == 0,
            "unpaired",
        )
        for policy, c in zip(("stand", "defend"), (a, b), strict=True):
            result.append(dict(grid=grid, batch=batch, index=i, arm=policy, **c))
        ref = pairs[grid, batch, 0]
        goal = 9 * (d["delivery"] - ref["delivery"])
        cost = d["patrolDiff"] - ref["patrolDiff"]
        require(
            goal == int(checkrow["earnedNet"])
            and goal - cost == int(checkrow["retainedNet"]),
            "unmatched fee",
        )
        effects.append(
            dict(
                grid=grid,
                batch=batch,
                index=i,
                **d,
                **{"portion" + str(p): 100 * goal - p * cost for p in SHARES},
            )
        )
    tests = []
    for p in SHARES:
        changes = {}
        for g, batch in product(trial.field.MODES, ("all", "a", "b")):
            cells = [
                z
                for z in effects
                if z["grid"] == g and z["batch"] == batch and z["index"]
            ]
            changes[g, batch] = {
                z["index"] for z in cells if z["portion0"] * z["portion" + str(p)] < 0
            }
        common = set.intersection(
            *(changes[g, b] for g, b in product(trial.field.MODES, "ab"))
        )
        for (g, b), ids in changes.items():
            tests.append(
                {
                    "grid": g,
                    "batch": b,
                    "portion": p,
                    "flips": len(ids),
                    "common": len(common),
                    "members": " ".join(str(i) for i in sorted(common)),
                }
            )
    return {"members": result, "differences": effects, "choices": tests}


def provenance(out):
    return {
        "schema": "fort-recount-v1",
        "rankEligible": False,
        "names": list(trial.PEOPLE),
        "cases": sha((out / FILE).read_bytes()),
        "earlier": sha((DAYS.OUTPUT / "evidence.json").read_bytes()),
        "scripts": {
            p.name: sha(p.read_bytes())
            for p in map(
                Path,
                (
                    __file__,
                    trial.__file__,
                    trial.field.__file__,
                    DAYS.__file__,
                    trial.field.fort.__file__,
                    trial.field.POST.__file__,
                ),
            )
        },
    }


def publish(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    jobs = trial.field.play.model.fresh()
    require(
        {p.name for p in root.glob("*.json")}
        == {str(case[0]) + ".json" for case in jobs},
        "missing cases",
    )
    records = [
        json.loads((root / (str(case[0]) + ".json")).read_bytes()) for case in jobs
    ]
    tables = evaluate(records)
    out.mkdir()
    (out / FILE).write_bytes(gzip.compress(encode(records), mtime=0))
    m = provenance(out)
    m["files"] = [save(out, k, rows) for k, rows in tables.items()]
    (out / "evidence.json").write_bytes(encode(m) + b"\n")


def verify(out=PUBLIC):
    meta = json.loads((out / "evidence.json").read_bytes())
    files = meta.pop("files")
    require(meta == provenance(out), "changed inputs")
    tables = evaluate(json.loads(gzip.decompress((out / FILE).read_bytes())))
    for (k, rows), (f, n, d) in zip(tables.items(), files, strict=True):
        require(
            f == k + ".csv"
            and len(rows) == n
            and sha((out / f).read_bytes()) == d
            and data(out / f) == [{a: str(b) for a, b in r.items()} for r in rows],
            "changed comparisons",
        )
    return len(tables["members"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
