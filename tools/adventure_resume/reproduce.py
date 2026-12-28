"""Replay in disjoint output directories. Keep the historical case catalog read-only."""

import sys
from pathlib import Path

import bank
import batch
import boundaries
import branch
import caps
import controls
import dense
import disk
import dual
import evidence as report
import families
import healers
import ledger
import path_probe
import play
import reference
import roads
import survey
import trials

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode


def run(cache, j, stage):
    ledger.check_space(j, 1 << 30)
    if stage == "setup":
        j.mkdir(mode=0o700)
    world = j / "world"
    vault = j / "persist"
    if stage == "setup":
        branch.configure(cache, world)
        path_probe.setup(cache, world)
        boundaries.prepare(cache, world, world)
        healers.prepare(cache, world, j / "healers")
        disk.build(cache, vault)
    elif stage == "compare":
        for k in ("fromStart", "set1", "allBeds", "bedSet"):
            ids, resume, modes = report.CASES[k]
            trials.one(world, j / k, ids, modes, resume)
        boundaries.run(world, j / "ordersOnly", report.W)
        for i in (0, 1):
            healers.run(j / "healers", j / f"paid{i}", bool(i))
    elif stage == "motion":
        for m in report.PATH:
            ids = report.W[::-1] if m in ("other", "reverse") else report.W
            path_probe.run(world, j / ("motion-" + m), ids, m)
        controls.run(world, j / "delay")
        survey.create(j / "delay", j / "observe")
        path_probe.run(j / "observe", j / "observe/raw", report.SMALL, "direct")
    elif stage == "parent":
        disk.run(vault, j / "frozen", bank.ALL)
        for k, name, day in [("solou", "thawu", "doors"), ("solob", "thawb", "2E")]:
            ids = bank.IDS[day]
            trials.one(world, j / k, ids, ("team",), resume=False)
            disk.run(vault, j / name, ids, "team", j / "frozen", False)
        disk.run(vault, j / "strict", bank.ALL[::-1], "fixed", j / "frozen", True)
    elif stage == "six":
        families.build(cache, j / "families")
        for n in (0, 1):
            families.run(j / "families", j / f"six{n}", bool(n))
    elif stage == "rulers":
        dual.run(j / "families", j / "force", [245], True)
        dual.run(j / "families", j / "paired")
    elif stage == "workers":
        for k, (ids, width, saved) in report.GROUPS.items():
            batch.run(
                vault if saved else world,
                j / k,
                ids,
                archive=j / "frozen" if saved else None,
                width=width,
                fast=k != "runPlain",
            )
    elif stage == "save":
        bank.save(j / "frozen", j / "raw-bank")
        summary = dense.pack(j / "raw-bank", j / "blocks", j / "round-trip")
        (j / "storage.json").write_bytes(encode(summary))
    elif stage == "read":
        pin = play.read(j / "storage.json")["pin"]
        for k in report.CLIENTS:
            dense.run(
                cache, j / "blocks", pin, j / k, "2E" if k == "d3" else "doors", "team", k == "d2"
            )
    elif stage == "reference":
        for n in (3, 2, 1):
            reference.run(cache, j, "2E" if n == 3 else "doors", n == 2, j / f"fresh{n}")
    elif stage == "other":
        caps.check(cache, j / "limits.json")
        for i in range(4):
            roads.run(cache, j / "roadsFinal" / str(i), i in (1, 2), i >= 2)
    else:
        require(stage == "pack", "unknown phase")
        report.pack(j, j / "report")


if __name__ == "__main__":
    prior, folder, action = sys.argv[1:]
    run(Path(prior), Path(folder), action)
