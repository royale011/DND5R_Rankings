"""Check the previously rejected punctuation issue and the accepted reports in isolation."""

import gzip
import json
import os
from collections import Counter
from pathlib import Path

from bell_ledger import reconcile
from episode_negatives import main as negatives

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

root = Path(os.environ["PHASE"])


def data(name, j):
    return json.loads(gzip.decompress((root / name / f"{j}.gz").read_bytes()))


def check():
    negatives()
    typed = 0
    keys = []
    # Rejected punctuation fixtures are optional. Never create defective
    # receipts to complete a check on another machine.
    prior = (root / "riddle").is_dir()
    for j in range(572 if prior else 0):
        a = data("riddle", j)
        b = data("riddle-main", j)
        for case in a:
            for branch in case["branches"]:
                visit = branch["opening"]
                if visit is None:
                    continue
                require(visit["reply"] == "Melair,", "unknown prior defect")
                visit["reply"] = "Melair"
                typed += 1
        require(a == b, "additional unexpected difference")
        keys.append([j, digest(b)])
    checked = Counter()
    counts = Counter()
    for j in range(144):
        a = data("chapter-proof", j)
        b = data("chapter-react", j)
        for r, z in zip(a, b, strict=True):
            require(r["id"] == z["id"] and r["tags"] == z["tags"], "swapped identities")
            old = r["window"].copy()
            new = z["window"].copy()
            del new["grid"]
            require(old == new, "changed arrival")
            for case, receipts in (("old", r), ("new", z)):
                own = reconcile(receipts)
                if own["knownRepeat"]:
                    require(case == "old", "unnoticed restriction")
                checked[case] += 1
            counts[
                "won" + str(int(r["report"]["won"])) + str(int(z["report"]["won"]))
            ] += 1
    require(checked == Counter(old=3600, new=3600), "wrong count")
    status = dict(
        comparisons=checked,
        onlyCorrection=typed if prior else None,
        pillars=digest(keys) if prior else None,
        bucketChecks=counts,
        rankEligible=False,
    )
    print(status)
    (root / "episode-validation.json").write_bytes(encode(status))


if __name__ == "__main__":
    check()
