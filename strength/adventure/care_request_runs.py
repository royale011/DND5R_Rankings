"""Independent alternatives. These are conditional replays, never a distribution of DM preferences."""

import gzip
import json
import sys
from pathlib import Path

from strength.adventure import den_reentry_aid as care
from strength.adventure import den_reentry_choice as choice
from strength.adventure import den_reentry_short as short
from strength.adventure import mouth_runs as parent
from strength.adventure.chain_catalog import require
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import care_request_edition as edition


def policy(consent="offer", seat="second", use="rescue", move=True, share=False):
    return {"consent": consent, "seat": seat, "use": use, "move": move, "share": share}


POLICIES = {
    "decline": policy("decline"),
    "shown": policy("show"),
    "here": policy("local"),
    "hostile": policy("hostile"),
    "indifferent": policy("indifferent"),
    "carry": policy(),
    "only": policy(move=False),
    "keep": policy(use="keep"),
    "front": policy(seat="front"),
    "tail": policy(seat="last"),
    "early": policy(use="early"),
    "share": policy(share=True),
}


def tasks(seed, previous, root):
    for row, folder, first, control in choice.cases(
        seed, previous, previous / "decision"
    ):
        sealed = edition.program(folder, root)
        prior = json.loads(gzip.decompress(control.read_bytes()))
        for test, x in first.items():
            file = root / "results" / sealed.name / row["leaf"] / (test + ".gz")
            yield row, sealed, test, x, prior[test], file


def remainder(seed, previous, root):
    overlay = {
        row["leaf"]: json.loads(gzip.decompress(path.read_bytes()))
        for row, _, _, path in care.selections(previous, "short", previous / "rescue")
    }
    for row, old, folder, raw in short.teams(seed, previous / "short"):
        if len(next(t["ids"] for t in old["trace"] if t["type"] == "leg")) == 4:
            continue
        source = choice.edition(folder, previous / "decision")
        sealed = edition.program(source, root)
        baseline = json.loads(gzip.decompress(raw.read_bytes()))
        baseline.update(overlay.get(row["leaf"], {}))
        for key, x in baseline.items():
            if key.startswith(("quiet-", "volunteer-")):
                yield (
                    row,
                    sealed,
                    key,
                    x,
                    x,
                    root / "results" / sealed.name / row["leaf"] / (key + ".gz"),
                )


def launch(seed, prior, root, n, pilot=False):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external workers",
    )
    jobs = []
    import itertools

    for v, folder, key, x, _, dest in itertools.chain(
        tasks(seed, prior, root), remainder(seed, prior, root)
    ):
        main = len(next(t["ids"] for t in x["trace"] if t["type"] == "leg")) == 4
        if pilot and not main:
            continue
        plans = POLICIES if main else {"hostile": POLICIES["hostile"]}
        if pilot and not key.endswith(("-1", "-4")):
            continue
        if dest.exists():
            require(
                json.loads(gzip.decompress(dest.read_bytes())).keys() == plans.keys(),
                "incomplete run",
            )
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        args = {"q": x["q"], "file": str(dest), "arms": plans}
        cmd = [
            *parent.base.cap.runner.source.stone_days.NODE,
            str(folder / parent.base.cap.runner.source.HARNESS),
            str(folder),
            "event",
            json.dumps([args]),
        ]
        jobs.append(
            Job(v["leaf"] + key, cmd, timeout=480, env={"UV_THREADPOOL_SIZE": "1"})
        )
    print("replays", len(jobs), flush=True)
    failed = 0
    for result in run_jobs(jobs, n):
        if (
            result.error
            or result.timed_out
            or result.exitcode
            or result.stdout_truncated
        ):
            if failed < 2:
                print(
                    result.key,
                    result.stderr.decode(errors="replace")[:1500],
                    flush=True,
                )
            failed += 1
    require(failed == 0, f"{failed} incomplete")
    print("ok", flush=True)


if __name__ == "__main__":
    launch(*(Path(p) for p in sys.argv[1:4]), int(sys.argv[4]), "pilot" in sys.argv)
