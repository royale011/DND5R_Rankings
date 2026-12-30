"""Replay the full commitment to start leaving on local confirmation, including bad outcomes."""

import argparse
import json
from pathlib import Path

from . import retry_local as runs
from .field_profiles import require
from .live_pilot import ROOT, write
from .retry_proof import entries
from .validation import digest, encode, verify_bundle


def script():
    files = runs.workshop()
    runs.install(
        files,
        "driver.mjs",
        [
            (
                """      case 'work':
        attempt();""",
                """      case 'work':
        if(attempt())move();""",
            )
        ],
    )
    return files


def third():
    files = script()
    runs.install(
        files,
        "driver.mjs",
        [
            (
                "const choice=retryPillar(prior,",
                'const choice=prior?.sequence>=3?"leave":retryPillar(prior,',
            ),
            ("for(const style of ['usual','short'])", "for(const style of ['third'])"),
            ("mode:order,pressure:", "mode:'usual',pressure:"),
        ],
    )
    return files


def hurt():
    files = script()
    runs.install(
        files,
        "driver.mjs",
        [
            (
                "for(const style of ['usual','short'])",
                "for(const style of ['wounded'])",
            ),
            ("mode:order,pressure:", "mode:'usual',pressure:"),
            (
                "      const choice=retryPillar(prior,",
                """      const {hp,maxHp}=h.player.view(id).observation.own.state;
      assert.ok(hp>0 && maxHp>=hp);
      const protect=prior && 2*hp<=maxHp;
      const choice=retryPillar(prior,""",
            ),
            (
                "available:!!spell,same:true,renew:true",
                "available:!!spell,same:true,renew:!protect",
            ),
            (
                "target.id,choice,spell.rank,decision]);",
                "target.id,choice,spell.rank,decision,hp,maxHp]);",
            ),
        ],
    )
    return files


def run(root, out, workers, mode="leave"):
    require(
        not out.is_relative_to(ROOT) and not out.exists(), "fresh external run required"
    )
    out.mkdir(parents=True)
    caller = (
        runs.seal(out, {"leave": script, "third": third, "hurt": hurt}[mode]())
        / "driver.mjs"
    )
    plan = runs.plan("4D")
    records = []
    for arm, version, jobs, prior in json.loads((root / "seal.json").read_bytes()):
        inputs = plan[arm]
        base = root / "bases/workshop_exit" / version
        before = entries(root / (arm + ".jsonl"))
        verify_bundle(base, version)
        require(
            digest(inputs) == jobs and digest(before) == prior, "different commitments"
        )
        rows = runs.stone_days.jobs(
            [*runs.stone_days.NODE, str(caller), str(base)], inputs, workers, 4
        )
        verify_bundle(base, version)
        records.append([arm, version, jobs, digest(rows)])
        print(arm, len(rows), flush=True)
        write(out / (arm + ".jsonl"), b"".join(encode(x) + b"\n" for x in rows))
    write(out / "seal.json", encode(records))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--mode", choices=["leave", "third", "hurt"], default="leave")
    a = p.parse_args()
    run(a.root.resolve(), a.out.resolve(), a.workers, a.mode)
