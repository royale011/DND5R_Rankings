"""Publish only measured trajectories and the prespecified controls. No score writes."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import approach_metrics as analysis
from . import approach_postcheck as watch
from . import approach_verify as audit
from .approach_verify import keys as batches
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import verify_bundle

I = audit.I
run = audit.run
HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/approach-20261221"
read = run.report.read


def basis():
    paths = [
        HERE / f"approach_{n}"
        for n in (
            "audit.py",
            "travel.py",
            "current.py",
            "clock.mjs",
            "meet.js.inc",
            "metrics.py",
            "open.mjs",
            "post.py",
            "postcheck.py",
            "proof.js.inc",
            "report.py",
            "runs.py",
            "sources.json",
            "verify.py",
            "watch.js.inc",
        )
    ]
    paths.extend(
        [
            run.report.PUBLIC / "evidence.json",
            HERE / "convoy_audit.py",
            HERE / "convoy_balance.py",
            HERE / "grid_policy.py",
        ]
    )
    return {p.name: sha(p.read_bytes()) for p in paths}


def arrival_check(rows):
    for r in rows:
        require(
            0 < r["splitReceipt"] < r["revisitH6"] and 0 < r["wholeReceipt"] < r["jointH6"],
            "check route clocks",
        )
        if r["sameReady"]:
            require(
                r["sameStock"] and r["sameCombat"] and r["sameOutcome"] and r["sameSurvivors"],
                "same resources, different contest",
            )
            if not r["samePeople"]:
                require(r["formerDriverDead"] and r["wholeSleeps"] > r["revisitSleeps"], "extra recovery")
        else:
            require(r["hitLater"], "unexpected health change")
        if not r["sameOutcome"]:
            require(r["jointEscort"] != r["revisitEscort"], "unexpected change in cargo")
    return rows


def release(verified, routes, original, guards, old, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    prev = run.report.public()
    watch.authority()
    versions = load(routes, "links")
    for code in versions.values():
        verify_bundle(routes / "programs" / code, code)
    raw = {}
    grids = {}
    results = []
    paired = []
    changes = []
    fixes = {}
    for trip in batches():
        k = "-".join(trip)
        z = load(verified, k)
        require(
            z["marker"] == audit.marker()
            and z["programs"] == versions
            and z["archive"] == sha((routes / (k + ".gz")).read_bytes())
            and z["raw"][0] == len(z["rows"]) == len(run.questions(trip[1], trip[2], trip[0])),
            "stale cohort",
        )
        for label, detail in z["repair"].items():
            require(label not in fixes, "duplicate corrected group")
            changes.extend(detail["cases"])
            fixes[label] = {k: v for k, v in detail.items() if k != "cases"}
        raw[k] = z["raw"]
        results.extend(z["rows"])
        paired.extend(z["compare"])
        grids[k] = z["grid"]
    report, opener, local, code = watch.inspect(original, guards, old)
    active = I.j.parent.prior.primary(prev, {**grids, **local})
    outputs = analysis.collapse(analysis.book(results), active)
    outputs.update(
        routes=results,
        matching=arrival_check(paired),
        post=report,
        contact=watch.aggregate(report),
        movement=changes,
    )
    out.mkdir(parents=True, exist_ok=True)
    files = [
        save(out, k, rows, compress=k in ("routes", "matching", "post", "movement"))
        for k, rows in outputs.items()
    ]
    meta = {
        "primary": active,
        "geometry": grids,
        "watch": local,
        "basis": basis(),
        "rankEligible": False,
        "scoresWritten": False,
        "programs": versions,
        "guardPrograms": code,
        "parentPrograms": load(original, "links"),
        "jointPrograms": load(routes / "joint", "links"),
        "corrected": fixes,
        "files": files,
        "arms": list(run.ARMS),
        "scenarios": list(analysis.LABELS_IN_ORDER),
        "raw": raw,
        "openers": opener,
        "firstSeeds": watch.post.N,
    }
    (out / "evidence.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    print(active, [(f, n) for f, n, _ in files], flush=True)
    public(out)


def public(out=PUBLIC):
    prev = run.report.public()
    watch.authority()
    m = json.loads((out / "evidence.json").read_bytes())
    keys = {"-".join(t) for t in batches()}
    checks = {k + "-" + s for k in watch.post.ARMS for s in I.SIDES}
    require(
        m["primary"] == I.j.parent.prior.primary(prev, {**m["geometry"], **m["watch"]})
        and set(m["corrected"]) == keys | {f"deliver-{src}-{side}" for src in I.BLOCKS for side in I.SIDES}
        and set(m["raw"]) == set(m["geometry"]) == keys
        and set(m["watch"]) == set(m["openers"]) == checks
        and m["basis"] == basis()
        and not m["scoresWritten"]
        and not m["rankEligible"]
        and m["firstSeeds"] == watch.post.N
        and m["arms"] == list(run.ARMS)
        and m["scenarios"] == list(analysis.LABELS_IN_ORDER),
        "invalid experiment",
    )
    expected = {
        "teams.csv": 48 * len(m["scenarios"]),
        "paired.csv": 24 * len(m["scenarios"]),
        "changes.csv": 24 * len(analysis.PAIRS),
        "windows.csv": 48 * len(analysis.TICKS),
        "parties.csv": 48,
        "history.csv": len(read(run.report.PUBLIC / "history.csv")) + 2,
        "warnings.csv": 48,
        "routes.csv.gz": 8763,
        "matching.csv.gz": 2921,
        "post.csv.gz": 2268,
        "contact.csv": 60,
        "movement.csv.gz": sum(v["affected"] for v in m["corrected"].values()),
    }
    require(
        {k: n for k, n, _ in m["files"]} == expected
        and len(m["files"]) == len(expected)
        and sum(n for n, _ in m["raw"].values()) == 8763
        and sum(n for n, _ in m["openers"].values()) == 2268,
        "missing alignment",
    )
    for f, n, h in m["files"]:
        require(sha((out / f).read_bytes()) == h and len(read(out / f)) == n, "unverified record " + f)
    return m


if __name__ == "__main__":
    release(*(Path(p) for p in sys.argv[1:]))
