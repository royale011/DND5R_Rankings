"""Separate task uncertainty within a panel from differences between fresh openings."""

import argparse
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from . import attempt_blocks as trial
from . import attempt_hall as hall
from . import attempt_score as scoring
from . import grid_policy as grid
from . import joined_archive as store
from . import joined_report as parent
from .corridor_report import csv
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import encode

PUBLIC = parent.PUBLIC.parent / "attempt-panels-20261215"


def analyze(q, r):
    result, other = hall.outcome(q, r)
    summary = parent.observe(q, r)
    require(
        result.extended == (summary["low"], summary["high"])
        and result.survival == (25 * summary["secure"], 25 * summary["alive"]),
        "different outcome",
    )
    return result, {
        "grid": q["mode"],
        "seed": q["seed"],
        "choice": q["variant"],
        "ref": int(q["control"]),
        "state": result.state,
        "low": result.attempt[0],
        "high": result.attempt[1],
        "longHigh": result.extended[1],
        "secure": summary["secure"],
        "alive": summary["alive"],
        "outOfRoom": other,
        "freed": summary["unbound"],
        "cleared": summary["cleared"],
        "delivered": summary["item"],
        "time": r["now"],
        "cost": summary["prepaid"],
        "tape": r["tape"],
    }


def render(versions, records, counts=None):
    prior = json.loads((parent.PUBLIC / "versions.json").read_bytes())
    require(versions == prior[2], "new equipment, spells or controller")
    old = {q["seed"] for q in store.schedule()}
    lookup = {tuple(fields): stamp for *fields, stamp in versions}
    require(len(lookup) == 4, "incomplete conditions")
    fresh = counts is None
    counts = {m: Counter() for m in grid.MODES} if fresh else counts
    batches = {m: {} for m in grid.MODES}

    def recheck():
        for q, row in zip(trial.schedule(), records, strict=True):
            mode = q["mode"]
            key = q["seed"], q["control"], q["variant"]
            require(key[0] not in old and key not in batches[mode], "reused opening")
            store.validate(q, row, lookup[trial.prep.engine.base.parent.key(q)])
            r = row["observation"]
            if fresh:
                for *dims, hits in parent.geometry(mode, r):
                    counts[mode][tuple(dims)] += hits
            batches[mode][key] = (q, r)
            yield row

    data = store.pack(versions, recheck())
    data["design.json"] = encode(trial.label())

    def check(mode, k, case):
        if k is None:
            for (x, y, z, feet), total in counts[mode].items():
                grid.consistent(
                    total > 0 and parent.combat.span(mode, [x, y, z]) == feet,
                    "unverified range",
                )
            require(
                sum(counts[mode].values())
                == sum(
                    r["geometry"].get("ranges", 0) for q, r in batches[mode].values()
                ),
                "partial geometry",
            )
        else:
            q, r = case
            parent.audit.inspect(mode, k, {**r, "request": q})

    selected = grid.choose({m: {**v, None: None} for m, v in batches.items()}, check)
    cases = []
    table = []
    contrasts = []
    for m, group in batches.items():
        if m in selected["quarantined"]:
            continue
        totals = defaultdict(Counter)
        for panel, start in enumerate(trial.STARTS, 1):
            for seed in range(start, start + trial.COUNT):
                for arm in trial.ARMS:
                    pairs = [
                        analyze(*group[seed, control, arm]) for control in (False, True)
                    ]
                    subject, reference = pairs
                    for _, fields in pairs:
                        cases.append(dict(panel=panel, **fields))
                    net = scoring.pair(subject[0], reference[0])
                    a, b = net["attempt"]
                    x, y = net["extended"]
                    c, d = net["survival"]
                    contrasts.append(
                        {
                            "grid": m,
                            "panel": panel,
                            "seed": seed,
                            "choice": arm,
                            "low": a,
                            "high": b,
                            "longLow": x,
                            "longHigh": y,
                            "lifeLow": c,
                            "lifeHigh": d,
                        }
                    )
                    for key in ((panel, arm), ("all", arm)):
                        totals[key].update(
                            n=1,
                            open=a != b,
                            low=a,
                            high=b,
                            longLow=x,
                            longHigh=y,
                            lifeLow=c,
                            lifeHigh=d,
                            clears=subject[1]["cleared"],
                            refClears=reference[1]["cleared"],
                            delivered=subject[1]["delivered"],
                            refDelivered=reference[1]["delivered"],
                        )
        for (panel, arm), v in totals.items():
            table.append(
                dict(
                    grid=m,
                    panel=panel,
                    choice=arm,
                    **{k: x / v["n"] if isinstance(x, F) else x for k, x in v.items()}
                )
            )
    data["ranges.json"] = encode(
        {m: [[*k, v] for k, v in sorted(vals.items())] for m, vals in counts.items()}
    )
    data.update(
        {"cases.csv": csv(cases), "pairs.csv": csv(contrasts), "blocks.csv": csv(table)}
    )
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "grid": selected,
            "runs": len(cases),
            "openings": len(old),
            "newSeeds": len(trial.STARTS) * trial.COUNT,
            "programs": {
                n: sha((HERE / n).read_bytes())
                for n in (
                    "attempt_score.py",
                    "attempt_stability.py",
                    "attempt_hall.py",
                    "joined_audit.py",
                    "joined_report.py",
                    "joined_archive.py",
                    "grid_policy.py",
                    "passage_targets.json",
                )
            },
            "files": {n: sha(b) for n, b in data.items()},
        }
    )
    return data


def verify(path=PUBLIC):
    counts = {
        m: {tuple(row[:-1]): row[-1] for row in rows}
        for m, rows in json.loads((path / "ranges.json").read_bytes()).items()
    }
    expected = render(*store.restore(path), counts)
    require(
        {f.name for f in path.iterdir()} == set(expected)
        and all((path / k).read_bytes() == v for k, v in expected.items()),
        "changed independent panels",
    )
    return json.loads(expected["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        src, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "use an external folder",
        )
        result = render(*store.bindings(src, trial))
        for k, v in result.items():
            write(out / k, v)
        meta = json.loads(result["summary.json"])
    else:
        meta = verify()
    print(meta["grid"], meta["newSeeds"], meta["runs"])
