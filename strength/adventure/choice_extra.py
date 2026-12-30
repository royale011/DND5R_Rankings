"""Independent repeat of the observed crossings, plus a one-position capability check.

Do not retroactively enter this targeted substitution in the default.
"""

import json
import sys
from pathlib import Path

from ..physical_workers import Job, run_jobs
from ..storage import ROOT
from . import choice_catalog as catalogue
from . import choice_days as trial
from .chain_catalog import require
from .validation import digest

SAMPLES = 4096
SEEDS = (97130011, 97130023)
LEVELS = (1, 2, 3, 5, 6, 7, 8, 9, 10, 13)
ALTERNATE = "Wizard/pressure/alternative"


def missile(level):
    selection = catalogue.request(("Wizard", "pressure", "cage"), level)
    selection["growth"][0] = [
        "Magic Missile|XPHB" if n == "Sleep|XPHB" else n for n in selection["growth"][0]
    ]
    # Only change which spell occupies that position. Once it is no
    # longer normally prepared, do not reinsert it by dropping another.
    selection["prepared"] = sorted("Magic Missile" if k == "Sleep" else k for k in selection["prepared"])
    require(selection["growth"][0].count("Magic Missile|XPHB") == 1, "ordinary path changed")
    return selection


def run(parent, books, level):
    packet = catalogue.inputs.produce("Wizard", level)
    new = catalogue.wizard_growth.select_base(packet, 0, 0)(**missile(level))
    raw = json.loads((books / f"{level}.json").read_bytes())
    reference = new["sourcePacket"]["profile"]
    raw[ALTERNATE] = {"profile": reference, "active": digest(reference)}
    env = trial.base(parent, level, trial.N, ())
    env["samples"] = SAMPLES
    for i, job in enumerate(env["jobs"]):
        job["seed"] = SEEDS[i % 2]
    cache = {}
    scores = {}
    for name, row in sorted(raw.items()):
        addr = row["active"]
        if addr not in cache:
            cache[addr] = trial.solve(parent, env, name.split("/")[0], row["profile"], packet["world"])
        scores[name] = cache[addr]
    return {
        "level": level,
        "samples": SAMPLES,
        "measured": len(cache),
        "evidence": scores,
        "alternative": new["sourcePacketSha256"],
        "prepared": new["sourcePacket"]["ordinaryPrepared"],
    }


def main(parent, books, dest, n):
    require(1 <= n <= 16 and not dest.resolve().is_relative_to(ROOT.resolve()), "cache location")
    dest.mkdir()
    jobs = [
        Job(
            str(lv),
            (
                sys.executable,
                "-B",
                "-m",
                "strength.adventure.choice_extra",
                "part",
                str(parent),
                str(books),
                str(dest),
                str(lv),
            ),
            timeout=1800,
        )
        for lv in reversed(LEVELS)
    ]
    for job in run_jobs(jobs, n):
        require(job.exitcode == 0 and not job.error and not job.timed_out, str(job.stderr[-930:]))
        print(job.key, flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "part":
        parent, books, dest = map(Path, sys.argv[2:5])
        level = int(sys.argv[5])
        (dest / f"{level}.json").write_bytes(trial.old.encode(run(parent, books, level)))
    else:
        main(*map(Path, sys.argv[1:4]), int(sys.argv[4]))
