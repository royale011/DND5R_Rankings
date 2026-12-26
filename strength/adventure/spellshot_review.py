"""Audit the same actors through the first siege exit. Do not credit inventory as success."""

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
    from . import companion_report as before
    from . import spellshot_repeats as run
else:
    import companion_report as before
    import spellshot_repeats as run

PUBLIC = ROOT / "docs/work-notes/spellshot-20261226"
TAPE = "payments.jsonl.xz"
STEPS = (1, 2, 4, 8)


def payments(entry, start, end, fees):
    require(
        entry[3] == start
        and len(start) == len(end) == 4
        and all(
            type(t) is int and 0 <= t <= x
            for group in (start, end)
            for t, x in zip(group, (4, 3, 2, 0), strict=True)
        ),
        "unpaid resources",
    )
    signed = Counter()
    for spell, rank in fees:
        require(
            (spell == "Magic Missile" and rank in (1, 2, 3))
            or (spell == "Counterspell" and rank == 3),
            "unidentified spell",
        )
        signed["debited" + str(rank)] += 1
        signed["counter" if spell == "Counterspell" else "missile"] += 1
    for j, (x, y) in enumerate(zip(start, end, strict=True), 1):
        require(x - y == signed["debited" + str(j)], "incorrect payment")
        signed["arrival" + str(j)] = x
        signed["left" + str(j)] = y
    return signed


def joined(folder, proof):
    counts = defaultdict(Counter)
    with lzma.open(proof / before.TAPE) as earlier, lzma.open(folder / TAPE) as tape:
        next(earlier)
        for j, (seed, layout, _trio) in enumerate(run.active.pilot.draws()):
            number, slot, _crew, _policies, fort = json.loads(next(earlier))
            tag, who, samples = json.loads(next(tape))
            require(
                number == tag == seed
                and slot == who == layout.index(0)
                and len(samples) == run.N,
                "wrong roster",
            )
            original = dict(fort)
            for n, (rep, versions, quality) in enumerate(samples):
                require(
                    n == rep and tuple(name for name, _ in versions) == run.PLANS,
                    "bad repetition",
                )
                paired = {
                    g
                    for g in before.prior.GRIDS
                    if all(
                        any(grid == g for (grid, *_), _ in rows) for _, rows in versions
                    )
                }
                require(
                    {g for g, _, _ in quality} == paired
                    and len(quality) == len(paired)
                    and all(m > 0 and len(p) == 64 for _, m, p in quality),
                    "unpaired roll",
                )
                for policy, rows in versions:
                    results = {rec[0]: (rec, charges) for rec, charges in rows}
                    require(len(results) == len(rows), "two entries")
                    for k, (g, arrival, _cost, raw) in enumerate(original[policy]):
                        if arrival:
                            current, (start, finish, record, _tick, _end) = results.pop(
                                g
                            )
                            require(
                                current[1] == arrival
                                and current[-1][0] == raw[0]
                                and (rep or current == original[policy][k]),
                                "changed road",
                            )
                            usage = payments(arrival, start, finish, record)
                            reference = current[-1]
                        else:
                            usage = Counter()
                            reference = raw
                        outcome = before.day.assess(*reference[:2], slot)
                        if reference[1] is not None:
                            before.day.contact(reference, outcome, "respond")
                        require(
                            outcome["arrived"] == bool(arrival), "unregistered visit"
                        )
                        joint = all(
                            row and row[2] and row[1] > 0
                            for row in (original[t][k][1] for t in run.PLANS)
                        )
                        for m in STEPS:
                            if n >= m:
                                continue
                            for b in ("all", "ab"[j // 286]):
                                t = counts[g, b, policy, m]
                                t.update(
                                    trials=1,
                                    delivery=outcome["finish"],
                                    first=outcome["first"],
                                    arrived=outcome["arrived"],
                                    common=int(joint),
                                    safe=outcome["saved"],
                                    dead=outcome["dead"],
                                    pending=outcome["open"],
                                )
                                if joint:
                                    t.update(usage)
                    require(not results, "unsolicited encounter")
        require(not tape.read(1) and not earlier.read(1), "extra rows")
    output = []
    snapshots = {
        (r["grid"], r["batch"], r["policy"]): r
        for r in data(proof / "continuations.csv")
    }
    for (g, b, p, n), t in sorted(counts.items()):
        ref = snapshots[g, b, p]
        require(
            t["trials"] == n * int(ref["n"])
            and t["first"] == int(ref["first"]) * n
            and (n > 1 or t["delivery"] == int(ref["finish"]))
            and t["common"] == n * int(snapshots[g, b, "guided"]["both"])
            and t["arrived"] == n * int(ref["arrived"])
            and t["pending"] + t["dead"] + t["safe"] == 4 * t["trials"],
            "different comparison",
        )
        fields = {
            name + str(k): t[name + str(k)]
            for name in ("arrival", "debited", "left")
            for k in (1, 2, 3)
        }
        require(
            sum(fields["arrival" + str(k)] for k in (1, 2, 3))
            == n
            * int(
                snapshots[g, b, "guided"]["leftHere" if p == "guided" else "leftPrior"]
            ),
            "wrong hand",
        )
        output.append(
            dict(
                grid=g,
                batch=b,
                policy=p,
                repeat=n,
                n=int(ref["n"]),
                trials=t["trials"],
                first=t["first"],
                arrived=t["arrived"],
                common=t["common"],
                finish=t["delivery"],
                safe=t["safe"],
                dead=t["dead"],
                pending=t["pending"],
                **fields,
                counter=t["counter"],
                missile=t["missile"],
                rankEligible=False,
            )
        )
    return output


def meta(folder, proof):
    return {
        "rankEligible": False,
        "versions": run.signature(),
        "validator": sha(Path(__file__).read_bytes()),
        "tape": sha((folder / TAPE).read_bytes()),
        "before": sha((proof / "evidence.json").read_bytes()),
    }


def publish(src, proof, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and json.loads((src / "inputs.txt").read_bytes()) == run.signature(),
        "version or directory",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    table = joined(out, proof)
    (out / "evidence.json").write_bytes(
        encode(meta(out, proof) | {"table": save(out, "slots", table)}) + b"\n"
    )


def verify(folder=PUBLIC, proof=before.PUBLIC):
    state = json.loads((folder / "evidence.json").read_bytes())
    table = joined(folder, proof)
    require(
        state
        == meta(folder, proof)
        | {"table": ["slots.csv", len(table), sha((folder / "slots.csv").read_bytes())]}
        and data(folder / "slots.csv")
        == [{k: str(v) for k, v in row.items()} for row in table],
        "modified charges",
    )
    return len(table)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        publish(*args)
    else:
        print(verify(*args))
