"""Rerun one paid 2C information loop with no access to a witness's hidden roll."""

import json
import subprocess
import sys
from pathlib import Path

from strength.adventure import memory_hearing_edition as hearing
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha, tree
from strength.adventure.validation import encode

PUBLIC = ROOT / "docs/work-notes/hearing-prepare-20261227"
SCRIPT = Path(__file__).with_suffix(".mjs")
EDITION = "e0af262da3b84e985dad4b24814f07327c08a687d84c5bfc08c1fb5a5b73d1d4"


def rerun(work, n):
    work = work.resolve()
    require(
        not work.is_relative_to(ROOT.resolve()) and type(n) is int and 1 <= n <= 128,
        "outside",
    )
    work.mkdir(exist_ok=True, parents=True)
    code = hearing.build(work)
    require(code.name == EDITION, "different city")
    before = tree(code)
    payload = subprocess.check_output(
        ["node", "--v8-pool-size=1", str(SCRIPT), str(code), str(n)], timeout=150
    )
    require(tree(code) == before, "modified inputs")
    rows = [json.loads(line) for line in payload.splitlines()]
    require(
        len(rows) == n * 3 and all(r["rankEligible"] is False for r in rows),
        "missing response",
    )
    for index in range(n):
        raw, look, cast = rows[index * 3 : index * 3 + 3]
        require(
            [t["mode"] for t in (raw, look, cast)]
            == ["unobserved", "observe", "respond"]
            and all(
                t["seed"] == 49010800 + index and t["history"] == 0.5
                for t in (raw, look, cast)
            )
            and raw["paid"] == look["paid"] == 0
            and look["discrepancy"] == cast["changed"] == cast["paid"]
            and cast["again"] == 1
            and cast["firstContact"] == look["firstContact"] == raw["firstContact"] + 6,
            "unpaired testimony",
        )
    return rows


def run(work=None, out=None):
    proof = {
        "code": sha(Path(__file__).read_bytes()),
        "program": sha(SCRIPT.read_bytes()),
        "edition": EDITION,
        "rankEligible": False,
    }
    if work is None:
        source = json.loads((PUBLIC / "evidence.json").read_bytes())
        f, n, h = source.pop("replay")
        require(
            proof == source
            and f == "city.csv"
            and n == 384
            and len(data(PUBLIC / f)) == n
            and h == sha((PUBLIC / f).read_bytes()),
            "new observation",
        )
        return
    require(
        out is not None
        and not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "external result",
    )
    rows = rerun(work, 128)
    out.mkdir()
    proof["replay"] = save(out, "city", rows)
    (out / "evidence.json").write_bytes(encode(proof))
    print(proof["replay"])


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
