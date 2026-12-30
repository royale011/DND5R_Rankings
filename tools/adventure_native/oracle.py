"""Check the authoritative observation before enrolling any measured output."""

from pathlib import Path
from collections import Counter
import json, sys
import bridge
from strength.adventure.validation import encode, digest
from strength.adventure.chain_catalog import require
from strength.storage import checksum


def measure(case, folder, ref):
    q = (case / "all.txt").read_text().splitlines()
    require(len(q) == 232 and len(set(q)) == 232, "scenario family")
    summary = []
    receipts = {}
    original = []
    for i, row in enumerate(q):
        words = row.split(" ")
        path = folder / (str(i) + ".trace")
        raw = path.read_text(encoding="ascii").splitlines()
        require(raw[0] == "T5 " + row and int(words[0]) == i, "wrong entry")
        legal = json.loads((folder / (str(i) + ".json")).read_bytes())
        if i < 108:
            original.append([("camp", "old")[int(words[1])], 0, legal, None])
        counts = Counter(t.split(" ", 2)[1] for t in raw[5:-7])
        fields = raw[-1].split(" ")
        require(
            fields[0] == "Z"
            and fields[1] == "88000"
            and len(raw[-7].split(" ", 1)[1].split(",")) == 1000
            and counts["deadline"] == 1,
            "unfinished",
        )
        require(
            int(fields[-1]) == legal["guards"] * 27500 + legal["delivered"] * 45
            and abs(legal["score"] - int(fields[-1]) / 100000) < 1e-9
            and legal["paid"] == int(fields[-5])
            and not legal["rankEligible"],
            "unverified",
        )
        receipts[str(i)] = [checksum(path), sum(counts.values())]
        summary.append(
            dict(
                label=i,
                events=sum(counts.values()),
                paid=legal["paid"],
                admitted=legal["delivered"],
                safe=legal["guards"],
                debt=legal["debt"],
                scoreUnits=int(fields[-1]),
                opened=legal["opened"],
                end=legal["end"],
                failure=counts["failure"],
                reference=digest(legal),
            )
        )
    require(
        len(bridge.validate({"batches": [{"results": original}]})) == 108,
        "changed older engine",
    )
    (case / "digests.json").write_bytes(encode(receipts))
    ref.write_bytes(
        encode(
            dict(
                rankEligible=False,
                cases=summary,
                total=sum(r["events"] for r in summary),
                proof=digest(receipts),
            )
        )
    )
    print(len(summary), sum(v[1] for v in receipts.values()))


if __name__ == "__main__":
    measure(*map(Path, sys.argv[1:]))
