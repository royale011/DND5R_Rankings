"""Verify work identity, real entry, extraction histories and two full rotations."""

from pathlib import Path
from collections import Counter, defaultdict
import gzip, json, sys
from time import perf_counter_ns as now
from fractions import Fraction as F
from strength.adventure.validation import digest, encode
from strength.adventure.chain_catalog import require
from gate_pool import key, accepted
from totals import load
from stage_opening import SUB


def all_rows(folder):
    signed = load(folder / "done.json")
    parts = []
    count = 0
    for i, p in enumerate(sorted(folder.glob("*.gz"), key=lambda f: int(f.stem))):
        require(int(p.stem) == count, "missing packet")
        record = json.loads(gzip.decompress(p.read_bytes()))
        rows = record["rows"]
        require(record["proof"] == digest(rows), "missing fields")
        parts.append(record["proof"])
        for q, r in rows:
            accepted(q, r)
            yield q, r
            count += 1
    require(count == signed["size"] and digest(parts) == signed["proof"], "chain")


def review(folder, jobs, dest):
    before = now()
    signed = load(folder / "done.json")
    roles = {
        **{name: {name} for name in (*SUB, "Cleric", "Wizard", "Fighter", "Ref")},
        "baselines": {"Ref", "Fighter", "Cleric", "Wizard"},
        "fighter": {"Fighter", "Fighter/Champion/XPHB", "Ref"},
        "caster": {"Cleric", "Cleric/Life Domain/XPHB", "Wizard", "Wizard/Evoker/XPHB"},
    }[signed["group"]]
    plan = [x for x in load(jobs) if x["role"] in roles]
    require(
        len(plan) == signed["size"] and len(plan) == len({key(q) for q in plan}),
        "selection",
    )
    compact = []
    scope = defaultdict(Counter)
    for (q, r), promised in zip(all_rows(folder), plan, strict=True):
        require(
            q == promised
            and r["clock"] >= r["first"]
            and all(t["due"] < t["end"] and t["awakened"] for t in r["resumed"]),
            "unconfirmed continuation",
        )
        require(
            set(r["departed"]) <= set(r["entered"])
            and (r["figures"][0] > 0) == (len(r["entered"]) == 4),
            "entry changed",
        )
        v = r["personal"]
        totals = scope[q["role"], q["ruler"], q["index"] // 286]
        weight = F(q["weight"])
        totals.update(
            {
                k: weight * w
                for k, w in dict(
                    opened=len(r["entered"]) == 4,
                    out=r["figures"][0] == 2,
                    unclear=r["figures"][0] != r["figures"][1],
                    resumed=len(r["resumed"]),
                    dead=len(r["dead"]),
                    trials=1,
                    wind=v.get("second-wind", 0),
                    extra=v.get("surge-dash", 0),
                    crit19=v.get("expanded", 0),
                    move=v.get("athlete", 0),
                    preserve=v.get("Preserve Life", 0),
                    potent=v.get("potent", 0),
                    mind=r["paid"],
                    hours=r["clock"],
                ).items()
            }
        )
        short = [
            q["index"],
            q["hero"],
            q["seed"],
            q["picks"],
            q["role"],
            q["ruler"],
            q["weight"],
        ]
        compact.append(
            [
                short,
                digest(r),
                [
                    r["figures"],
                    len(r["resumed"]),
                    len(r["dead"]),
                    r["reason"],
                    r["clock"],
                ],
                v,
            ]
        )
    require(
        len(scope) == len(roles) * 4
        and all(rec["trials"] == 286 for rec in scope.values()),
        "incomplete",
    )
    for k, v in sorted(scope.items()):
        print(
            k,
            *(
                str(v[t])
                for t in (
                    "opened",
                    "out",
                    "unclear",
                    "resumed",
                    "dead",
                    "wind",
                    "crit19",
                    "move",
                    "preserve",
                    "potent",
                )
            ),
        )
    print("validated", (now() - before) / 1e9)
    dest.write_bytes(
        gzip.compress(
            encode(dict(program=signed["program"], rows=compact, rankEligible=False)),
            mtime=0,
        )
    )


if __name__ == "__main__":
    review(*map(Path, sys.argv[1:4]))
