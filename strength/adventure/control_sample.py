"""Time the old public control suite from new directories. No new role is admitted."""

import gzip
import json
import sys
import time
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

CASES = (
    "Wizard/Abjurer/XPHB",
    "Fighter/Champion/XPHB",
    "Monk/Warrior of Mercy/XPHB",
    "Warlock/Fiend Patron/XPHB",
    "Barbarian/Path of the Berserker/XPHB",
    "Rogue/Assassin/XPHB",
    "Artificer/Alchemist/EFA",
    "Bard/College of Lore/XPHB",
    "Cleric/Life Domain/XPHB",
    "Druid/Circle of the Land/XPHB",
    "Paladin/Oath of Devotion/XPHB",
    "Ranger/Gloom Stalker/XPHB",
    "Sorcerer/Draconic Sorcery/XPHB",
)


def measure(work, n, keys=CASES):
    require(
        1 <= n <= 16
        and not work.exists()
        and not work.resolve().is_relative_to(ROOT.resolve()),
        "fresh external directory",
    )
    work.mkdir(parents=True)
    for key in keys:
        jobs = []
        for level in range(3, 21):
            folder = work / key.split("/")[0] / str(level)
            jobs.append(
                Job(
                    str(level),
                    [
                        sys.executable,
                        "-B",
                        "-m",
                        "strength.function.cold_control",
                        str(folder),
                        key,
                        str(level),
                    ],
                    timeout=1000,
                )
            )
        started = time.perf_counter()
        outputs = run_jobs(jobs, n)
        elapsed = time.perf_counter() - started
        checks = []
        for x in outputs:
            path = work / key.split("/")[0] / x.key
            require(
                x.exitcode == 0 and not x.error and not x.timed_out,
                x.stderr.decode(errors="replace")[-480:],
            )
            q = json.loads(gzip.decompress((path / "controlled.json.gz").read_bytes()))
            require(
                q["complete"]
                and q["identity"] == key
                and q["level"] == int(x.key)
                and len(q["outcomes"]) == 3
                and q["counts_per_seat"]
                == {"panel": 44, "ward": 32, "alarm": 24, "civil": 6, "joint": 36},
                "missing controls",
            )
            checks.append([int(x.key), round(x.elapsed, 6), digest(q)])
        trial = {
            "identity": key,
            "workers": n,
            "seconds": round(elapsed, 6),
            "cases": checks,
            "rankEligible": False,
        }
        (work / (key.split("/")[0] + ".json")).write_bytes(encode(trial))
        print(key, elapsed, flush=True)


if __name__ == "__main__":
    measure(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        CASES[int(sys.argv[3]) if len(sys.argv) > 3 else 0 :],
    )
