"""Reproduce all staged comparisons outside the checkout. No scoring or release writes."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import after_offer
import aim
import archive
import bridge
import cave
import dispatch
import doors
import flight
import measure
import paired
import pooling
import procession
import rates
import sites
import street
import tape

from strength.adventure.chain_catalog import require
from strength.physical_workers import physical_cpus
from strength.storage import ROOT


def open_prior(root, source):
    root.mkdir(exist_ok=True, parents=True)
    if source.is_file():
        archive.archive(source, root / "2A")
    else:
        require(source.resolve() == (root / "2A").resolve(), "pass the rebuilt s1 and s5 parent")
    archive.collect(root, "2A")
    for k in ("2E", "4A"):
        (root / k).mkdir()
        if k == "2E":
            archive.ward.resume.edition(root / k)
        else:
            archive.joined.study.build(root / k)
        archive.collect(root, k)


def more(root, out):
    for k in ("4A", "2A", "2E"):
        for direction in (False, True):
            paired.one(
                root,
                k,
                out / k / ("fast" if direction else "direct"),
                4 if k == "4A" else 1,
                direction,
                upgrade=dispatch.derive if direction else None,
            )
    for name, rev, memo in [
        ("ledgerTry", True, True),
        ("directSecond", False, False),
        ("ledgerSecond", False, True),
    ]:
        paired.one(root, "2E", out / name, 1, rev, upgrade=dispatch.derive, series=memo)

    for name, rev, flag, derive in [
        ("recheckNpc", False, "RECHECK_MANIFEST", dispatch.derive),
        ("readStage", True, None, street.derive),
        ("readBack", False, None, street.derive),
        ("auditStage", False, "RECHECK_STREET", street.derive),
    ]:
        if flag:
            os.environ[flag] = "true"
        try:
            paired.one(root, "2A", out / name, 1, rev, upgrade=derive)
        finally:
            if flag:
                os.environ.pop(flag)
    tape.run(out, out / "stock")


def six(root):
    p = sites.prepare(root / "sites")
    jobs = {k: aim.build(k, r) for k, r in p.items()}
    jobs["4C"] = procession.build(root / "column")["old"]
    ids = {
        "2B": "machines",
        "3B": "plague_cavern",
        "3C": "allies_fleet",
        "4C": "evacuation_column",
        "4E@17": "avernus",
        "4E@19": "reseal",
    }
    for k, label in ids.items():
        print("verify", k, flush=True)
        subprocess.run(
            [
                "node",
                "--v8-pool-size=1",
                "--test-concurrency=1",
                str(ROOT / "tests" / f"adventure_{label}.mjs"),
                str(jobs[k]),
            ],
            check=True,
            cwd=ROOT,
            timeout=200,
        )


def run(which, root, source=None):
    require(
        root.is_absolute() and root.is_dir() and not root.resolve().is_relative_to(ROOT.resolve()),
        "external scratch",
    )
    require(shutil.disk_usage(root).free >= (10 << 30), "scratch space")
    require(
        not any(os.environ.get(k) for k in ("RECHECK_MANIFEST", "RECHECK_STREET", "RAID_PATH")),
        "other controls",
    )
    if which not in ("six", "report"):
        require(len(physical_cpus()) == 16, "16 physical cores")
    out = root / "records"
    out.mkdir(exist_ok=True)
    col = root / "column"
    if which == "six":
        six(root)
    elif which == "column":
        orig = bridge.prepare(col)
        bridge.audit(orig, out / "old", orig["camp"])
        bridge.audit(procession.build(col), out / "shared", orig["camp"], out / "old")
        rates.run(col, out / "clock", out / "old")
        after_offer.run(col, out / "old", out / "offers")
    elif which == "sites":
        flight.run(root / "sites", out / "field", [])
        cave.run(root / "sites", out / "whole")
    elif which == "prior":
        require(source is not None and source.exists(), "previous archive or path")
        open_prior(root / "more", source)
        more(root / "more", out)
    elif which == "pooled":
        pooling.run(root / "more", out / "pooled")
    elif which == "doors":
        doors.exercise(root / "wider", out / "doors")
    elif which == "report":
        measure.store(measure.load_run(out), root / "summary")
    else:
        raise ValueError(which)


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]) if len(sys.argv) == 4 else None)
