"""A separate, fresh, single-speaker Persuasion comparison. No order before the gate is assumed."""

import json
import shutil
import sys
from collections import Counter
from fractions import Fraction as F
from functools import cache
from pathlib import Path

import fixed
import paired as pa

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import checksum

HERE = Path(__file__).resolve().parent


@cache
def program(root, target):
    fixed.validate(root)
    text = (root / "function_vector_driver.mjs").read_text()
    mark = "function fieldRoll("
    require(text.count(mark) == 1, "changed transition")
    out = target / root.name
    out.parent.mkdir(exist_ok=True)
    if not out.exists():
        shutil.copytree(root, out)
    prefix = text[: text.index(mark)].replace(
        "fs.readFileSync(0,'utf8')", "fs.readFileSync(process.argv[2],'utf8')"
    )
    (out / "price.mjs").write_text(prefix + (HERE / "gate.inc").read_text())
    return out / "price.mjs"


def single(root, workers):
    jobs = []
    signature = {}
    dest = root / "fee"
    dest.mkdir(exist_ok=True)
    for p in sorted((root / "packets").glob("*-17.gz")):
        record = pa.read(p)
        for k in ("before", "after"):
            rt, req = fixed.kit(root, record, k)
            script = program(rt, root / "controlled")
            label = p.stem + "-" + k
            signature[label] = (record, checksum(p), rt.name)
            data = root / "controlled" / (label + ".json")
            data.write_bytes(encode(req))
            jobs.append(
                Job(
                    label,
                    ["node", "--v8-pool-size=1", str(script), str(data)],
                    timeout=420,
                )
            )
    for r in run_jobs(jobs, workers):
        if r.exitcode or r.timed_out or r.error or r.stdout_truncated:
            raise RuntimeError((r.key, r.stderr.decode(errors="replace")[-920:]))
        obj, key, code = signature[r.key]
        parts = json.loads(r.stdout)
        tally = Counter()
        weight = F()
        for row in parts:
            m = F(str(row["mass"])) * F(obj["spec"]["gear"][row["gear"]])
            require(
                m > 0
                and abs(float(m) - row["mass"] * obj["spec"]["gear"][row["gear"]])
                < 1e-14,
                "unreviewed mass",
            )
            weight += m
            require(sum(F(n, d) for d, y, e, n in row["counts"]) == 1, "missing die")
            for denominator, hit, spent, n in row["counts"]:
                tally["pass"] += hit * m * F(n, denominator)
                for label, qty in zip(
                    ("wind", "psi", "genius", "maneuver", "inspire", "uses", "honed"),
                    spent,
                    strict=True,
                ):
                    tally[label] += qty * m * F(n, denominator)
        require(abs(float(weight) - 1) < 1e-12, "lost option")
        result = {
            "identity": obj["name"],
            "source": key,
            "program": code,
            "trace": digest(parts),
            "parts": parts,
            "weight": str(weight),
            "expected": {key: str(val) for key, val in tally.items()},
            "rankEligible": False,
        }
        (dest / (r.key + ".json")).write_bytes(encode(result))
    print("checked", len(jobs), flush=True)


if __name__ == "__main__":
    single(Path(sys.argv[1]), int(sys.argv[2]))
