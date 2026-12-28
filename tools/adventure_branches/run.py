"""Reproduce the staged pilots. Each phase in the README runs in a fresh process."""

import os
import sys
from pathlib import Path

import archive
import assemble
import audit_cases
import balance
import caller
import drivers
import fresh
import gates
import ledger
import limits
import matrix
import precompute
import proof
import resolve
import review
import settled
import strict

from strength.adventure import giant_posts
from strength.adventure.chain_catalog import require
from strength.physical_workers import physical_cpus


def setup(work, source):
    # The bridge comparison and its native bindings are derived by assemble.
    root = work / "cases"
    root.mkdir(exist_ok=True)
    if source.is_file():
        archive.archive(source, root / "2A")
    else:
        require(
            source.resolve() == (root / "2A").resolve() and source.is_dir(),
            "s1 and s5 need their original addresses",
        )
    archive.collect(root, "2A")
    (root / "2E").mkdir()
    archive.ward.resume.edition(root / "2E")
    archive.collect(root, "2E")
    giant_posts.build(work / "posts", work / "guided", 16)
    assemble.prepare(work)
    drivers.materialize(work)


def run(work, phase, args):
    require(
        work.is_dir() and work.is_absolute() and len(physical_cpus()) == 16,
        "16 physical cores in an external laboratory",
    )
    ledger.check_space(work, 1 << 30)
    require(
        not any(
            os.environ.get(k)
            for k in ("RECHECK_MANIFEST", "RECHECK_STREET", "RAID_PATH", "STEADING_CROSSCHECK")
        ),
        "unregistered treatment",
    )
    bank = work / "fast"
    if phase == "setup":
        setup(work, Path(args[0]))
    elif phase == "direct":
        for k in args or list(ledger.PLACES):
            matrix.suite(work, work / ledger.PLACES[k], k, assemble.MODES)
            audit_cases.group(work, k, work / (k + ".audit"))
    elif phase == "store":
        precompute.register(work, bank, list(ledger.PLACES))
    elif phase == "call":
        precompute.execute(work, bank, ["3A", "4C", "2A", "2E"])
        for i in range(2):
            settled.run(work, bank, work / ("covered" + str(i)), bool(i))
        for k in ("3A", "4C", "2E", "2A"):
            resolve.check(work, bank, k)
    elif phase == "resources":
        strict.compare(work, work / "strict")
        limits.run(work, work / "history")
    elif phase == "gates":
        out = work / "relative"
        for mode in ("fixed", "team"):
            for rev in (False, True):
                gates.study(
                    work, out / (mode + str(int(rev))), mode, work / "shrine" / mode, reverse=rev
                )
        gates.direct(work, "2E", out / "pressure")
        gates.study(work, out / "second", "team", out / "pressure", True)
        gates.direct(work, "doors", out / "wide")
        gates.direct(work, "2E", out / "watchOrders", "orders")
        gates.direct(work, "doors", out / "wideOrders", "orders")
        fresh.run(work, fresh.prepare(work))
    elif phase == "balance":
        caller.run(work, bank, work / "client")
        out = work / "schedule"
        records = [
            balance.trial(work, bank, out / str(i), k, i >= 2) for i, k in enumerate((1, 2, 2, 1))
        ]
        (out / "report.json").write_bytes(ledger.encode(records))
    elif phase == "report":
        out = work / "compact"
        proof.collect(work, out)
        proof.receipts(work, bank, out, "covered")
        review.pack(work, work / "summary")
    else:
        raise ValueError(phase)


if __name__ == "__main__":
    run(Path(sys.argv[1]), sys.argv[2], sys.argv[3:])
