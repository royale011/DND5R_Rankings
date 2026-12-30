"""Validate rescue routes and compare the actual checked party with its same-seed replacement."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import steed_rescue as play
else:
    import steed_rescue as play

PUBLIC = ROOT / "docs/work-notes/steed-20261225"
TAPE = "touch.jsonl.xz"
base = play.gate
parent = base.prior
RULES = ("allies", "subject")


def control(grid, actor, mode, entry):
    conflict, instances, cost, wakes, mobile = entry
    require(
        (not conflict or conflict[0] in ("occupied", "dance", "area"))
        and mobile in (0, 1)
        and wakes >= 0
        and (cost or not mobile + wakes),
        "missed exposure",
    )
    last = 0
    chosen = None
    for row in instances:
        turn, who, initiative, stable, other, anybody, point, legal = row
        require(
            actor == who
            and last < turn
            and 0 <= initiative < 10
            and tuple(point) in play.trail.TRACK
            and other <= anybody
            and stable in (0, 1)
            and legal in (0, 1)
            and not chosen,
            "illegal extra action",
        )
        last = turn
        if legal and (mode == "first" or mode == "alone" and not other):
            chosen = row
    require(bool(chosen) == bool(cost), "missed actual charge")
    distance = 0
    if chosen:
        selected, track, distance, parity, terrain, amount = cost
        occupied = frozenset(map(tuple, terrain))
        require(
            selected == chosen
            and tuple(chosen[6]) in occupied
            and 4 <= amount <= 18
            and (not conflict or conflict[1] >= chosen[0]),
            "unpaid touch",
        )
        route = play.path(grid, tuple(chosen[6]), occupied)
        require(
            route
            and (tuple(map(tuple, track)), distance, parity) == route
            and distance <= 60,
            "wrong path",
        )
        mid = len(track) // 2
        require(
            len(track) % 2 == 1
            and track == track[::-1]
            and play.nav.view(grid, tuple(track[mid]), 2, tuple(chosen[6]), 1, 5)
            and all(
                set(play.cells.cells(tuple(x), 2)).isdisjoint(occupied) for x in track
            ),
            "impossible reach",
        )
    return Counter(
        mount=1,
        conflict=int(bool(conflict)),
        charge=int(bool(cost)),
        firstAid=int(bool(cost) and not conflict),
        downTurn=int(bool(instances)),
        canReach=int(any(v[7] for v in instances)),
        atZero=int(bool(cost) and not chosen[4]),
        lastActor=int(bool(cost) and not chosen[5]),
        ready=mobile,
        nextStart=int(wakes > 0),
        feet=distance,
    )


def scan(root):
    names = {
        int(t["index"]): t["identity"]
        for t in data(parent.play.archived.checks.PUBLIC / "parties.csv")
    }
    counts = defaultdict(Counter)
    paired = defaultdict(Counter)
    recorded = 0
    with (
        lzma.open(root / TAPE) as tests,
        lzma.open(base.PUBLIC / base.TAPE) as previous,
        lzma.open(parent.SOURCE / parent.play.archived.TAPE) as history,
    ):
        for j, case in enumerate(play.trace.replay.model.fresh()):
            seed, new = json.loads(next(tests))
            earlier, events = json.loads(next(previous))
            original, ledger, _, _ = json.loads(next(history))
            require(seed == earlier == original == case[0], "mispaired")
            retained = {(i, g, a): (h, e) for i, h, g, a, e in new}
            require(len(retained) == len(new), "duplicate creature")
            actor_slot = case[1].index(0)
            other = tuple(
                case[1].index(v + 1) for v, c in enumerate(case[2]) if c == "Paladin"
            )
            checks = {}
            empty = Counter(
                {
                    "mount": 0,
                    "conflict": 0,
                    "charge": 0,
                    "firstAid": 0,
                    "downTurn": 0,
                    "canReach": 0,
                    "atZero": 0,
                    "lastActor": 0,
                    "ready": 0,
                    "nextStart": 0,
                    "feet": 0,
                }
            )
            for pos, entry in enumerate(events):
                i, h, g, rule, prior, *frame = entry
                if rule != "respond":
                    continue
                focal = (actor_slot,) if names[i] in play.TARGETS else ()
                owners = other + focal
                require(len(set(owners)) == len(owners) <= 2, "duplicate Paladin")
                fin = frame[1][0]
                key, board, raw = ledger[pos // 2]
                require((key, board) == (h, g) and raw[0] == prior, "other endpoint")
                group = parent.assess(prior, raw[1], actor_slot)
                inactive = fin == "incapacitated"
                payments = {}
                for actor in owners:
                    hand, conditions = retained.pop((i, g, actor))
                    require(hand == h, "different opening")
                    for mode, (tag, cost, register, trace) in zip(
                        play.ARMS, conditions, strict=True
                    ):
                        require(tag == mode, "different policy")
                        counters = control(g, actor, mode, cost)
                        if tag == "check" or not counters["charge"]:
                            require(
                                register == prior[:11] and frame == trace,
                                "no activation, but changed verdict",
                            )
                        signed = base.admit("rear", register, trace, False)
                        payments[actor, mode] = counters, register, signed
                        recorded += 1
                for policy in RULES:
                    who = (
                        None if not owners else owners[0 if policy == "allies" else -1]
                    )
                    for mode in play.ARMS:
                        if who is None:
                            stats, register, measured = (
                                empty,
                                prior,
                                {
                                    "first": group["first"],
                                    "dead": group["losses"],
                                    "unknown": group["unresolved"],
                                },
                            )
                        else:
                            stats, register, measured = payments[who, mode]
                        gained = measured["first"] - group["first"]
                        checks[i, g, policy, mode] = gained, stats["conflict"]
                        for arm in ("all", "ab"[j // 286]):
                            t = counts[g, policy, mode, i, arm]
                            t.update(stats)
                            t.update(
                                n=1,
                                before=group["first"],
                                first=measured["first"],
                                dead=measured["dead"],
                                open=measured["unknown"],
                                plus=max(0, gained),
                                minus=max(0, -gained),
                                unaffected=int(who is None),
                                down=int(inactive),
                                downWithMount=int(inactive and who is not None),
                                downBeforeDeath=int(
                                    inactive and who is not None and group["dead"] < 4
                                ),
                                clearGain=int(not stats["conflict"]) * gained,
                                unknownConflict=int(stats["conflict"]) * gained,
                                downUsed=int(inactive and stats["charge"]),
                                downClear=int(inactive and not stats["conflict"])
                                * gained,
                                downGain=gained * int(inactive),
                                downNext=int(inactive and stats["nextStart"]),
                                afterTransfer=int(bool(register[5] + register[6])),
                            )
            require(
                not retained and len(checks) == 41 * 2 * len(RULES) * len(play.ARMS),
                "missed treatment",
            )
            for (i, g, policy, mode), (a, c) in checks.items():
                b, d = checks[0, g, policy, mode]
                for batch in ("all", "ab"[j // 286]):
                    paired[g, policy, mode, i, batch].update(
                        refGain=b,
                        netGain=a - b,
                        paired=int(not (c or d)),
                        pairedDiff=(a - b) * int(not (c or d)),
                    )
        require(
            not tests.read(1) and not previous.read(1) and not history.read(1),
            "surplus",
        )
    rows = []
    for key, values in sorted(counts.items()):
        g, policy, arm, i, batch = key
        ref = counts[g, policy, arm, 0, batch]
        change = paired[key]
        n = 572 if batch == "all" else 286
        require(
            values["n"] == n
            and values["n"] == values["mount"] + values["unaffected"]
            and values["first"] + values["dead"] + values["open"] == 3 * n
            and values["first"] - values["before"]
            == values["plus"] - values["minus"]
            == values["clearGain"] + values["unknownConflict"]
            and change["netGain"]
            == values["first"] - values["before"] - change["refGain"],
            "inconsistent gains",
        )
        rows.append(
            dict(
                grid=g,
                preference=policy,
                arm=arm,
                index=i,
                batch=batch,
                identity=names[i],
                **values,
                **change,
                addedVsRef=values["first"] - ref["first"],
                rankEligible=False,
            )
        )
    return rows, recorded


def info(out):
    return {
        "schema": "steed-safeguard-1",
        "rankEligible": False,
        "rules": play.rules(),
        "programs": {
            p.name: sha(p.read_bytes())
            for p in map(
                Path,
                (__file__, play.__file__, play.cells.__file__, play.trail.__file__),
            )
        },
        "prior": sha((base.PUBLIC / base.TAPE).read_bytes()),
        "log": sha((out / TAPE).read_bytes()),
    }


def publish(raw, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=3) as f:
        for j in range(572):
            f.write((raw / f"{j}.json").read_bytes() + b"\n")
    rows, n = scan(out)
    doc = info(out)
    doc.update(file=save(out, "road", rows), native=n)
    (out / "evidence.json").write_bytes(encode(doc) + b"\n")


def verify(out=PUBLIC):
    doc = json.loads((out / "evidence.json").read_bytes())
    file, count, stamp = doc.pop("file")
    n = doc.pop("native")
    require(
        doc == info(out) and sha((out / file).read_bytes()) == stamp, "changed test"
    )
    rows, total = scan(out)
    require(
        total == n
        and count == len(rows)
        and [{k: str(v) for k, v in t.items()} for t in rows] == data(out / file),
        "inconsistent evidence",
    )
    return n


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
