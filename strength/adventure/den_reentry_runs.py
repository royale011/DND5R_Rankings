"""A complete matched return can only start from a certified 1A departure."""

import gzip
import json
import sys
from collections import Counter
from pathlib import Path

from strength.adventure import captive_report
from strength.adventure import junction_revisit as initial
from strength.adventure import mouth_report as proof
from strength.adventure import mouth_runs as parent
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, verify_bundle
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import den_reentry_hooks as hooks

CASES = {
    "confirm": {},
    "tell": {"told": True},
    "bypass": {"direct": True},
    "picket": {"picket": True},
    "pool": {"pool": True},
    "ready": {"prepared": True},
    "relay": {"relay": True},
    "stairs": {"path": "stairs"},
    "press": {"path": "stairs", "insist": True},
}


def original(home):
    names = {(v["group"], v["leaf"]): v["version"] for v in proof.rows("cases")}
    for t in captive_report.data(initial.PUBLIC / "routes.csv.gz"):
        if not int(t["window"]):
            continue
        g, k = t["group"], t["leaf"]
        code = names[g, k]
        yield (
            t,
            home / "programs" / code,
            parent.filename(home, g, home / "programs" / code, k),
        )


def program(root, source):
    tool = parent.base.cap.old.road.old
    verify_bundle(source, source.name)
    files = tool.opened(source)
    hooks.install(files)
    (root / "programs").mkdir(parents=True, exist_ok=True)
    return tool.seal(root / "programs", files)


def packages(home, root, scope):
    cache = {}
    for t, origin, path in original(home):
        if scope != "all" and t["mode"] not in scope.split(","):
            continue
        key = t["leaf"]
        if origin not in cache:
            cache[origin] = program(root, origin)
        folder = cache[origin]
        row = json.loads(gzip.decompress(path.read_bytes()))[t["mode"]]
        require(digest(row) == t["archive"], "changed original")
        dest = root / "results" / folder.name / t["mode"] / (key + ".gz")
        yield t, row, folder, dest


SHARED = ("listen", "noise", "correct", "react")
REPEAT = ("confirm", "picket", "stairs", "bypass", "ready", "press")


def roster(mode):
    # One pre-existing exposure. No variants have multiple in-game visits.
    n = 8 if mode in SHARED else 1
    return {
        f"{k}-{j}": spec | {"repeat": j}
        for k, spec in CASES.items()
        if mode == "listen" or k == "confirm"
        for j in range(1, (n if k in REPEAT else 1) + 1)
    }


def launch(home, root, n):
    require(1 <= n <= 16 and not root.resolve().is_relative_to(ROOT), "external")
    initial.verified()
    proof.verified()
    jobs = []
    used = Counter()
    for t, x, folder, file in packages(home, root, "all"):
        used[t["level"], t["side"], t["grid"]] += 1
        plans = roster(t["mode"])
        if file.exists():
            have = json.loads(gzip.decompress(file.read_bytes()))
            require(set(have) == set(plans), "different arms")
            continue
        file.parent.mkdir(parents=True, exist_ok=True)
        args = {"file": str(file), "q": x["q"], "arms": plans}
        cmd = [
            *parent.base.cap.runner.source.stone_days.NODE,
            str(folder / parent.base.cap.runner.source.HARNESS),
            str(folder),
            "event",
            json.dumps([args]),
        ]
        jobs.append(
            Job(
                t["mode"] + t["leaf"], cmd, timeout=520, env={"UV_THREADPOOL_SIZE": "1"}
            )
        )
    print(len(jobs), dict(used), flush=True)
    jobs.sort(key=lambda job: (not job.key.startswith("listen"), job.key))
    for i in range(0, len(jobs), 64):
        failed = 0
        for v in run_jobs(jobs[i : i + 64], n):
            if v.error or v.timed_out or v.exitcode or v.stdout_truncated:
                print(
                    v.key, v.error, v.stderr.decode(errors="replace")[:1360], flush=True
                )
                failed += 1
        print(min(len(jobs), i + 64), len(jobs), "failures", failed, flush=True)
    require(
        all(path.is_file() for _, _, _, path in packages(home, root, "all")),
        "missing replay",
    )


if __name__ == "__main__":
    home, root, n = sys.argv[1:]
    launch(Path(home), Path(root), int(n))
