"""Original route policies, with unchanged admission, duration and observation checks."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import sites

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT, checksum

HERE = Path(__file__).parent
RUNNER = HERE / "contracts.mjs"
PINS = {
    "2B": "5c89743df99fed07b9e9a29ab6ad35b695fc002c4e214acb7568ecbc5f1e15f0",
    "3B": "d703c1f873e21f6d4d6e6fff32982e38b187e7b1c506588cb61336d3bb3b289d",
    "3C": "2c934a94ea96e7d7c74071d032b5de80cc2e7149ff17490f5586ee7804cef276",
    "4E@17": "dfc7a81765905c58e59103f82e15d0c34ac5f0048493afc2b35a7ab7ec23b88a",
    "4E@19": "be1007fb13c6eb1af1f6853822539cd916da8ab526cc08bdb4318ecf640456fb",
}


def panel(k):
    if k == "2B":
        return [{"seed": n, "jammed": flag} for n in range(1, 33) for flag in (False, True)]
    if k == "3B":
        return [
            {"seed": 2, "extract": take, "plea": plea}
            for take in (1, 2)
            for plea in ("forest-promise", "demand")
        ] * 4
    if k == "3C":
        return [{"seed": n} for n in range(1, 65)]
    if k == "4E@17":
        return [
            {"seed": n, "hearing": policy, "pitMaster": vendor}
            for n in range(1, 17)
            for policy in ("early-audience", "printed-trigger")
            for vendor in ("Kaylan", "Rezran")
        ]
    if k == "4E@19":
        return [{"seed": n, "route": route} for n in range(1, 33) for route in ("tower", "redoubt")]
    raise ValueError(k)


def identities(k, unit):
    verify_bundle(unit, unit.name)
    add = []
    if k == "2B":
        foreign = unit.parent / json.loads((unit / "binding.json").read_bytes())["native"]
        verify_bundle(foreign, foreign.name)
        add.append(foreign.name)
    return [unit.name, *add]


def trial(root, k, unit, qs, width=None, workers=16):
    require(not root.exists() and not root.resolve().is_relative_to(ROOT.resolve()), "outside")
    root.mkdir(parents=True)
    block = width or (1 if k == "3B" else 4)
    files = identities(k, unit)
    batches = [qs[i : i + block] for i in range(0, len(qs), block)]
    jobs = [
        Job(
            str(i),
            [
                "node",
                "--v8-pool-size=1",
                str(RUNNER),
                k,
                str(unit),
                encode(args).decode(),
                str(root / (str(i) + ".json")),
                encode(files).decode(),
            ],
            timeout=220,
        )
        for i, args in enumerate(batches)
    ]
    tic = time.perf_counter()
    samples = run_jobs(jobs, workers)
    wall = time.perf_counter() - tic
    rows = []
    for i, (team, sample) in enumerate(zip(batches, samples, strict=True)):
        require(
            sample.key == str(i)
            and sample.exitcode == 0
            and not (sample.error or sample.timed_out or sample.stdout_truncated),
            (k, team, sample.stderr.decode(errors="replace")[:455]),
        )
        current = json.loads((root / (str(i) + ".json")).read_bytes())
        for arg, item in zip(team, current, strict=True):
            require(
                item["q"] == arg and item["count"] > 0 and item["rankEligible"] is False,
                "wrong conditions",
            )
        rows.extend(current)
    out = {
        "name": k,
        "sources": files,
        "runner": checksum(RUNNER),
        "width": block,
        "workers": workers,
        "wall": round(wall, 6),
        "jobs": [round(x.elapsed, 6) for x in samples],
        "rows": rows,
        "rankEligible": False,
    }
    (root / "batch.json").write_bytes(encode(out))
    print(k, unit.name[:6], len(rows), sum(r["count"] for r in rows), round(wall, 4), flush=True)
    return out


def clean(row):
    return {k: v for k, v in row.items() if k not in ("milliseconds", "diagnostic")}


def index(batch):
    out = {}
    for r in batch["rows"]:
        key = digest(r["q"])
        require(out.setdefault(key, clean(r)) == clean(r), "same input changed")
    return out


def same(before, after):
    a, b = index(before), index(after)
    require(
        a.keys() == b.keys() and len(before["rows"]) == len(after["rows"]), "unpaired observations"
    )
    for key, exp in a.items():
        require(
            encode(exp) == encode(b[key]),
            (
                before["name"],
                exp["q"],
                [k for k in exp if exp[k] != b[key][k]],
                exp.get("events"),
                b[key].get("events"),
            ),
        )


def main(root, work, inputs):
    base = sites.prepare(root)
    require({k: v.name for k, v in base.items()} == PINS, "unreviewed scene")
    for k in inputs or list(base):
        trial(work / k, k, base[k], panel(k))


if __name__ == "__main__":
    main(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3:])
