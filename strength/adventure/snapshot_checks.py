"""Read the archived comparison or reproduce its four full audit pairs."""

import json
import sys
from pathlib import Path

from strength.adventure import snapshot_trial as trial
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, verify_bundle

PUBLIC = ROOT / "docs/work-notes/snapshot-trial-20261227"


def verify():
    proof = json.loads((PUBLIC / "evidence.json").read_bytes())
    n, size, h = proof["table"]
    require(
        n == "match.csv"
        and size == 4
        and sha((PUBLIC / n).read_bytes()) == h
        and proof["program"] == sha(Path(trial.__file__).read_bytes())
        and proof["reference"] == trial.posts.PACKS["XMM"]
        and proof["runner"] == digest(trial.witness())
        and proof["rankEligible"] is False,
        "changed timing comparison",
    )
    rows = data(PUBLIC / n)
    require(
        len(rows) == len({(x["seed"], x["path"]) for x in rows}) == 4
        and all(
            x["rankEligible"] == "False"
            and len(x["audit"]) == 64
            and int(x["events"]) > 0
            for x in rows
        ),
        "incomplete evidence",
    )
    return proof, rows


def compare(row, first, second, proof):
    require(
        first["script"] == proof["reference"]
        and second["script"] == proof["trial"]
        and first["verified"] is True
        and second["verified"] is True
        and first["audit"]
        == second["audit"]
        == {"stamp": row["audit"], "count": int(row["events"])}
        and first["view"] == second["view"] == row["view"],
        "not the same events",
    )


def full(base, out):
    proof, rows = verify()
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "new external work directory",
    )
    program = base / "units" / proof["reference"]
    verify_bundle(program, program.name)
    where = {}
    for f in (base / "XMM" / "check").glob("*.json"):
        q = json.loads(f.read_bytes())["spec"]["q"]
        key = str(q["seed"]), q["window"]
        require(key not in where, "duplicate starts")
        where[key] = f
    for row in rows:
        key = row["seed"], row["path"]
        sample = where[key]
        summaries = []
        for mode in ("base", "shared"):
            work = out / ("-".join((*key, mode)))
            trial.probe(work, sample, program, mode, True, work)
            summaries.append(json.loads((work / "result.json").read_bytes()))
        compare(row, *summaries, proof)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        full(Path(sys.argv[1]), Path(sys.argv[2]))
