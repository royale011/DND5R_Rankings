"""A sealed 1A checkpoint. No task, class or survival scores are written."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import picket_contrast as isolate
from . import picket_matrix as matrix
from . import picket_shadecheck as final
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest, verify_bundle

earlier = final.earlier
checks = earlier.proof
p = checks.trials
read = p.first.main.read
PUBLIC = ROOT / "docs/work-notes/picket-20261221"
HERE = Path(__file__).parent


def basis():
    paths = [
        HERE / ("picket_" + stem)
        for stem in (
            "audit.py",
            "board.mjs",
            "check.py",
            "contrast.py",
            "distance.py",
            "firstcheck.py",
            "foes.js.inc",
            "matrix.py",
            "opener.py",
            "party.js.inc",
            "policy.mjs",
            "redirect.py",
            "relief.js.inc",
            "relief.py",
            "report.py",
            "resolution.js.inc",
            "rules.py",
            "runs.py",
            "shade.py",
            "shadecheck.py",
            "sources.json",
        )
    ]
    return {
        f.name: sha(f.read_bytes())
        for f in [
            *paths,
            HERE / "grid_policy.py",
            HERE / "margin_review.py",
            p.first.main.PUBLIC / "response.json",
        ]
    }


def cells():
    for pool, arms in (
        ("checked", checks.relief.batches()),
        ("revised", earlier.opener.batches()),
        ("screened", final.shade.batches()),
    ):
        for name, place, side in arms:
            yield pool, (name, place, side)


def proofstamp(group):
    f = earlier.fingerprint()
    if group == "checked":
        return {k: v for k, v in f.items() if k in ("picket_check.py", "picket_audit.py")}
    if group == "screened":
        f["picket_shadecheck.py"] = sha(Path(final.__file__).read_bytes())
    return f


def provenance(root, pool, labels):
    _, place, side = labels
    f = "-".join(labels) + ".gz"
    paths = {
        "checked": [root / k / f for k in ("field", "care", "second")],
        "revised": [root / "open" / f, root / "checked" / ("routine-" + place + "-" + side + ".gz")],
        "screened": [root / "shade" / f],
    }
    return [sha(k.read_bytes()) for k in paths[pool]]


def gather(root):
    stamps = {group: proofstamp(group) for group in ("checked", "revised", "screened")}
    packages = {name: load(root / name, "links") for name in ("field", "care", "second", "open", "shade")}
    for name, codes in packages.items():
        for signature in codes.values():
            verify_bundle(root / name / "programs" / signature, signature)
    stats = {}
    flags = {}
    records = []
    first = []
    relief = []
    switches = []
    for folder, parts in cells():
        key = "-".join(parts)
        chunk = load(root / folder, key)
        cohort = chunk["rows"]
        versions = (
            [packages[k] for k in ("field", "care", "second")]
            if folder == "checked"
            else packages["open" if folder == "revised" else "shade"]
        )
        require(
            chunk["stamp"] == stamps[folder]
            and cohort
            and len(cohort) == chunk["raw"][0]
            and all([r[k] for k in ("style", "case", "side")] == list(parts) for r in cohort)
            and chunk.get("versions", chunk.get("codes")) == versions
            and chunk["authority"] == provenance(root, folder, parts),
            "audit missing or stale " + key,
        )
        flags[key] = chunk["grid"]
        stats[key] = {k: chunk[k] for k in ("raw", "patch", "revision") if k in chunk} | {
            "verified": digest(cohort)
        }
        if folder == "checked":
            relief.extend(chunk["relief"])
            switches.extend(chunk["second"])
        for r in cohort:
            if r["style"] in matrix.EARLY:
                first.append(
                    {
                        k: r[k]
                        for k in (
                            "style",
                            "case",
                            "side",
                            "source",
                            "level",
                            "grid",
                            "seed",
                            "driver",
                            *matrix.EXTRA,
                        )
                    }
                )
            records.append({k: v for k, v in r.items() if k not in matrix.EXTRA})
    return packages, flags, stats, records, first, relief, switches


def make(old, root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    checks.sources.check()
    p.first.public()
    parent = p.first.main.public()
    codes, flags, stats, records, first, relief, switches = gather(root)
    ix = matrix.index(records)
    frozen, strikes, local = isolate.compare(root, ix, old)
    active = p.I.j.parent.prior.primary(
        parent, flags | {"probe-" + k: v for k, v in local["geometry"].items()}
    )
    require(
        all(v["primary"] == ("alternating" if v["quarantined"] else "square") for v in flags.values()),
        "ruler conflict",
    )
    for r in first:
        entry = ix[r["style"], r["grid"], r["case"], r["side"]][matrix.key(r)]
        entry.update({k: r[k] for k in matrix.EXTRA})
    board, metrics = matrix.panels(ix)
    changes, history = matrix.contrast(ix, read(p.first.main.PUBLIC / "history.csv"))
    records = [{k: v for k, v in r.items() if k not in matrix.EXTRA} for r in records]
    out.mkdir(parents=True, exist_ok=True)
    files = [
        save(out, name, entries, compress=packed)
        for name, entries, packed in (
            ("runs", records, True),
            ("distance", frozen, True),
            ("intercept", strikes, True),
            ("first", first, True),
            ("assign", relief, True),
            ("second", switches, True),
            ("summary", board, False),
            ("paired", metrics, False),
            ("changes", changes, False),
            ("history", history, False),
        )
    ]
    require(all(files), "empty report")
    meta = {
        "primary": active,
        "rankEligible": False,
        "scoresWritten": False,
        "basis": basis(),
        "geometry": flags,
        "programs": codes,
        "distance": local,
        "shots": len(strikes),
        "cells": stats,
        "files": files,
    }
    (out / "evidence.json").write_text(json.dumps(meta, sort_keys=True, indent=2) + "\n")
    print(active, [(f, n) for f, n, _ in files], flush=True)
    public(out)


def public(folder=PUBLIC):
    checks.sources.check()
    p.first.public()
    parent = p.first.main.public()
    m = json.loads((folder / "evidence.json").read_text())
    names = {"-".join(labels) for _, labels in cells()}
    probes = {"-".join(t) for t in isolate.study.batches()}
    total = m["geometry"] | {"probe-" + k: v for k, v in m["distance"]["geometry"].items()}
    require(
        m["rankEligible"] is False
        and m["scoresWritten"] is False
        and m["basis"] == basis()
        and set(m["geometry"]) == set(m["cells"]) == names
        and set(m["distance"]["cases"]) == set(m["distance"]["geometry"]) == probes
        and m["primary"] == p.I.j.parent.prior.primary(parent, total)
        and all(
            z["primary"] == ("alternating" if z["quarantined"] else "square")
            and not z["quarantined"].get("alternating")
            for z in total.values()
        )
        and set(m["programs"]) == {"field", "care", "second", "open", "shade"},
        "new method or missing evidence",
    )
    n = sum(v["raw"][0] for v in m["cells"].values())
    expected = {
        "runs.csv.gz": n,
        "distance.csv.gz": 1512,
        "intercept.csv.gz": m["shots"],
        "first.csv.gz": len(matrix.EARLY) * 756,
        "assign.csv.gz": sum(c.get("patch", [0])[0] for c in m["cells"].values()),
        "second.csv.gz": sum(c.get("revision", [0])[0] for c in m["cells"].values()),
        "paired.csv": len(names),
        "summary.csv": 5 * len(names),
        "changes.csv": sum(
            (2 if a in matrix.EARLY else 3) * len(arms) * 2 * 5 for a, arms in matrix.TESTS.items()
        ),
        "history.csv": len(read(p.first.main.PUBLIC / "history.csv")) + 2,
    }
    require(
        n == 27216 and len(m["files"]) == len(expected) and {k: c for k, c, h in m["files"]} == expected,
        "incomplete sets",
    )
    for k, c, h in m["files"]:
        require(sha((folder / k).read_bytes()) == h and len(read(folder / k)) == c, "wrong table " + k)
    return m


if __name__ == "__main__":
    make(*(Path(t) for t in sys.argv[1:4]))
