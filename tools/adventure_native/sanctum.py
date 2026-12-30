"""Reconstruct the full registered level-18 Kas experiment, with isolated timestamps."""

from pathlib import Path
from time import perf_counter
import sys, subprocess, json
from strength.storage import ROOT, checksum
from strength.adventure import sanctum_study as study
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest


def clock(out, workers):
    require(
        not out.exists()
        and out.resolve().is_relative_to("/tmp")
        and not out.resolve().is_relative_to(ROOT)
        and 1 <= workers <= 16,
        "temporary path and physical worker count",
    )
    out.mkdir()
    official = ROOT / "docs/work-notes/sanctum-20261226"

    def measure(mod, *params):
        t = perf_counter()
        subprocess.run(
            [
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.sanctum_" + mod,
                *map(str, params),
            ],
            check=True,
        )
        seconds = perf_counter() - t
        print(mod, seconds, flush=True)
        return seconds

    first = measure("study", out / "contacts", workers)
    march = measure("routes", out / "units", out / "contacts", out / "trails", workers)
    audit = measure(
        "report", out / "units", out / "contacts", out / "trails", out / "review"
    )
    check = perf_counter()
    hashes = {p.name: checksum(p) for p in official.iterdir() if p.is_file()}
    require(
        hashes
        == {p.name: checksum(p) for p in (out / "review").iterdir() if p.is_file()},
        "changed ledger",
    )
    meta = json.loads((out / "trails/trail.json").read_bytes())
    info = dict(
        openings=len(study.SEEDS),
        choices=len(list(study.choices())),
        timing=[first, march, audit, perf_counter() - check],
        workers=workers,
        receipts=digest(hashes),
        input=digest(study.stamp()),
        paths={
            k: dict(n=v["count"], digest=v["records"]) for k, v in meta["runs"].items()
        },
        rankEligible=False,
    )
    (out / "measured.json").write_bytes(encode(info))
    print(info)


if __name__ == "__main__":
    clock(Path(sys.argv[1]), int(sys.argv[2]))
