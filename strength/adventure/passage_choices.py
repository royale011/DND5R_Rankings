"""Lock each team's objective and schedule before facing 64 further openings."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import passage_evidence as bank
from . import passage_timing as timing
from . import passage_trials as run
from .decision_trials import table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/choices-20261215"
FIRST = (28271331, 29754191)
AIMS = ("physical", "verified", "triple", "safe")
LABELS = ("now", "one", "two", *AIMS)


def inputs():
    for start in FIRST:
        for seed in range(start, start + 32):
            for sample in run.trials.requests():
                if sample["seed"] != run.trials.STARTS["original"][0]:
                    break
                yield {**sample, "seed": seed, "cohort": "test"}


def study():
    # Derive the plans only from the earlier validation rows, without
    # consulting the 32 exploratory replications or either final block.
    data = defaultdict(Counter)
    with (timing.PUBLIC / "cases.csv").open(encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            if r["cohort"] != "validation":
                continue
            k = (r["layout"], r["care"], r["seat"], int(r["waitRounds"]))
            data[k].update({a: float(r[a]) for a in AIMS})
            data[k]["n"] += 1
    require(
        len(data) == 24 and all(row["n"] == 64 for row in data.values()),
        "wrong training size",
    )
    plans = {}
    for k in sorted({a[:3] for a in data}):
        plans[k] = [
            0,
            1,
            2,
            *[max(range(3), key=lambda n: data[*k, n][goal]) for goal in AIMS],
        ]
    return plans


def files():
    src = timing.files()
    key = b"const result = [1,2].map"
    require(src["timing.mjs"].count(key) == 1, "new timing programme")
    src["timing.mjs"] = src["timing.mjs"].replace(key, b"const result = [0,1,2].map")
    return src


def contract():
    jobs = list(inputs())
    seeds = {q["seed"] for q in jobs}
    require(
        len(jobs) == len({digest(q) for q in jobs}) == 512
        and len(seeds) == 64
        and not seeds.intersection(
            q["seed"] for q in [*run.trials.requests(), *timing.paired.inputs()]
        ),
        "not held out",
    )
    return {
        "rankEligible": False,
        "policies": list(LABELS),
        "bySeat": [[*k, *v] for k, v in study().items()],
        "training": sha((timing.PUBLIC / "cases.csv").read_bytes()),
        "schedule": digest(jobs),
        "parent": timing.contract(),
        "files": {k: sha(b) for k, b in files().items()},
    }


def validate(q, x):
    require(
        x["input"] == q
        and x["edition"] == bank.version(q, "with")
        and x["rankEligible"] is False
        and len(x["result"]) == 3,
        "wrong frozen team",
    )
    return digest(x)


def register(work, workers):
    timing.execute(work, workers, contract(), files(), list(inputs()), validate)


def raw(root):
    seals = json.loads((root / "complete.json").read_bytes())
    require(
        seals["header"] == digest(contract())
        and (root / "run.json").read_bytes() == encode(contract())
        and all((root / n).read_bytes() == b for n, b in files().items()),
        "plans changed during test",
    )
    for v in bank.VERSIONS.values():
        verify_bundle(root / "bases/workshop_exit" / v["with"], v["with"])
    for q, pin in zip(inputs(), seals["runs"], strict=True):
        item = run.trials.previous.load(root / (digest(q) + ".json.gz"))
        require(validate(q, item) == pin, "changed test")
        yield item


def restore(where):
    read = bank.reader(where)
    for q, line in zip(
        inputs(), (where / "index.jsonl").read_bytes().splitlines(), strict=True
    ):
        token, paths = json.loads(line)
        require(token == digest(q), "changed draw order")
        result = [
            {
                "main": read(i),
                "probe": None if j is None else read(j),
                "wait": None if k is None else read(k),
            }
            for i, j, k in paths
        ]
        yield {
            "input": q,
            "result": result,
            "rankEligible": False,
            "edition": bank.version(q, "with"),
        }


def render(items):
    plans = study()
    bank0 = bank.Writer()
    cases = [["seed", "layout", "care", "seat", "waitRounds", *timing.METRICS]]
    data = {}
    seals = []
    for q, item in zip(inputs(), items, strict=True):
        seals.append(validate(q, item))
        paths = []
        for n, entry in enumerate(item["result"]):
            paths.append(
                [
                    bank0.save(entry[k]) if entry[k] else None
                    for k in ("main", "probe", "wait")
                ]
            )
            a = timing.check(q, n, **entry)
            key = (
                q["seed"],
                q["layout"],
                q["plan"],
                "Ref" if q["control"] else "Cleric",
                n,
            )
            data[key] = dict(zip(timing.METRICS, a, strict=True))
            cases.append([*key, *a])
        bank0.index.append(encode([digest(q), paths]))
    fields = (
        "verified",
        "physical",
        "triple",
        "crossed",
        "safe",
        "deaths",
        "payments",
        "survivalLow",
        "survivalHigh",
    )
    out = [
        [
            "block",
            "layout",
            "care",
            "rule",
            "clericWait",
            "refWait",
            "seeds",
            *[name + "_" + k for name in ("Cleric", "Ref") for k in fields],
            "verifiedNet",
            "physicalNet",
            "wins",
            "ties",
            "losses",
        ]
    ]
    for start in FIRST:
        for layout in run.trials.LAYOUTS:
            for policy in run.trials.PLANS:
                for i, label in enumerate(LABELS):
                    waits = []
                    values = []
                    for seat in ("Cleric", "Ref"):
                        delay = plans[layout, policy, seat][i]
                        waits.append(delay)
                        values.append(
                            [
                                data[seed, layout, policy, seat, delay]
                                for seed in range(start, start + 32)
                            ]
                        )
                    differences = [
                        a["verified"] - b["verified"]
                        for a, b in zip(*values, strict=True)
                    ]
                    other = [
                        a["physical"] - b["physical"]
                        for a, b in zip(*values, strict=True)
                    ]
                    out.append(
                        [
                            start,
                            layout,
                            policy,
                            label,
                            *waits,
                            32,
                            *[
                                float(sum(x[k] for x in section) / 32)
                                for section in values
                                for k in fields
                            ],
                            sum(differences) / 32,
                            sum(other) / 32,
                            sum(z > 0 for z in differences),
                            differences.count(0),
                            sum(z < 0 for z in differences),
                        ]
                    )
    report = {
        **bank0.files(),
        "inputs.json": encode(contract()),
        "cases.csv": table(cases),
        "plans.csv": table(out),
    }
    report["summary.json"] = encode(
        {
            "rankEligible": False,
            "receipts": digest(seals),
            "rosterPairs": len(data) // 2,
            "sources": {
                n: sha((HERE / n).read_bytes())
                for n in (
                    "passage_choices.py",
                    "passage_timing.py",
                    "passage_score.py",
                    "passage_audit.py",
                )
            },
            "files": {n: sha(b) for n, b in report.items()},
        }
    )
    return report


def verify(where=PUBLIC):
    data = render(restore(where))
    require(
        set(data) == {p.name for p in where.iterdir()}
        and all((where / n).read_bytes() == b for n, b in data.items()),
        "different choices",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--run", type=Path)
    parser.add_argument("--generate", nargs=2, type=Path, metavar=("RAW", "REPORT"))
    args = parser.parse_args()
    if args.run:
        register(args.run.resolve(), args.workers)
    elif args.generate:
        work, report = args.generate
        require(
            not report.exists() and not report.resolve().is_relative_to(ROOT),
            "fresh directory required",
        )
        files0 = render(raw(work))
        for n, v in files0.items():
            write(report / n, v)
        print(json.loads(files0["summary.json"])["rosterPairs"])
    else:
        print(verify()["rosterPairs"])
