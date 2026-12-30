"""Targeted revision of the archived level 13 care comparison. No live rating writes."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import linked13
import rotate13 as driver
import support13
from linked13 import LIFE
from power_grants import check
from support_check import events, observation, read, table
from support_report import profile_trace
from support_trial import Recorder, instrument, sha

from strength.adventure import light_patrol
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT

D = ROOT / "docs/work-notes/life-20261230"
LEGACY = "8059812b21e21efbe53ed0ffaf7347c23239b9e7f5f573a2f7dfdbd9665064af"
CONTROL = {(375, "square"), (537, "alternating")}


def prepare(source, root, folder):
    manifest = read(folder / "binding.json")
    cfg = manifest["control"]
    require(
        manifest["seal"] == digest(cfg) == read(D / "triage.json")["inputs"][-1]
        and cfg["arm"] == "care"
        and cfg["extra"] == support13.bind()
        and driver.inputs_seal(source) == cfg["previous"]
        and cfg["files"]["support13.py"] == LEGACY,
        "not the signed comparison",
    )
    for name, mod in [
        ("linked13.py", linked13),
        ("support_trial.py", sys.modules[Recorder.__module__]),
    ]:
        require(sha(Path(mod.__file__)) == cfg["files"][name], "other roster")
    full = linked13.roster(source, root)
    require(
        digest(full[-1]) == digest(manifest["meta"]) == cfg["cards"], "party mismatch"
    )
    return full, manifest["seal"]


def play(pack, days, seal, allocator):
    env, choices, partners, paths, cases, _ = pack
    record = Recorder()
    changes = [
        (
            "events.clear()",
            "_begin(identity,slot)\n                        events.clear()",
        ),
        (
            "for card, weight, bag in choices[name]:",
            "for card, weight, bag in _choices[name]:",
        ),
        ('for task in ("station", "colossus"):', 'for task in ("station",):'),
    ]
    with (
        light_patrol.lean(env) as board,
        record.observe(),
        patch.object(support13, "shares", allocator),
    ):
        go = instrument(
            driver.play,
            changes,
            _choices=partners,
            _begin=record.begin,
            admitted=lambda journal: support13.support(record.keep, journal),
        )
        for j in days:
            record.slots.clear()
            result = go(board, choices, paths, cases[j], (LIFE,), "cleric", seal)[0]
            record.tracking = False
            require(len(result) == len(record.slots) == 16, "incomplete replay")
            for r, (key, slot, log) in zip(result, record.slots, strict=True):
                require(
                    tuple(r[:5]) == key and slot == cases[j][1].index(0),
                    "wrong assignment",
                )
                yield (j, r[3], r[1]), json.loads(encode([r, log]))


def room(costs):
    left = 65 - sum(x[4] for x in costs)
    capacity = 0
    for _, hp, new, maximum, amount, distance in costs:
        require(
            0 <= hp < new == hp + amount <= maximum // 2 and 0 <= distance <= 30,
            "patient",
        )
        capacity += maximum // 2 - new
    require(left >= 0, "pool")
    return min(left, capacity)


def sweep(folder, signed):
    scan = Counter()
    missed = {}
    for j in range(572):
        f = read_batch(folder, j)
        require(f["proof"] == signed[2][j] == digest(f["batch"]), "changed evidence")
        i, world, rows, tracks = f["batch"]
        require(
            i == j and world == signed[0]["world"][j] and len(rows) == 68, "other case"
        )
        for row, track in zip(rows, tracks, strict=True):
            scan["routes"] += 1
            for seq, e in enumerate(track):
                if e[1] != "preserve":
                    continue
                require(e[2] == signed[0]["opening"][j][1] and row[0] == LIFE, "caster")
                scan["casts"] += 1
                left = room(e[5])
                if left:
                    require(row[4] == "station", "extend scope before using")
                    missed.setdefault((j, row[3], row[1]), []).append((seq, left))
                    scan["recoverable"] += 1
    return scan, missed


def read_batch(folder, j):
    return json.loads(gzip.decompress((folder / f"{j}.gz").read_bytes()))


def measure(row, log, j, meta):
    role, i, w, grid, task, _, result, _, payments = row
    _, slot, picks = meta["opening"][j]
    crew = list(picks)
    crew[slot] = meta["byRole"][role][i]
    check(role, slot, payments, profile=i, share=w)
    z = observation(result)
    z.update(events(log, role, slot, crew, True))
    z.update(
        heroSafe=int(bool(z.pop("pass") & (1 << slot))),
        heroDead=int(bool(z.pop("loss") & (1 << slot))),
    )
    z["allySafe"] = z["safe"] - z["heroSafe"]
    z["allyDead"] = z["dead"] - z["heroDead"]
    z["deliveredRisk"] = z["delivered"] * int(z["atRisk"])
    for factor in ("atRisk", "allyDown", "heroDown"):
        z["earnedWhen" + factor] = z["earned12"] * int(z[factor])
    return z


def onset(log, seq):
    # The HP and rescue callbacks precede the payment summary of this action.
    phase, _, who, _, _, targets, _ = log[seq]
    local = []
    for person, initial, new, *_ in targets:
        if initial:
            continue
        if person in range(4):
            local.append([phase, "up", person, new])
        local.append([phase, "rescue", who, person, "preserve", new])
    i = seq - len(local)
    require(local and i >= 0 and log[i:seq] == local, "unwitnessed revival")
    return i


def respect(old, new, amount):
    require(
        old[:5] == new[:5] and old[1] == "preserve" and old[6:] == new[6:],
        "owner or cost",
    )
    require(amount == room(old[5]) > 0 and not room(new[5]), "unused treatment")
    for a, b in zip(old[5], new[5], strict=True):
        room_before = a[3] // 2 - a[2]
        grant = min(room_before, amount)
        require(
            a[:2] == b[:2] and a[3] == b[3] and a[5:] == b[5:] and b[4] == a[4] + grant,
            "order or prior award",
        )
        amount -= grant
    require(amount == 0, "missing HP")


def revise(source, root, folder, work):
    work.mkdir()
    signed = table(folder)
    scan, missed = sweep(folder, signed)
    pack, seal = prepare(source, root, folder)
    days = sorted({j for j, _, _ in missed} | {j for j, _ in CONTROL})
    original = dict(play(pack, days, seal, support13.initial_shares))
    require(len(original) == len(days) * 16, "original coverage")
    for j in days:
        base = profile_trace(folder, j)
        for (name, grid, task), i in base:
            if name == LIFE and task == "station":
                require(
                    digest(base[(name, grid, task), i]) == digest(original[j, grid, i]),
                    "cannot reproduce source",
                )
    proof = dict(
        version=sha(Path(support13.__file__)),
        original=seal,
        program=sha(Path(__file__)),
    )
    key = digest(proof)
    seen = set()
    records = []
    counts = Counter()
    examples = []
    for point, pair in play(pack, days, key, support13.shares):
        j, mode, i = point
        row, y = pair
        prior, x = original[point]
        require(
            row[:5] == prior[:5] and row[5] != prior[5] and point not in seen,
            "unexpected arm",
        )
        seen.add(point)
        counts["paired"] += 1
        if point[:2] in CONTROL:
            counts["unchangedControl"] += 1
        require(
            not any(room(e[5]) for e in y if e[1] == "preserve"), "unused in replay"
        )
        changed = row[6:] != prior[6:] or x != y
        require(changed == (point in missed), "dependency breach")
        if not changed:
            continue
        seq, left = missed[point][0]
        start = onset(x, seq)
        require(
            start == onset(y, seq) and x[:start] == y[:start], "pre-action divergence"
        )
        respect(x[seq], y[seq], left)
        old = measure(prior, x, j, pack[-1])
        new = measure(row, y, j, pack[-1])
        k = Counter({f: new[f] - old[f] for f in set(old) | set(new)})
        delta = {f: n for f, n in sorted(k.items()) if n}
        credit = row[2]
        counts["history"] += 1
        counts["outcome"] += int(row[6] != prior[6])
        counts["journal"] += int(row[8] != prior[8])
        counts["inventory"] += int(old["slots"] != new["slots"])
        counts["standing"] += int(
            any(old[f] != new[f] for f in ("safe", "open", "dead"))
        )
        counts["delivery"] += int(old["delivered"] != new["delivered"])
        records.append(
            dict(
                point=point,
                weight=credit,
                seq=seq,
                first=next(k for k in range(start, seq + 1) if x[k] != y[k]),
                old=x[seq],
                new=y[seq],
                before=digest(original[point]),
                after=digest(pair),
                delta=delta,
            )
        )
        if i == min(b for a, g, b in missed if a == j and g == mode):
            examples.append([j, mode, i, prior[6:], x, row[6:], y])
        with (work / f"{j}-{mode}-{i}.gz").open("xb") as out:
            out.write(gzip.compress(encode(pair), mtime=0))
    require(set(original) == seen and len(records) == len(missed), "unverified case")
    evidence = dict(
        eligible=False,
        source=proof,
        seal=key,
        scan=scan,
        totals=counts,
        days=days,
        records=records,
    )
    (work / "revision.json").write_bytes(encode(evidence))
    (work / "examples.json").write_bytes(
        encode(dict(eligible=False, basis=digest(evidence), examples=examples))
    )
    print(scan, counts, days, digest(evidence))


if __name__ == "__main__":
    revise(*(Path(k) for k in sys.argv[1:]))
