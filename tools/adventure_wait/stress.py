"""Change one fact at a known instant; compare the same interventions on the slow and fast paths."""

import json
import sys
from pathlib import Path

import compare
import quiet

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

HERE = Path(__file__).parent
CASES = ("signal", "observer", "wounded", "sight", "visibility", "pressure", "decision", "clock")


def run(base, out, guided):
    require(not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()), "new workspace")
    candidate = quiet.build(base, out)
    spec = compare.load(guided)[0]["spec"]
    jobs = [
        Job(
            k + "-" + kind,
            [
                "node",
                "--v8-pool-size=1",
                str(HERE / "controls.mjs"),
                str(pack),
                json.dumps(spec),
                k,
                kind,
            ],
            timeout=180,
            env={"CONTACT_CONTROL": "continue"},
        )
        for k in CASES
        for kind, pack in (("normal", base), ("fast", candidate))
    ]
    samples = run_jobs(jobs, 16)
    notes = []
    for label, a, b in zip(CASES, samples[::2], samples[1::2], strict=True):
        for q in (a, b):
            require(
                q.exitcode == 0 and not q.stdout_truncated and not q.timed_out,
                (q.key, q.stderr.decode(errors="replace")[-510:]),
            )
        x, y = [json.loads(r.stdout) for r in (a, b)]
        require(
            x["main"] == y["main"] and x["counts"] == y["counts"] and y["label"] == label,
            (label, x, y),
        )
        require(
            y["stats"]["merged"]
            and all(not (start < 4799 <= stop) for start, stop, *_ in y["stats"]["spans"]),
            label,
        )
        print(label, y["counts"], y["stats"]["merged"], flush=True)
        notes.append({**y, "engine": candidate.name})
    (out / "out.json").write_bytes(encode(notes))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]))
