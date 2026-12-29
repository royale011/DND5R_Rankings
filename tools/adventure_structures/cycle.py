"""Wall clock from two staged source trees to a verified, non-publishable board.
The original 100 level records and repaired reference exist at entry.
Execute from the unchanged parent. The staged revision differs by UA alone.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import drill
import shadow
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.storage import ROOT


def act(base, source, old, repaired, clean, work):
    require(
        work.resolve().is_relative_to("/tmp")
        and source.resolve().is_relative_to("/tmp"),
        "temporary run",
    )
    require(work != source and not work.exists(), "fresh output directory")
    work.mkdir()
    begin = time.perf_counter()
    times = {}

    def step(name):
        tick = time.perf_counter()
        times[name] = tick - begin - sum(times.values())

    def commit(path):
        return subprocess.check_output(
            ["git", "-C", str(path), "rev-parse", "HEAD"], text=True
        ).strip()

    sources = {}
    for name in (
        "5etools-cn",
        "5etools-src",
        "DND5e_chm",
        "5etools-homebrew",
        "5etools-unearthed-arcana",
    ):
        versions = [commit(r / name) for r in (ROOT, source)]
        sources[name] = versions
        require(
            (versions[0] != versions[1]) == (name == "5etools-unearthed-arcana"),
            "do not conflate publications",
        )
    require(
        sources["5etools-unearthed-arcana"]
        == [
            "7c93aee12ef49937c09aa9a6a76c2199d0f142f1",
            "1b8d635f0bea408fd2a6a32b36def70f7a5b778e",
        ],
        "changed UA",
    )
    step("source")

    def invoke(tool, *args):
        subprocess.run(
            [
                sys.executable,
                "-B",
                str(Path(__file__).resolve().parent / tool),
                *map(str, args),
            ],
            cwd=source,
            env=dict(
                os.environ,
                PYTHONPATH=os.pathsep.join(
                    [str(source), str(source / "tools/adventure_panel")]
                ),
            ),
            timeout=1800,
            check=True,
        )

    invoke("locate.py", work / "inputs.json")
    step("detectAndInspect")
    invoke("drill.py", "increment", work / "delta")
    step("recalculate")
    drill.verify(old, repaired, work / "delta", clean, work / "result.json")
    step("auditAgainstFull")
    shadow.compare(base, [old, repaired, work / "delta", clean], work / "board.json")
    step("projectAndCheck")
    details = json.loads((work / "board.json").read_bytes())
    keep = {
        "rankEligible": False,
        "inputs": sources,
        "times": times,
        "wall": time.perf_counter() - begin,
        "replacements": details["passes"][2]["replacements"],
        "boardProof": details["passes"][2]["proof"],
    }
    (work / "elapsed.json").write_bytes(encode(keep))
    print(keep, flush=True)


if __name__ == "__main__":
    act(*map(Path, sys.argv[1:]))
