"""Build evidence and offline tables. The research harness cannot publish ranks."""

import json
import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import branch_evidence as evidence
from . import branch_meter as meter
from . import branch_origin as stamp
from . import branch_roads as roads
from . import branch_tables as tables
from . import branch_validation as extra
from . import captive_report
from . import repeated_scoring as scoring
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .validation import digest

PUBLIC = ROOT / "docs/work-notes/branches-20261222"
COMPRESSED = ("baseline", "replays", "paired", "meter", "confirm")
SIZES = {
    "baseline": 4789,
    "confirm": 2486,
    "followup": 6,
    "origins": 167,
    "replays": 10062,
    "openings": 48,
    "pending": 141,
    "meter": 1204,
    "cost": 108,
    "effects": 108,
    "pilots": 144,
    "paired": 768,
    "equal_cost": 48,
    "selection": 12,
    "history": 259,
}


def csv(root, k):
    return root / (k + ".csv.gz" if k in COMPRESSED else k + ".csv")


def read(k, root=PUBLIC):
    return roads.prior.read_table(csv(root, k))


def source():
    here = Path(__file__).parent
    files = [
        here / ("branch_" + s + ".py")
        for s in (
            "evidence",
            "origin",
            "meter",
            "precision",
            "replay",
            "report",
            "roads",
            "tables",
            "verify",
            "validation",
        )
    ]
    files.extend(
        here / s
        for s in (
            "branch_random.mjs",
            "branch_meter.mjs",
            "repeated_scoring.py",
            "marginal.py",
            "grid_policy.py",
        )
    )
    files.extend(
        (
            here.parent / "scoring.py",
            roads.prior.PUBLIC / "evidence.json",
            roads.f.earlier.report.PUBLIC / "decisions.csv.gz",
            roads.f.earlier.report.PUBLIC / "evidence.json",
        )
    )
    return {str(f.relative_to(ROOT)): sha(f.read_bytes()) for f in files}


def assembly(home, work, out):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()),
        "temporary output outside repository",
    )
    base, leaves, meta = evidence.collect(home, work)
    cross = []
    for k in roads.pool.KEYS:
        for (level, seed, grid), r in stamp.proof(work, k).items():
            cross.append(
                {
                    "side": "full" if k == "main" else "ref",
                    "level": level,
                    "seed": seed,
                    "grid": grid,
                    **{f: r[f] for f in ("before", "forced", "at", "rd")},
                }
            )
    results = {
        "baseline": base,
        "replays": leaves,
        "origins": cross,
        **tables.totals(base, leaves),
    }
    meta["meter"] = meter.instrumentation(home, work / "meter")
    observations = read("meter", work / "meter")
    require(
        all(r["program"] == meta["meter"][r["tag"]] for r in observations),
        "unmatched meter",
    )
    results["meter"] = observations
    results["cost"] = meter.compare(observations, base, results["pilots"])
    results["confirm"] = list(extra.verify(home, work, meta))
    results["followup"] = extra.evaluate(base, results["confirm"], results["cost"])
    results["history"] = extra.append_history(results["history"], results["followup"])
    print({k: len(v) for k, v in results.items()}, flush=True)
    out.mkdir(exist_ok=True, parents=True)
    meta.update(
        version=scoring.VERSION,
        source=source(),
        rankEligible=False,
        scoresWritten=False,
        primary=captive_report.primary(roads.prior.public(), meta["geometry"]),
        files=[save(out, k, v, compress=k in COMPRESSED) for k, v in results.items()],
    )
    (out / "evidence.json").write_text(
        json.dumps(meta, sort_keys=True, indent=2) + "\n"
    )
    public(out)


def public(root=PUBLIC):
    meta = json.loads((root / "evidence.json").read_bytes())
    previous = roads.prior.public()
    require(
        digest(meta["followup"]) == digest(extra.RULE)
        and meta["version"] == scoring.VERSION
        and meta["source"] == source()
        and meta["baseline"]["programs"] == previous["programs"]["pool"]
        and meta["rankEligible"] is False
        and meta["scoresWritten"] is False
        and set(meta["geometry"]) == set(meta["blocks"])
        and all(
            v["primary"] == ("alternating" if v["quarantined"] else "square")
            and "alternating" not in v["quarantined"]
            for v in meta["geometry"].values()
        )
        and meta["primary"] == captive_report.primary(previous, meta["geometry"]),
        "invalid release or grids",
    )
    require(
        digest(meta["baseline"]["protocol"]) == digest(roads.PLAN)
        and meta["baseline"]["requests"]
        == digest(list(roads.cases(roads.inputs()).items())),
        "changed enrollment",
    )
    names = {csv(root, k).name: k for k in SIZES}
    require(
        len(meta["files"]) == len(names)
        and set(names) == {f for f, _, _ in meta["files"]},
        "wrong files",
    )
    counts = Counter()
    for key, (n, h) in meta["blocks"].items():
        require(n > 0 and len(h) == 64, "empty run")
        counts[key.split("/")[0]] += n
    for f, n, h in meta["files"]:
        k = names[f]
        require(
            (SIZES[k] is None or SIZES[k] == n)
            and n > 0
            and sha((root / f).read_bytes()) == h
            and len(read(k, root)) == n,
            "stale " + f,
        )
        if k == "confirm":
            require(n == counts["confirm"], "changed validation sample")
        if k in ("baseline", "replays"):
            require(
                n == counts["base" if k == "baseline" else "pilot"], "incomplete replay"
            )
    return meta


if __name__ == "__main__":
    assembly(*(Path(t) for t in sys.argv[1:4]))
