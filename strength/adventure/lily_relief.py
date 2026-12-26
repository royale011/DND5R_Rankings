"""How much of a change survives the first-target and response-clock checks?"""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import grid_policy as policy
from strength.adventure import lily_paths as timing
from strength.adventure import lily_timing as prior
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_race as scene
else:
    import lily_race as scene

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-wave-20261227"
PAIRS = (
    ("after", "normal"),
    ("normal", "first"),
    ("near", "close"),
    ("far", "further"),
    ("near", "far"),
    ("after", "earlierHold"),
    ("earlierHold", "hold"),
    ("hold", "holdEarly"),
    ("earlierKitchen", "kitchen"),
    ("earlierSentry", "sentry"),
    ("kitchen", "sentry"),
    ("normal", "hold"),
    ("normal", "kitchen"),
    ("normal", "sentry"),
)
EARLY = ("first", "close", "further", "holdEarly")
SAME = ("after", "earlierKitchen", "earlierSentry", "earlierHold")
REF = prior.REF


def inputs():
    prior.verify()
    timing.verify()
    return {
        "rankEligible": False,
        "prior": [
            sha((p.PUBLIC / "evidence.json").read_bytes()) for p in (prior, timing)
        ],
        "code": {
            x.name: sha(x.read_bytes())
            for x in (Path(__file__), Path(scene.__file__), HERE / "lily_delay.mjs")
        },
    }


def validate_run(mode, key, q):
    _i, _b, k = key
    if k in SAME:
        require(not any(q[x] for x in scene.EXTRA), "unearned travel")
        return
    require(
        q["absent"] == 0
        and q["atThird"] == q["lag"]
        and q["atThird"] + q["atSecond"] == q["entered"]
        and q["arrived"] == 3 * q["atThird"] + 2 * q["atSecond"],
        "absent foe counted",
    )
    separation = 15 if k in ("near", "close") else 25 if k in ("far", "further") else 20
    # Independently of the Javascript resolver: the checked walk from T3
    # via T7 costs 135/145 feet to reach the landing. Two Dashes leave
    # 15/25 feet of travel at the beginning of the last turn.
    movement = 15 if mode == "square" else 25
    policy.consistent(
        q["sprint"] == (q["entered"] if movement + separation - 5 > 30 else 0),
        "arrival action",
    )


def samples(steps, target):
    roster = data(prior.previous.study.former.old.PUBLIC / "choices.csv")
    ids = scene.sim.contact.previous.seats()
    original = prior.previous.original()
    old = {
        (t["identity"], t["variant"], int(t["wave"])): {
            k: int(t[k]) for k in prior.FIELDS
        }
        for t in data(prior.PUBLIC / "receipts.csv.gz")
        if t["arm"] == "after"
    }
    bucket = {}
    for mode in policy.MODES:
        raw = bucket[mode] = {}
        left = prior.read_trials(steps / mode, ids, scene.BOTH)
        right = prior.read_trials(target / mode, ids, scene.FOCUS)
        for (i, b), record in left.items():
            t = roster[i]
            name = t["identity"], t["variant"]
            result = right[i, b]
            require(
                record["id"] == result["id"] == [*name, t["role"]]
                and all(
                    record["totals"][k] == result["totals"][k]
                    for k in ("after", "normal", "first")
                ),
                "lost replicated condition",
            )
            for k, q in (record["totals"] | result["totals"]).items():
                main = {z: q[z] for z in prior.FIELDS}
                require(
                    set(q) == set(prior.FIELDS) | set(scene.EXTRA)
                    and all(type(n) is int and n >= 0 for n in q.values()),
                    "bad actor",
                )
                if k == "after":
                    require(main == old[*name, b], "not the old roster")
                prior.check(
                    "after" if k == "after" else "trained" if k in EARLY else "inspect",
                    main,
                    original[*name, b, "ask"],
                )
                raw[i, b, k] = q
    seen = (
        "n",
        "entered",
        "pre",
        "attempts",
        "wind",
        "wound",
        "injury",
        "lag",
        "atSecond",
        "atThird",
    )
    left, right = bucket.values()
    for key, q in left.items():
        require(all(q[k] == right[key][k] for k in seen), "other scene")
    return roster, ids, bucket, policy.choose(bucket, validate_run)


def combine(roster, ids, runs):
    scores = {}
    for (i, b, k), q in runs.items():
        t = roster[i]
        key = t["identity"], t["variant"]
        scores[*key, b, k] = Counter(q)
        scores.setdefault((*key, 0, k), Counter()).update(q)
    rows = []
    for (name, v, w, k), q in sorted(scores.items()):
        ref = scores[*REF, w, k]
        t = dict(identity=name, variant=v, wave=w, tactic=k, **q, rankEligible=False)
        for p in ("equal", "lost"):
            t[p + "Diff"] = F(q[p] - ref[p], 48 * q["n"])
            t[p + "ShrineLow"], t[p + "ShrineHigh"] = prior.fourth(q, ref, p)
        rows.append(t)
    return rows, scores


def tables(steps, selection):
    m = inputs()
    roster, ids, bucket, decision = samples(steps, selection)
    m.update(decision)
    totals = []
    shifts = []
    ordering = []
    hist = data(prior.PUBLIC / "history.csv")
    require(len(hist) == 2277, "lost history")
    heroes = {
        (roster[i]["identity"], roster[i]["variant"]): roster[i]["role"]
        for i in ids
        if roster[i]["identity"] != "Ref"
    }
    require(len(heroes) == 29, "wrong scope")
    for mode in policy.MODES:
        rows, measure = combine(roster, ids, bucket[mode])
        totals.extend(dict(mode=mode, **z) for z in rows)
        for a, b in PAIRS:
            for p in ("equal", "lost"):
                name = f"5/arrival/{mode}/{a}/{b}/{p}"
                tags = Counter()
                for h, role in heroes.items():
                    cases = []
                    for w in (0, 1, 2):
                        slots = [measure[*t, w, k] for t in (h, REF) for k in (a, b)]
                        values = [F(z[p], 48 * z["n"]) for z in slots]
                        val = ledger.flow(
                            name, *h, role, p, "Ref", values, lambda z: (z, z)
                        )
                        val["crossed"] = (values[0] - values[2]) * (
                            values[1] - values[3]
                        ) < 0
                        for col in (
                            "dead",
                            "escape",
                            "fallen",
                            "onlyEarly",
                            "pre",
                            "safeFour",
                            "hpLost",
                            "active",
                            "afterEscape",
                            "earliest",
                        ):
                            val[col + "Shift"] = slots[1][col] - slots[0][col]
                            val[col + "RefShift"] = slots[3][col] - slots[2][col]
                        cases.append(val)
                    val = cases[0]
                    val["firstWave"] = cases[1]["known"]
                    val["secondWave"] = cases[2]["known"]
                    val["bothCrossed"] = all(t["crossed"] for t in cases)
                    shifts.append(val)
                    tags[val["known"]] += 1
                hist.append(
                    dict(
                        scope=name, n=len(heroes), **{t: tags[t] for t in ledger.LABELS}
                    )
                )
                n, crossed, both = prior.previous.study.order(
                    measure, list(heroes), p, a, b
                )
                ordering.append(
                    {
                        "mode": mode,
                        "before": a,
                        "after": b,
                        "policy": p,
                        "pairs": n,
                        "crossed": crossed,
                        "both": both,
                        "rankEligible": False,
                    }
                )
    return m, {"panel": totals, "changes": shifts, "order": ordering, "history": hist}


SIZES = {
    "panel.csv.gz": 2520,
    "changes.csv.gz": 1624,
    "order.csv": 56,
    "history.csv": 2333,
}


def publish(steps, selection, out):
    require(
        not out.exists()
        and steps.resolve() != selection.resolve()
        and all(
            not x.resolve().is_relative_to(ROOT.resolve())
            for x in (steps, selection, out)
        ),
        "use independent work directories",
    )
    meta, groups = tables(steps, selection)
    out.mkdir()
    meta["tables"] = [
        save(out, k, v, compress=k in ("panel", "changes")) for k, v in groups.items()
    ]
    require({f: n for f, n, h in meta["tables"]} == SIZES, "unexpected panel")
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["primary"], SIZES)


def verify():
    meta = json.loads((PUBLIC / "evidence.json").read_bytes())
    keys = meta.pop("tables")
    verdict = meta.pop("primary")
    faults = meta.pop("quarantined")
    require(
        verdict == ("alternating" if faults else "square")
        and set(faults) <= {"square"}
        and meta == inputs(),
        "unverified report",
    )
    require(len(keys) == 4 and {k: n for k, n, h in keys} == SIZES, "missing output")
    for k, n, h in keys:
        require(
            n == len(data(PUBLIC / k)) and sha((PUBLIC / k).read_bytes()) == h,
            "table changed",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, steps, selection, out = map(Path, sys.argv[1:7])
        n = int(sys.argv[7])
        scene.run(people, volume, doses, steps, n)
        scene.run(people, volume, doses, selection, max(1, n - 1), focus=True)
        publish(steps, selection, out)
