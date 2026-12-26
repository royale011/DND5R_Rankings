"""Post-blast evidence: actual damage, independent falls and a conditional, lit ground-level corridor."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from strength.adventure import blast_status as run
from strength.adventure import exit_confirm, exit_masks, rod_shares
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

PUBLIC = ROOT / "docs/work-notes/after-blast-20261226"
TAPE = "blast.jsonl.xz"


@lru_cache(None)
def unaided(failed, passed):
    require(
        type(failed) is int and type(passed) is int and min(failed, passed) >= 0,
        "invalid vital signs",
    )
    if failed >= 3:
        return F(0)
    if passed >= 3:
        return F(1)
    return (
        1
        + unaided(failed + 2, passed)
        + 8 * unaided(failed + 1, passed)
        + 10 * unaided(failed, passed + 1)
    ) / 20


def land(party, ground, fall):
    people, loose = fall
    affected = set()
    for i, x, h, rope, damage, (fail, dead), after, now in people:
        p = party[i]
        require(
            p[1] == "inside"
            and not p[2]
            and p[6] == [x, 0, h]
            and x in (0, 5)
            and 0 < h < 85
            and h % 5 == 0
            and h // 10 <= damage <= 6 * (h // 10)
            and i not in affected
            and type(rope) is bool
            and (fail, dead) == (p[9], p[5])
            and (now or after == fail + 1),
            "unpaid fall",
        )
        affected.add(i)
    require(
        bool(loose) == (bool(ground) and 0 < ground[2] < 85)
        and (not loose or loose == ground),
        "unlocated fragment",
    )
    return affected


def follow(before, proof, trial, seat):
    (
        start,
        arrive,
        stop,
        actor,
        wait,
        owner,
        holder,
        out,
        bill,
        mask,
        events,
        prior,
        now,
    ) = trial
    require(
        start == before[0]
        and start < arrive <= stop
        and 0 <= wait <= 4
        and events
        and set(out) <= {0, 1, 2, 3}
        and {owner, holder} <= set(out)
        and bill["pieceOut"]
        and not bill["arrived"]
        and bill["atDoor"] == bill["delivered"]
        and bill["crossed"] == len(out) * bill["delivered"]
        and mask[0] == exit_masks.bits(out)
        and mask[4] == (mask[0] if bill["delivered"] else 0)
        and not proof[0] & ~mask[0]
        and not proof[3] & ~mask[3],
        "unmatched return",
    )
    for old, current in zip(prior, now, strict=True):
        require(
            old[6] == current[6][: len(old[6])]
            and all(v <= u for u, v in zip(old[7], current[7], strict=True)),
            "recovered slots",
        )
    ledger = Counter(
        rescues=actor >= 0,
        walked=actor < 0,
        hours=wait,
        waited=wait > 0,
        completed=bill["delivered"],
        outside=mask[0].bit_count() - proof[0].bit_count(),
        subsequentDeaths=mask[3].bit_count() - proof[3].bit_count(),
        crossed=bill["crossed"],
        selfCrossed=bool(mask[4] & (1 << seat)),
    )
    if bill["delivered"]:
        n = len(out) * (1 + int(bill["hours"] > 8))
        require(
            2 <= bill["hours"] <= 16
            and bill["food"] == n
            and bill["water"] == 2 * n
            and stop - arrive
            == 600 * (bill["hours"] + 16 * int(bill["hours"] > 8)) + 1,
            "return costs",
        )
    require(
        actor == -1 or actor in range(4) and proof[0] & (1 << actor),
        "uninvolved helper",
    )
    last = start
    for number, (at, who, action, *details) in enumerate(events):
        # If nobody downstairs needed care, the already safe searcher is
        # still at the entrance. This marker credits neither time nor a rescue.
        at_exit = (
            number == 0
            and action == "outside"
            and who == actor
            and who >= 0
            and proof[0] & (1 << who)
            and details == [start]
            and at == start
        )
        require(
            (start < at or at_exit) and at <= arrive and at >= last and who in range(4),
            "crossed order",
        )
        last = at
        if action == "move":
            a, b, spent, budget = details
            require(
                a != b
                and a % 5 == b % 5 == 0
                and -30 <= min(a, b) <= max(a, b) <= 5
                and spent == abs(a - b) * 2 - 5 * (b == -30)
                and spent <= budget,
                "free crossing",
            )
            ledger["feet"] += spent
        if action in ("third", "second", "look"):
            require(
                actor == who and -30 <= details[0] <= 5 and details[0] % 5 == 0,
                "invisible recipient",
            )
    for field in ("second", "third", "heal", "medicine"):
        ledger[field] = int(any(v[2] == field for v in events))
    return ledger


def inspect(case, prior, row):
    origin, role, tag, g, paths, seals, modes = prior
    require(
        [origin, role, tag, g] == row[:4] and [item[0] for item in row[4]] == modes,
        "different deployment",
    )
    seed, slot = case[0], case[1].index(0)
    kind = "archers" if origin == "farmer" else "rotations"
    proof, cells = exit_confirm.saved()[kind, seed, slot, role, tag, g]
    require(proof == run.digest(paths), "wrong entry")
    for mode, entry, initial, endpoint, extra, gravity, single in row[4]:
        i = ("same", "fast").index(mode)
        x = run.rod.assignment_entry.outcomes(paths)[i]
        _, second, third, drop, party = endpoint
        require(
            initial == cells[i]
            and entry == seals[i][1]
            and [v[0] for v in party] == list(range(4))
            and bool(drop) == (not any(v[7] for v in party))
            and exit_masks.bits(t[0] for t in party if t[1] == "outside") == initial[0],
            "inconsistent endpoint",
        )
        if not drop:
            require(party[third][7], "missing third piece")
        changed = land(party, drop, gravity)
        both = (second in changed or party[second][6][2] == 0) and (
            bool(gravity[1]) or (drop or party[third][6])[2] == 0
        )
        available = bool(initial[0])
        lower = not x["delivered"] and both
        require(
            bool(extra) == (lower and available)
            and (single is not None) == (lower and not available),
            "unknown origin",
        )
        t = Counter(
            observed=1,
            missing=1 - x["delivered"],
            falling=len(changed),
            ropes=sum(int(p[3]) for p in gravity[0]),
            deliveredFalls=x["delivered"] * len(changed),
            loose=bool(gravity[1]),
            lower=lower,
            alone=single is not None,
            upper=not x["delivered"] and not both,
            unresolvedUpper=not x["delivered"] and not both and available,
        )
        if not x["delivered"]:
            awake = [v for v in party if v[1] == "inside" and v[3]]
            t.update(
                liveOutside=available,
                acting=bool(awake),
                inTransit=any(not any((v[2], v[4], v[5])) for v in party),
                allDead=initial[3] == 15,
                spell=any(any(a[10]) for a in awake),
                united=any(v[0] == second == third and v[7] for v in awake),
            )
        if extra:
            t.update(follow(endpoint, initial, extra, slot))
        if single is not None:
            for person, rolls, hp, stable, dead in single:
                require(
                    not initial[0]
                    and any(
                        t[0] == person and t[6] == 1 and not t[7] for t in gravity[0]
                    )
                    and all(type(v) is int and 1 <= v <= 20 for v in rolls)
                    and int(bool(hp)) + int(stable) + int(dead) == 1,
                    "unsettled patient",
                )
                t.update(unsupported=1, fellAlone=int(dead))
        yield (origin, role, tag, g, mode), t


def effect(totals):
    values = []
    for x in data(rod_shares.PUBLIC / "seats.csv"):
        if x["method"] != "prior" or x["style"] != "mean" or x["batch"] != "all":
            continue
        group, name, g, mode = (x[k] for k in ("input", "name", "grid", "exit"))
        groups = [
            totals[group, "archer", name, g, mode],
            totals["original", "front", name, g, mode],
        ]
        ref = totals["original", "reserve", "off", g, mode]

        def net(field, groups=groups, ref=ref):
            return F(sum(t[field] for t in groups) - 2 * ref[field], 4 * 572)

        gain = net("completed")
        post = F(x["removal"]) + F(3, 4) * gain
        values.append(
            {
                "input": group,
                "name": name,
                "grid": g,
                "exit": mode,
                "base": x["removal"],
                "soloChange": F(3, 4) * net("walked"),
                "allChange": F(3, 4) * gain,
                "conditional": post,
                "upperWithWalkers": sum(q["unresolvedUpper"] for q in groups),
                "reserveUpperWithWalkers": ref["unresolvedUpper"],
                "rankEligible": False,
            }
        )
    return values


def upper_pairs(rows):
    # A common fraction is a stress control only. Every extra delivery
    # contributes 75/100 divided by two styles, two jobs and 572 starts.
    unit = F(3, 16 * 572)
    out = []
    for a, b in combinations(rows, 2):
        k = {t: a[t] for t in ("input", "grid", "exit")}
        if any(b[t] != v for t, v in k.items()):
            continue
        low = F(b["conditional"]) - F(a["conditional"])
        top = low + unit * (b["upperWithWalkers"] - a["upperWithWalkers"])
        out.append(
            {
                **k,
                "left": b["name"],
                "right": a["name"],
                "afterLower": low,
                "hypotheticalAll": top,
                "threshold": low / (low - top) if low * top < 0 else "",
                "minExtra": abs(low) // unit + 1,
                "rankEligible": False,
            }
        )
    return out


def survival():
    guard = read("bestiary/bestiary-xmm.json", "/monster/397")
    command = read("items.json", "/item/501")
    story = read(
        "adventure/adventure-veor.json",
        "/adventureData/0/data/4/entries/8/entries/5/entries/29/entries/3",
    )
    require(
        guard["name"] == "Shield Guardian"
        and guard["hp"]["average"] == 142
        and guard["dex"] == 8
        and not guard.get("save", {}).get("dex")
        and "fire" not in guard.get("resist", [])
        and command["name"] == "Command Amulet"
        and "four defense sentinels" in str(story),
        "check defender",
    )
    dist = Counter({0: 1})
    for _ in range(18):
        later = Counter()
        for k, count in dist.items():
            for face in range(1, 11):
                later[k + face] += count
        dist = later
    require(sum(dist.values()) == 10**18 and max(dist) // 2 < 142, "verify fire damage")
    lethal = F(sum(cnt for damage, cnt in dist.items() if damage >= 142), 10**18)
    return [
        {
            "hp": 142,
            "individualFailure": F(9, 10),
            "atLeast142": lethal,
            "oneDefeated": lethal * F(9, 10),
            "allFourDefeated": lethal * F(9, 10) ** 4,
            "source": run.digest([guard, command, story]),
            "rankEligible": False,
        }
    ]


def compute(folder):
    total = Counter()
    counts = defaultdict(Counter)
    activity = []
    with lzma.open(folder / TAPE) as f:
        for (_, case, required), record in zip(run.cases(), f, strict=True):
            seed, roles = json.loads(record)
            require(seed == case[0], "different seed")
            for prior, row in zip(required, roles, strict=True):
                for key, details in inspect(case, prior, row):
                    counts[key].update(details)
                    total.update(details)
                    if details["lower"] or details["falling"]:
                        activity.append(
                            {
                                "seed": seed,
                                "index": "/".join(key),
                                **{
                                    s: details[s]
                                    for s in (
                                        "lower",
                                        "falling",
                                        "walked",
                                        "rescues",
                                        "alone",
                                        "completed",
                                        "subsequentDeaths",
                                        "hours",
                                    )
                                },
                                "rankEligible": False,
                            }
                        )
    rows = [
        {
            "input": src,
            "role": role,
            "name": name,
            "grid": g,
            "exit": mode,
            **{k: v[k] for k in sorted(total)},
            "rankEligible": False,
        }
        for (src, role, name, g, mode), v in sorted(counts.items())
    ]
    return {
        "cases": rows,
        "audit": activity,
        "summary": [
            {**total, "unaidedOneFailure": unaided(1, 0), "rankEligible": False}
        ],
        "sensitivity": effect(counts),
        "limits": upper_pairs(effect(counts)),
        "guards": survival(),
    }


def meta(folder):
    return {
        "rankEligible": False,
        "input": run.stamp(),
        "code": sha(Path(__file__).read_bytes()),
        "previous": [
            sha((x.PUBLIC / "evidence.json").read_bytes())
            for x in (exit_confirm, rod_shares)
        ],
        "paths": sha((folder / TAPE).read_bytes()),
    }


def publish(source, out):
    require(
        (source / "inputs.txt").read_bytes() == encode(run.stamp())
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "verified source only",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((source / f"{j}.json").read_bytes() + b"\n")
    tables = [save(out, k, rows) for k, rows in compute(out).items()]
    (out / "evidence.json").write_bytes(encode(meta(out) | {"tables": tables}) + b"\n")


def verify(folder=PUBLIC):
    basis = json.loads((folder / "evidence.json").read_bytes())
    tables = basis.pop("tables")
    require(encode(meta(folder)) == encode(basis), "different coverage")
    for (k, values), (name, n, h) in zip(compute(folder).items(), tables, strict=True):
        require(
            name == k + ".csv"
            and n == len(values)
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{a: str(b) for a, b in t.items()} for t in values],
            "changed outcome",
        )
    return sum(t[1] for t in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
