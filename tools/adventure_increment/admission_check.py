"""Compare the front gate before and after source admission without mixing credentials."""

from collections import Counter
from pathlib import Path
import sys, gzip, json
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from gate_pool import key
from gate_report import all_rows
from field_report import guarded
from totals import load
from stage_opening import SUB


def early(folder):
    # This exercise intentionally stopped at the error. Only explicitly
    # closed packets can diagnose it. No interrupted work is signed.
    for f in sorted(folder.glob("*.gz")):
        obj = json.loads(gzip.decompress(f.read_bytes()))
        require(digest(obj["rows"]) == obj["proof"], "bad counterexample")
        yield from obj["rows"]


def compare(root, name, tag, subjects):
    baseline = root / (tag + "-data")
    historical = {}
    old = early(baseline) if tag == "gC" else all_rows(baseline)
    for q, r in old:
        if q["role"] in subjects:
            require(key(q) not in historical, "duplicate")
            historical[key(q)] = (q, r)
    differences = Counter()
    instances = []
    transitions = Counter()
    for q, actual in all_rows(root / (name + "-data")):
        old = historical.pop(key(q), None)
        if old is None:
            continue
        original, record = old
        require(q == original and record.keys() == actual.keys(), "unbound comparison")
        changed = {k for k in actual if record[k] != actual[k]}
        differences.update(
            pairs=1,
            payment=bool("payments" in changed),
            body=bool(changed - {"payments"}),
            trial=bool("figures" in changed),
        )
        if q["role"] not in SUB[1:]:
            require(not changed - {"payments"}, "unrelated actor changed")
        transitions[tuple(record["figures"]), tuple(actual["figures"])] += 1
        if "figures" in changed and len(instances) < 3:
            instances.append(
                [
                    q["index"],
                    q["role"],
                    q["ruler"],
                    record["figures"],
                    actual["figures"],
                    digest(record),
                    digest(actual),
                ]
            )
    require(not historical and differences["pairs"], "incomplete correction test")
    return [
        name,
        tag,
        sorted(subjects),
        dict(differences),
        instances,
        [[a, b, n] for (a, b), n in sorted(transitions.items())],
    ]


def comparisons(root):
    from itertools import groupby

    summary = {}
    for k in ("gateL", "gateE"):
        total = Counter()
        for i, rows in groupby(
            all_rows(root / (k + "-data")), key=lambda t: t[0]["index"]
        ):
            batch = list(rows)
            require(len(batch) == 4, "two profiles and two rulers")
            for first, next_ in zip(batch[:2], batch[2:], strict=True):
                q, a = first
                r, b = next_
                h = q["hero"]
                require(
                    r["hero"] == h
                    and q["ruler"] == r["ruler"]
                    and all(
                        x == y if j != h else x != y
                        for j, (x, y) in enumerate(
                            zip(q["picks"], r["picks"], strict=True)
                        )
                    ),
                    "unmatched choices",
                )
                total["pairs"] += 1
                for label in (
                    "order",
                    "payments",
                    "journal",
                    "state",
                    "steps",
                    "figures",
                    "final",
                    "clock",
                ):
                    total[label] += a[label] != b[label]
        require(total["pairs"] == 1144, "incomplete role")
        summary[k] = dict(total)
    return summary


def save(root, out):
    v = load(root / "pilot-recheck.json")
    require(
        len(v) == 5 and len({s["trial"]["proof"] for s in v}) == 1, "snapshot control"
    )
    data = dict(
        missed=[
            compare(root, "gateF", "gF", {SUB[0]}),
            compare(root, "gateL", "gC", {SUB[1]}),
            compare(root, "gateE", "gC", {SUB[2]}),
            compare(root, "gateBase", "gF", {"Fighter", "Ref"}),
            compare(root, "gateBase", "gC", {"Wizard", "Cleric"}),
        ],
        oldGate=load(root / "gF-data/done.json"),
        oldClock=guarded(root, "gF"),
        earlyRetest=load(root / "gate-profile/breakdown.json"),
        pilots=v,
        profiles=comparisons(root),
        rankEligible=False,
    )
    (out / "gate-checks.json").write_bytes(encode(data))
    print([row[:4] for row in data["missed"]])


if __name__ == "__main__":
    save(*map(Path, sys.argv[1:3]))
