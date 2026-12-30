"""Re-read original scene receipts. No roll or combat is run to issue this report."""

import sys, json, lzma
from pathlib import Path
from collections import Counter
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
import field_report as reader
from power_grants import originals, authority, EVENTS, HISTORY


def check(root):
    source = json.loads(lzma.decompress(HISTORY.read_bytes()))["tasks"]
    checked = {}
    for name, row in source.items():
        audit = reader.read_job(root, row["task"])
        require(
            all(
                encode(audit[key]) == encode(row[key])
                for key in (
                    "mode",
                    "actors",
                    "receipt",
                    "checks",
                    "observed",
                    "dependencies",
                )
            ),
            "different witnessed outcome",
        )
        calls = Counter()
        for role, ruler, task, values, *_ in audit["observed"]:
            for k, v in values.items():
                if k.startswith("calls_"):
                    calls[k[6:]] += v
        checked[name] = dict(
            receipt=audit["receipt"],
            direction=audit["actors"],
            inspected=sum(v[3]["calls"] for v in audit["observed"]),
            calls=dict(calls),
        )
    proofs = {name: dict(authority(name)) for name in originals()}
    return dict(
        rankEligible=False,
        inputs=digest(source),
        audits=checked,
        grants=proofs,
        events=EVENTS,
    )


if __name__ == "__main__":
    d = check(Path(sys.argv[1]))
    Path(sys.argv[2]).write_bytes(encode(d))
    print({k: v["inspected"] for k, v in d["audits"].items()})
