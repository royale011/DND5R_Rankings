"""Resource history changes and mirrored decisions with the same opening."""

import sys
from pathlib import Path

import ledger
import matrix
import play
from assemble import edit

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs


def run(work, out):
    ledger.check_space(out)
    out.mkdir(parents=True)
    rows = play.read(work / "catalog.json")
    for day, number, label in [("3A", 1, "one"), ("4C", 0, "empty"), ("4C", 1, "last")]:
        loc = out / label
        loc.mkdir()
        script = loc / "history.mjs"
        src = (work / "observers" / (day + ".mjs")).read_text()
        old = (
            "delta.begin(job.mode,seed,12);" if day == "3A" else "delta.begin(mode,q.seed,12,die);"
        )
        script.write_text(edit(src, old, old.replace("12", str(number))))
        # In the depleted control no new psi die can be rolled. Use every d20.
        # In the one-die stress test compare all 12 faces for each opening.
        raw = [
            (i, m, f, ledger.file(loc, i, m, f))
            for i, m, f in matrix.tests(rows, day, "team")
            if number or f == 1
        ]
        calls = play.jobs(work, rows, raw)
        checked = run_jobs(
            [
                Job(c.key, [c.argv[0], c.argv[1], str(script), *c.argv[3:]], env=c.env, timeout=240)
                for c in calls
            ],
            16,
        )
        require(
            all(not (q.error or q.timed_out or q.exitcode or q.stdout_truncated) for q in checked),
            [s.stderr.decode()[:380] for s in checked if s.exitcode][:1],
        )
        result = []
        for i, m, f, p in raw:
            live = play.data(p)
            j = live["journal"]
            require(
                j["initial"] == number and j["remaining"] >= 0 and j["mode"] == "team",
                "unbacked use",
            )
            ledger.validate(j)
            if day == "4C":
                k = "team" if number else "parent"
                ref = play.data(ledger.file(work / "bridge" / k, i, k, f))
                require(ledger.identify(ref) == ledger.identify(live), "speaker or die drift")
            result.append([i, f, ledger.identify(live), digest(j)])
        (loc / "index.json").write_bytes(encode(result))
        print(day, label, len(result), flush=True)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:3]))
