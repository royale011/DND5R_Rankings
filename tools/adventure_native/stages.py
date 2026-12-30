"""Measure the published, bounded simulations, not file loaders or filled-in days."""

from __future__ import annotations
import csv, gzip, importlib, json, sys, time
from pathlib import Path
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from strength.storage import ROOT, checksum

CASES = {
    "spirit": ("spirit_cases", "run", False),
    "miners": ("patient_delivery", "build", False),
    "nightsea": ("nightsea_terms", "build", True),
    "spire": ("spire_link", "run", True),
    "haven": ("spire_recovery", "run", True),
    "axe": ("axe_return", "build", True),
    "hollow": ("foundry_home", "build", False),
    "pangil": ("pangil_exit", "build", False),
}


def run(key, src, out):
    name, method, deck = CASES[key]
    start = time.perf_counter()
    mod = importlib.import_module("strength.adventure." + name)
    tick = time.perf_counter()
    args = [src, out] if deck else [out]
    getattr(mod, method)(*args)
    stop = time.perf_counter()
    previous = mod.PUBLIC
    files = {f.name: checksum(f) for f in previous.iterdir() if f.is_file()}
    generated = {f.name: checksum(f) for f in out.iterdir() if f.is_file()}
    require(
        files == generated,
        (
            "unmatched output",
            key,
            [
                k
                for k in files.keys() | generated.keys()
                if files.get(k) != generated.get(k)
            ],
        ),
    )
    dimensions = {}
    for k in files:
        if k.endswith((".csv", ".csv.gz")):
            with (gzip.open if k.endswith(".gz") else open)(
                out / k, "rt", encoding="utf-8-sig", newline=""
            ) as f:
                dimensions[k] = sum(1 for _ in csv.DictReader(f))
    record = dict(
        case=key,
        module=name,
        importS=tick - start,
        simulationAndExport=stop - tick,
        verifyS=time.perf_counter() - stop,
        outputRows=dimensions,
        proof=digest(files),
        inputs=checksum(Path(mod.__file__)),
        rankEligible=False,
    )
    print("MEASURE", json.dumps(record, sort_keys=True), flush=True)


def schedule(root, workers):
    require(
        root.resolve().is_relative_to("/tmp")
        and not root.resolve().is_relative_to(ROOT.resolve()),
        "temporary directory",
    )
    from strength.physical_workers import Job, run_jobs

    names = list(CASES)
    tasks = [
        Job(
            k,
            [
                sys.executable,
                "-B",
                str(Path(__file__).resolve()),
                "single",
                k,
                str(root / "cards"),
                str(root / ("task-" + k)),
            ],
            timeout=3600,
        )
        for k in names
    ]
    failed = []
    for r in run_jobs(tasks, workers):
        rows = [x for x in r.stdout.splitlines() if x.startswith(b"MEASURE ")]
        if r.exitcode or r.error or r.timed_out or len(rows) != 1:
            failed.append(r.key)
            print(r.key, r.error, r.stderr.decode(errors="replace")[-620:], flush=True)
            continue
        row = json.loads(rows[0][8:])
        row["wall"] = r.elapsed
        (root / (r.key + ".json")).write_bytes(encode(row))
        print(r.key, r.elapsed, row["outputRows"], flush=True)
    require(not failed, failed)


if __name__ == "__main__":
    if sys.argv[1] == "single":
        run(sys.argv[2], Path(sys.argv[3]), Path(sys.argv[4]))
    else:
        schedule(Path(sys.argv[1]), int(sys.argv[2]))
