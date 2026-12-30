"""Audit and compare predeclared shore parties, never mixing alternate endings."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import backup_audit as audit
from . import backup_pairs as pair
from . import backup_score as score
from . import backup_trials as trial
from . import contest_report as archive
from . import draw_cove_report as draws
from . import grid_policy as grid
from .corridor_report import csv
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = trial.prior.PUBLIC.parent / "backup-20261215"
CHECKS = (
    "attempt_resolution.py",
    "backup_report.py",
    "backup_score.py",
    "backup_audit.py",
    "backup_battle.py",
    "backup_pairs.py",
    "attempt_coast.py",
    "contest_audit.py",
    "split_audit.py",
    "grid_policy.py",
    "grid_audit.py",
    "passage_targets.json",
)
PATCHES = {
    "contest_rounds.mjs",
    "contest_day.mjs",
    "split_return.mjs",
    "cove_eye.mjs",
    "storm_cove.mjs",
    "contest_observer.mjs",
    "backup_order.mjs",
}


def label(mode, ref):
    return f"{mode}-{int(ref)}"


def read(path):
    plan = json.loads((path / "plan.json").read_bytes())
    version, producers = json.loads((path / "completed.json").read_bytes())
    require(
        plan == trial.protocol(False) and version == digest(plan),
        "different rescue plan",
    )
    groups = []
    series = {}
    for (mode, ref, source, native, jobs), (m, c, program, pins) in zip(
        trial.groups(), producers, strict=True
    ):
        require((mode, ref) == (m, c), "changed producer")
        for v in (program, native):
            verify_bundle(path / v, v)
        manifest = json.loads((path / program / "manifest.json").read_bytes())
        rows = []
        for i, pin in zip(range(0, len(jobs), 64), pins, strict=True):
            a, b, vals = json.loads((path / f"{program}-{i}.json").read_bytes())
            require(
                digest(jobs[i : i + 64]) == a
                and digest(vals) == pin == b
                and len(vals) == len(jobs[i : i + 64]),
                "changed receipts",
            )
            rows.extend(vals)
        groups.append([program, manifest, digest(rows)])
        series[label(mode, ref)] = rows
    return {"plan": plan, "groups": groups}, series


def prepare(index, series):
    require(
        index["plan"] == trial.protocol(False)
        and set(series) == {label(m, c) for m in grid.MODES for c in (False, True)},
        "incomplete experiment",
    )
    parents = json.loads((trial.prior.PUBLIC / "inputs.json").read_bytes())
    batches = {m: {} for m in grid.MODES}
    for (mode, ref, source, native, jobs), p, (program, manifest, stamp) in zip(
        trial.groups(), parents["groups"], index["groups"], strict=True
    ):
        prior = {**p[6], **p[-1]}
        require(
            digest(prior) == source
            and set(manifest) == set(prior) | {"backup_order.mjs"}
            and {n for n, v in manifest.items() if prior.get(n) != v} == PATCHES
            and manifest["backup_order.mjs"]
            == sha((HERE / "backup_order.mjs").read_bytes())
            and digest(manifest) == program
            and p[3] == native,
            "unrelated rule change",
        )
        rows = series[label(mode, ref)]
        require(digest(rows) == stamp, "changed episode")
        for q, r in zip(jobs, rows, strict=True):
            key = (*pair.coordinates(q), ref)
            require(
                key not in batches[mode]
                and r["seed"] == key[2]
                and r["label"] == key[1]
                and r["mode"] == mode
                and r["backup"]["order"] == key[3]
                and r["roster"][0] == ("Ref" if ref else "Wizard"),
                "wrong comparison",
            )
            batches[mode][key] = q, r
    return batches


def render(index, series):
    batches = prepare(index, series)
    seen, drift = draws.scan(series, True)
    require(not drift, "changed attack stream")
    results = {m: {} for m in grid.MODES}

    def validate(mode, key, item):
        q, r = item
        facts = audit.inspect(mode, key[-1], q, r)
        results[mode][key] = score.assess(r, facts)

    decision = grid.choose(batches, validate)
    data = {**archive.collect(series), "inputs.json": encode(index)}
    cases = []
    pairs = []
    groups = {}
    comparisons = {}
    for mode, batch in batches.items():
        if mode in decision["quarantined"]:
            continue
        a, b, c, d = pair.pairing(mode, batch, results[mode])
        cases.extend(a)
        pairs.extend(b)
        groups.update(c)
        comparisons.update(d)
    data.update(pair.tables(groups, comparisons))
    data.update({"cases.csv": csv(cases), "pairs.csv": csv(pairs)})
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "version": "shore-v1",
            "grid": decision,
            "draws": seen,
            "observations": len(cases),
            "contrasts": len(pairs),
            "seeds": len({r["seed"] for r in cases}),
            "statuses": Counter(r["disposition"] for r in cases),
            "programs": {f: sha((HERE / f).read_bytes()) for f in CHECKS},
            "files": {k: sha(v) for k, v in data.items()},
        }
    )
    return data


def verify(path=PUBLIC):
    result = render(
        json.loads((path / "inputs.json").read_bytes()), archive.restore(path)
    )
    require(
        set(result) == {p.name for p in path.iterdir()}
        and all((path / k).read_bytes() == b for k, b in result.items()),
        "changed backup report",
    )
    return json.loads(result["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path, nargs=2)
    a = p.parse_args()
    if a.generate:
        work, out = a.generate
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT),
            "use an external folder",
        )
        parts = render(*read(work))
        for k, v in parts.items():
            write(out / k, v)
        meta = json.loads(parts["summary.json"])
    else:
        meta = verify()
    print({k: v for k, v in meta.items() if k not in ("programs", "files")})
