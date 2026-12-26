"""Audit paired continuations and report earned objectives at fixed times."""

import argparse
import csv
import io
import json
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from . import mountain_entry as gate
from . import stone_days as days
from . import stone_routes as routes
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, verify_bundle

PARTY = ("wizard", "cleric", "warlock", "rogue")
MARKS = (16 * 3600, 171000, 430200)
PLANS = [
    "noLead",
    "contact",
    "town",
    "immediate",
    "oldNavigation",
    "noReaction",
    "blindBend",
    "short",
    "shortNoReaction",
    "low",
    "overnight",
    "replace",
    "noRetry",
    "unassisted",
    "rope",
    "ropeOnce",
    "ropeQuiet",
    "ropeNoHelp",
    "ropeInside",
    "ropeWatch",
    "ropeNight",
    "waitTwo",
    "waitFive",
    "exposed",
]
ROPE = set(PLANS[PLANS.index("rope") :])
FILES = [
    "stone_days.py",
    "stone_prefix.mjs",
    "stone_replay.mjs",
    "stone_tooth_edition.py",
    "stone_tooth_pins.json",
    *days.edition.FILES,
    "stone_routes.py",
    "stone_report.py",
    "mountain_entry.py",
    "entry_trials.py",
    "field_challenges.py",
]


def passage(row):
    events = row["passages"]
    inside = [
        gate.Crossing(e["id"], "B", "7", e["at"], e["event"])
        for e in events
        if e["to"] == "kitchen7" and e["living"]
    ]
    proof = gate.entrance(PARTY, inside)
    exits = [e for e in events if e["to"] == "lip"]
    require(
        all(
            (e["from"], e["to"]) in {("lip", "kitchen7"), ("kitchen7", "lip")}
            and row["found"] < e["at"] <= row["at"]
            for e in events
        )
        and len({e["event"] for e in events}) == len(events)
        and len({(e["id"], e["to"]) for e in events}) == len(events),
        "invalid chimney transfer",
    )
    require(
        not exits
        or proof["entrance"]
        and min(x["at"] for x in exits) > proof["earliest"],
        "return before group arrival",
    )
    cleared = (
        proof["entrance"]
        and len(exits) == 4
        and {x["id"] for x in exits} == set(PARTY)
        and all(
            p["at"] == "forest" and p["hp"] > 0 and not p["dead"] for p in row["final"]
        )
    )
    require(
        row["entrance"] is proof["entrance"]
        and row["withdrawal"] is (True if cleared else None)
        and (row["stop"] == "back-in-forest") == bool(cleared),
        "unsupported outcome",
    )
    return proof["earliest"], row["at"] if cleared else None


def check_row(r, prior, front):
    initial, final = r["initial"], r["final"]
    require(
        r["rankEligible"] is False
        and r["start"] == front["after"]
        and r["at"] >= r["start"]
        and all(tuple(p["id"] for p in state) == PARTY for state in [initial, final])
        and all(
            p["at"] == "outside" and p["hp"] == prior["positions"][p["id"]][2] > 0
            for p in initial
        )
        and final[-1]["arrows"] == initial[-1]["arrows"],
        "changed opening",
    )
    plan = r["plan"]
    if plan == "contact":
        require(
            r["at"] == r["start"] and not r["rests"] and not r["nav"],
            "unjustified disengagement",
        )
    else:
        require(r["offRoad"] == r["start"] + 600, "outside marker used as camp")
    if plan in ("noLead", "contact", "town"):
        require(
            not r["nav"]
            and not r["checks"]
            and not r["passages"]
            and not r["casts"]
            and not r["rests"],
            "free lead or action",
        )
    else:
        require(
            r["nav"]
            and r["found"] >= r["offRoad"] + 3600
            and (plan == "exposed" or r["approach"] >= r["found"]),
            "free entry",
        )
    if plan == "town":
        require(r["earliest"] == r["offRoad"] + 6 * 86400, "free town shopping")
    if r["nav"]:
        expected = r["offRoad"] + 6 * int("stowed" in r)
        for i, a in enumerate(r["nav"]):
            require(
                a["at"] == expected
                and a["mod"] == 5
                and (a["roll"] + a["mod"] >= 10) == a["pass"],
                "changed navigation",
            )
            unit = 3600 if plan == "oldNavigation" else 360
            require(
                (
                    a["lost"] == 0
                    if a["pass"]
                    else a["lost"] in range(unit, 7 * unit, unit)
                ),
                "wrong navigation cost",
            )
            require(
                not i or plan == "oldNavigation" and not r["nav"][i - 1]["pass"],
                "extra navigation check",
            )
            expected += a["lost"]
        require(
            r["found"] == expected + 3600
            and (plan != "oldNavigation" or r["nav"][-1]["pass"]),
            "unearned discovery",
        )
    guards = r["guards"]
    require((guards is None) == (plan == "contact"), "wrong exposure")
    if guards:
        moved = [q["id"] for q in guards["moves"]]
        require(
            len(set(moved)) == len(moved) == 7
            and moved.count("Burdug") == 1
            and sum(x.startswith("reserve11-") for x in moved) == 2
            and sum(x.startswith("reserve14-") for x in moved) == 4,
            "duplicated defenses",
        )
        expected = [
            (t, "room14" if i == 0 else "cave5")
            for i, t in enumerate(MARKS[1:])
            if t <= r["at"] and plan != "exposed"
        ]
        require(
            [(q["at"], q["room"]) for q in guards["passed"]] == expected
            and len({n for q in guards["passed"] for n in q["ids"]})
            == 4 * len(expected),
            "patrol reset",
        )
    expected_rests = {
        "short": 1,
        "shortNoReaction": 1,
        "low": 1,
        "overnight": 1,
        "replace": 1,
        "ropeNight": 1,
        "waitTwo": 2,
        "waitFive": 5,
        "exposed": 2,
    }
    require(len(r["rests"]) == expected_rests.get(plan, 0), "wrong rest policy")
    last = 0
    payer = initial
    for p in r["rests"]:
        long = p["kind"] == "long"
        require(
            p["start"] >= r["found"]
            and p["before"][0]["at"] == "forest"
            and (not long or p["start"] >= last + 57600),
            "premature rest",
        )
        if p.get("interrupted"):
            require(
                p["before"] == p["after"] and p["at"] == MARKS[1] and plan == "exposed",
                "unearned recovery",
            )
            continue
        require(
            p["at"] == p["start"] + (28800 if long else 3600)
            and len(set(p["events"])) == 4
            and p["replace"] == (plan == "replace" and long),
            "rest receipts",
        )
        if long:
            last = p["at"]
        if not long:
            before = p["before"][0]["slots"]
            wanted = (
                [2, before[1]]
                if plan == "low" or before[1] == 2
                else [0, before[1] + 1]
            )
            require(
                before[0] == 0 and p["after"][0]["slots"] == wanted,
                "extra Arcane Recovery",
            )
        else:
            require(p["after"][0]["slots"] == [4, 2], "missing long rest")
        payer = p["after"]
    require(
        final[1]["ready"] == (plan == "replace")
        and all(not p["ready"] for p in initial),
        "unearned spell",
    )
    for before, after in zip(payer, final, strict=True):
        slots = before["slots"].copy()
        for c in r["casts"]:
            if c["id"] == before["id"] and c["rank"]:
                slots[c["rank"] - 1] -= 1
        require(
            slots == after["slots"] and all(n >= 0 for n in slots), "unpaid casting"
        )
    cache = r["cache"]
    require(
        (cache["prepaidCp"], cache["lb"], len(cache["items"]))
        == ((200, 10, 2) if plan in ROPE else (0, 0, 0)),
        "wrong stock",
    )
    if plan in ROPE and r["checks"]:
        require(
            [k["knot"] for k in cache["knots"] if k["made"]] == ["join", "anchor"]
            and type(cache.get("secured")) is int
            and cache["secured"] < r["checks"][0]["at"]
            and cache["collection"],
            "unsecured equipment",
        )
    for knot in cache["knots"]:
        require(
            (knot["face"] + 5 >= 10) == knot["made"] and knot["at"] > r["approach"],
            "unearned knot",
        )
    earlier = {}
    for c in r["checks"]:
        tag = (c["from"], c["id"])
        prev = earlier.get(tag)
        require(
            c["dc"] == (5 if plan in ROPE else 15)
            and c["attempt"] == (0 if prev is None else prev["attempt"] + 1)
            and (
                prev is None
                or prev["result"] == "stalled"
                and c["at"] - prev["at"] >= 12
            ),
            "illegal repeat",
        )
        earlier[tag] = c
        if c["spell"]:
            paid = [u for u in r["casts"] if u["at"] <= c["at"] and u["id"] == "cleric"]
            require(
                bool(paid)
                and paid[-1]["target"] == c["id"]
                and paid[-1]["spell"] == c["spell"]
                and c["at"] < paid[-1]["until"],
                "missing active concentration",
            )
        require(
            (c["second"] is not None) == (c["spell"] == "Enhance Ability")
            and (1 <= c["bonus"] <= 4) == (c["spell"] == "Guidance")
            and c["skill"] == c["saveMod"] == -1,
            "wrong spell or modifier",
        )
        margin = max(c["face"], c["second"] or 0) + c["skill"] + c["bonus"] - c["dc"]
        save = c["savingThrow"]
        result = (
            "made"
            if margin >= 0
            else "fell" if save is not None and save + c["saveMod"] < 10 else "stalled"
        )
        require(
            c["margin"] == margin
            and (margin <= -5) == (save is not None)
            and result == c["result"],
            "misread climb",
        )
    falls = [c for c in r["checks"] if c["result"] == "fell"]
    ff = [c for c in r["casts"] if c["spell"] == "Feather Fall"]
    require(
        len(falls) == int("fall" in r) == int(r["stop"] == "fall-alert")
        and len(ff) <= len(falls),
        "unbound trigger",
    )
    if falls:
        f = r["fall"]
        require(
            falls == r["checks"][-1:]
            and f["id"] == falls[0]["id"]
            and f["alert"] == "cave5"
            and f["slow"] == bool(ff) == (f["impact"] == 0)
            and 1 <= f["coals"] <= 6
            and (not ff or ff[0]["target"] == f["id"] and ff[0]["at"] == falls[0]["at"])
            and f["hp"] == max(0, f["before"] - f["impact"] - f["coals"]),
            "fall silently waived",
        )
    # Match every physical transition to exactly one check. A fall on
    # the way back lands in the same room; it is never an upward crossing.
    moves = []
    for c in r["checks"]:
        if c["result"] == "made":
            moves.append((c["id"], c["from"], c["at"] + 30))
        elif c["result"] == "fell" and c["from"] == "lip":
            moves.append((c["id"], c["from"], r["fall"]["at"]))
    require(
        moves == [(e["id"], e["from"], e["at"]) for e in r["passages"]],
        "missing or free passage",
    )
    return passage(r)


def progress(row, times, threshold):
    earned = sum(t is not None and t < threshold for t in times)
    # A completed segment is irrevocable. An unresolved contact before
    # the cut has an open tail; a documented ongoing wait has none yet.
    observed = (
        row["at"] >= threshold or row.get("earliest", 0) >= threshold or earned == 2
    )
    return earned, earned if observed else 2


def summarize(rows, times):
    n = len(rows)
    readings = {}
    for t in MARKS:
        intervals = [progress(r, times[r["seed"], r["plan"]], t) for r in rows]
        readings[str(t)] = [sum(xs) for xs in zip(*intervals, strict=True)]
    return {
        "n": n,
        "entered": sum(r["entrance"] is True for r in rows),
        "withdrew": sum(r["withdrawal"] is True for r in rows),
        "zeroHP": sum(any(p["hp"] == 0 for p in r["final"]) for r in rows),
        "falls": sum("fall" in r for r in rows),
        "castRanks": dict(
            Counter(
                str(c["rank"])
                for r in rows
                for c in r["casts"]
                if c["spell"] == "Feather Fall"
            )
        ),
        "exits": dict(Counter(r["stop"] for r in rows)),
        "halvesByTime": readings,
        "wholeSampleByTime": {
            k: [str((F(464) + F(z, 2)) / 512) for z in ends]
            for k, ends in readings.items()
        },
        "throughSample": [min(r["at"] for r in rows), max(r["at"] for r in rows)],
    }


def audit(prefix, rows):
    old, pending = days.inputs()
    days.check_prefix(prefix, old, pending)
    front = {r["seed"]: r for r in prefix if r["regroup"]}
    require(
        [(r["seed"], r["plan"]) for r in rows]
        == [(s, k) for k in PLANS for s in pending],
        "selection changed",
    )
    times = {
        (r["seed"], r["plan"]): check_row(r, pending[r["seed"]], front[r["seed"]])
        for r in rows
    }
    index = {(r["seed"], r["plan"]): r for r in rows}
    for n in pending:
        base = index[n, "immediate"]
        require(
            all(index[n, k]["initial"] == base["initial"] for k in PLANS),
            "reset between plans",
        )
        for k in (
            "noReaction",
            "blindBend",
            "short",
            "shortNoReaction",
            "low",
            "overnight",
            "oldNavigation",
        ):

            def common(r):
                return [
                    [
                        c[key]
                        for key in (
                            "id",
                            "from",
                            "face",
                            "bonus",
                            "savingThrow",
                            "result",
                        )
                    ]
                    for c in r["checks"]
                ]

            require(common(index[n, k]) == common(base), "unpaired events")
    fixed = json.loads((days.edition.VOLUME / "bounded.json").read_bytes())[
        "conditional"
    ]["ordinary"]["total"]
    require(
        F(fixed["high"]) * 512 == 486
        and fixed["stillOpen"] == len(pending)
        and not any(p["dead"] for r in rows for p in r["final"]),
        "new deaths need a fresh upper bound",
    )
    require(
        sum(F(r["lower"]) for r in old) == 464
        and all(F(r["lower"]) == 0 for r in old if r["seed"] in pending),
        "do not count the opening twice",
    )
    return {k: summarize([index[n, k] for n in pending], times) for k in PLANS}


def compare_previous(data):
    old = days.edition.VOLUME.parent / "entrance-20261213/chimney.csv"

    def read(raw):
        return csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))

    count = 0
    for x, y in zip(read(data), read(old.read_bytes()), strict=True):
        require(
            all(x[k] == y[k] for k in ("key", "variant", "team")), "changed trajectory"
        )
        for mode, before in (("bare_first", "allBare"), ("fixed_first", "allRope")):
            for who, b in (("party", "Party"), ("replacement", "Reference")):
                require(
                    F(x[mode + "_" + who]) == F(y[before + b]), "changed first attempt"
                )
                count += 1
    require(count == 4600, "not all pairs")
    return count


def inspect(work):
    index = json.loads((work / "execution.json").read_bytes())
    prefix = list(map(json.loads, (work / "prefix.jsonl").read_bytes().splitlines()))
    rows = list(map(json.loads, (work / "full.jsonl").read_bytes().splitlines()))
    require(
        index["prefix"] == digest(prefix)
        and index["full"] == digest(rows)
        and index["plans"] == PLANS,
        "stale evidence",
    )
    table = (work / "seats.csv").read_bytes()
    anchor = json.loads(routes.entry.chain.RECEIPTS.read_bytes())["levels"][2]
    return {
        "program": {k: sha((HERE / k).read_bytes()) for k in FILES},
        "rankEligible": False,
        "old": days.edition.FRONT,
        "edition": index["edition"],
        "measurements": index["full"],
        "prefix": index["prefix"],
        "roles": dict(
            source=anchor["sha256"],
            actor=anchor["native"],
            subjects=anchor["subjects"],
            options=anchor["options"],
            seats=sha(table),
            prior=compare_previous(table),
            **routes.describe(table)
        ),
        "exact": routes.exact(),
        "conditions": audit(prefix, rows),
    }


def publish(work, cards, native):
    require(not work.is_relative_to(ROOT), "use an external work directory")
    index = json.loads((work / "execution.json").read_bytes())
    verify_bundle(work / index["edition"], index["edition"])
    verify_bundle(work / "previous" / "actual" / days.edition.FRONT, days.edition.FRONT)
    table, _ = routes.compare(cards, native)
    write(work / "seats.csv", table)
    data = inspect(work)
    write(
        work / "summary.json",
        (
            json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n"
        ).encode(),
    )
    return data


def verify(work=days.PUBLIC):
    days.edition.sources()
    data = inspect(work)
    require(
        data == json.loads((work / "summary.json").read_bytes()),
        "changed program or outcome",
    )
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--work", type=Path)
    parser.add_argument("--cards", type=Path)
    parser.add_argument("--native", type=Path)
    args = parser.parse_args()
    if args.work and args.cards and args.native:
        report = publish(args.work.resolve(), args.cards, args.native)
    elif not any(vars(args).values()):
        report = verify()
    else:
        parser.error(
            "generate with --work, --cards, --native or verify without arguments"
        )
    print(report["edition"], len(report["conditions"]), report["roles"]["prior"])
