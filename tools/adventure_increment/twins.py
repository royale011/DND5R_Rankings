"""A fixed-day admission check and two-seat, one-world diagnostic."""

from __future__ import annotations
from pathlib import Path
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
import sys, subprocess, os, gzip, json, lzma, resource
from time import perf_counter_ns as clock
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from strength.physical_workers import physical_cpus
from strength.storage import ROOT
from gate_pool import accepted, key
from gate_report import per_trial
from pair_plan import issue, sha
from twin_driver import build
from stage_opening import SUB
from totals import load

REF = ROOT / "docs/work-notes/increment-20261229/gate.json.xz"


def archive():
    raw = json.loads(lzma.decompress(REF.read_bytes()))
    return {
        (i, name, m, r[0]): r[2]
        for i, name, m, _, records in raw["ordered"]
        for r in records
    }


def validate(block, receipts, old):
    require(len(receipts) == len(block), "lost pairing")
    for (a, b, can), item in zip(block, receipts, strict=True):
        expected = [a, b]
        rows = item["outputs"]
        require([x for x, y, r in rows] == expected, "swapped identity")
        for q, answer, rng in rows:
            accepted(q, answer)
            require(
                type(rng) is dict
                and rng["draws"] >= rng["initiative"] > 0
                and len(rng["stream"]) == 64
                and rng["stream"] != digest([])
                and digest({k: v for k, v in answer.items() if k != "casting"})
                == old[key(q)],
                "changed history",
            )
        per_trial(a["index"], a["role"], a["ruler"], [(q, r) for q, r, _ in rows])
        if can:
            require(
                rows[0][2] == rows[1][2]
                and rows[0][1]["payments"] != rows[1][1]["payments"]
                and rows[0][1]["casting"]["proof"] != rows[1][1]["casting"]["proof"],
                "same payer or different dice",
            )
    return digest([r["outputs"] for r in receipts])


def run(root, edition, orders, deck, label, arm, group, direction, *, size=12):
    # Never inspect an outcome while deciding which worlds can share.
    start = clock()
    directory = root / (label + "-data")
    require(
        root.resolve().is_relative_to("/tmp")
        and not directory.exists()
        and arm in ("independent", "share")
        and group in ("life", "evoker")
        and direction in ("first", "reverse", "spot", "holdout"),
        "closed trial",
    )
    directory.mkdir()
    pairs, statement = issue(edition, orders, deck)
    role = SUB[1] if group == "life" else SUB[2]
    pairs = [r for r in pairs if r[0]["role"] == role]
    require(len(pairs) == 1144, "rotations")
    if direction == "reverse":
        pairs = [[b, a, permitted] for a, b, permitted in reversed(pairs)]
    if direction == "holdout":
        pairs = [[b, a, permitted] for a, b, permitted in reversed(pairs[3::13])]
    if direction == "spot":
        pairs = pairs[::26]
    source = directory / "program.mjs"
    source.write_text(build(orders / "run.mjs"))
    header = [statement, sha(source), digest(pairs)]
    (directory / "plan.json").write_bytes(encode(header))
    selected = clock()
    old = archive()
    ready = clock()
    processors = physical_cpus()
    require(1 <= len(processors) <= 4 and size > 0, "physical paths")
    positions = list(range(0, len(pairs), size))

    def process(i):
        os.sched_setaffinity(0, {processors[i]})
        receipts = []
        for seq in positions[i :: len(processors)]:
            block = pairs[seq : seq + size]

            def trial(kind):
                q = directory / f"{seq}.{kind}.in"
                a = directory / f"{seq}.{kind}.out"
                q.write_bytes(encode(block))
                launched = clock()
                subprocess.run(
                    ["node", "--v8-pool-size=1", source, edition, q, a, kind],
                    check=True,
                )
                d = load(a)
                solverNS = clock() - launched
                proof = validate(block, d["items"], old)
                return d, proof, solverNS

            discarded = 0
            if arm == "share":
                try:
                    d, proof, cost = trial(arm)
                except (
                    ValueError,
                    KeyError,
                    IndexError,
                    TypeError,
                    subprocess.CalledProcessError,
                ):
                    d, proof, cost = trial("independent")
                    discarded = len(block)
            else:
                d, proof, cost = trial(arm)
            failed = Counter(v["reason"] for v in d["items"] if v["reason"])
            candidates = sum(bool(c) for _, _, c in block)
            common = (
                candidates - sum(failed.values())
                if arm == "share" and not discarded
                else 0
            )
            require(
                d["emitTiming"]["executions"] >= 2 * len(block) - common,
                "missing independent execution",
            )
            # Always recheck what was written, including the role's payment seal.
            payload = encode(dict(rows=d["items"], proof=proof, block=digest(block)))
            path = directory / f"{seq}.gz"
            with path.open("xb") as dest:
                dest.write(gzip.compress(payload, 1, mtime=0))
                dest.flush()
                os.fsync(dest.fileno())
            require(gzip.decompress(path.read_bytes()) == payload, "write error")
            receipts.append(
                dict(
                    seq=seq,
                    count=len(block),
                    admitted=candidates,
                    common=common,
                    retry=discarded,
                    declined=len(block) - candidates,
                    failed=dict(failed),
                    proof=proof,
                    worker=cost,
                    diagnostic=d["emitTiming"],
                    complete=clock() - start,
                )
            )
            # All files are fresh and private to this invocation.
            for q in directory.glob(f"{seq}.*"):
                if q.suffix in (".in", ".out"):
                    q.unlink()
        return receipts

    with ThreadPoolExecutor(len(processors)) as pool:
        all_rows = sorted(
            [
                x
                for group_rows in pool.map(process, range(len(processors)))
                for x in group_rows
            ],
            key=lambda x: x["seq"],
        )
    require([r["seq"] for r in all_rows] == positions, "missing bundles")
    receipt = dict(
        trial=label,
        mode=arm,
        subject=role,
        direction=direction,
        cores=len(processors),
        rankEligible=False,
        headers=header,
        eligibilityNS=selected - start,
        referenceNS=ready - selected,
        first=min(r["complete"] for r in all_rows),
        packets=all_rows,
        clock=clock() - start,
        peakChild=resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss * 1024,
        peakMain=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
    )
    (directory / "done.json").write_bytes(encode(receipt))
    print(
        label,
        len(pairs),
        sum(x["common"] for x in all_rows),
        sum(sum(x["failed"].values()) for x in all_rows),
        flush=True,
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:5]), *sys.argv[5:9])
