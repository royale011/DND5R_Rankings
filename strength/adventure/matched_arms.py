"""Common runner for one bounded set of probes. Keep measurement hooks local to each worker."""

import sys
from pathlib import Path
from unittest.mock import patch

from strength.adventure import protector_trials as paired
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs


def stamp(module):
    return [
        paired.stamp(),
        module.SHEETS,
        module.FEATURES,
        sha(Path(module.__file__).read_bytes()),
        sha(Path(__file__).read_bytes()),
        sha(Path(paired.core.rules.__file__).read_bytes()),
    ]


def execute(module, cfg, index):
    with patch.object(paired, "feature", module):
        return paired.run(cfg, index)


def main(module, argv):
    src, out = map(Path, argv[:2])
    n = int(argv[2])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(argv) == 3:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp(module)))
        jobs = [
            Job(
                str(k),
                [
                    sys.executable,
                    "-B",
                    module.__file__,
                    str(src),
                    str(out),
                    str(n),
                    str(k),
                ],
                timeout=6000,
            )
            for k in range(n)
        ]
        errors = [
            u.stderr.decode()[-1360:]
            for u in run_jobs(jobs, n)
            if u.exitcode or u.error or u.timed_out
        ]
        require(not errors, str(errors[:2]))
    else:
        cfg = paired.core.bridge.setup(src)
        for j in range(int(argv[3]), 572, n):
            value = encode(execute(module, cfg, j))
            (out / f"{j}.json").write_bytes(value)
