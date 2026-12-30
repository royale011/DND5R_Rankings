"""Repeat with window-specific streams. Do not change an old result or infer one side from the other."""

import argparse
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as edition
from . import passage_trials as run
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle

ARMS = ("without", "with")
NEW = tuple(range(27380501, 27380533))


def inputs():
    for q in run.trials.requests():
        if q["cohort"] in ("validation", "blocked"):
            yield q
    for seed in NEW:
        for plan in run.trials.PLANS:
            for layout in run.trials.LAYOUTS:
                for control in (False, True):
                    yield {
                        "day": "4D",
                        "seed": seed,
                        "mode": "straight",
                        "layout": layout,
                        "plan": plan,
                        "control": control,
                        "cohort": "new",
                        "blocked": False,
                    }


def build(base, arm):
    require(arm in ARMS, "unknown control")
    files = edition.files(base)
    files["passage_windows.mjs"] = (HERE / "passage_windows.mjs").read_bytes()
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "import {feature} from",
                "import {windows} from './passage_windows.mjs';\nimport {feature} from",
            ),
            (
                "const bonus=feature(seed,source.dice);",
                "const enterWindow=windows(seed,c.dice);\n  const bonus="
                + ("feature(seed,source.dice);" if arm == "with" else "()=>[];"),
            ),
            (
                "function prepareTurn(){",
                """function prepareTurn(){
    logAt('initiative-dice',{id:owner(),slot:enterWindow(round,owner())});""",
            ),
        ],
    )
    return edition.seal(base.parent, files)


def contract():
    batch = list(inputs())
    require(len(batch) == len({digest(q) for q in batch}) == 800, "missing pair")
    return {
        "caller": sha(Path(__file__).read_bytes()),
        "window": sha((HERE / "passage_windows.mjs").read_bytes()),
        "arms": list(ARMS),
        "trial": run.contract([(q, run.LAST) for q in batch], True),
    }


def register(root, workers):
    require(not root.is_relative_to(ROOT), "external directory required")
    root.mkdir(parents=True, exist_ok=True)
    label = contract()
    run.keep(root / "index.json", encode(label))
    for n, b in run.scripts(True).items():
        run.keep(root / n, b)
    parents = {k: run.child.apply(v) for k, v in run.trials.materialize(root).items()}
    bundles = {(a, *k): build(v, a) for a in ARMS for k, v in parents.items()}
    run.keep(
        root / "editions.json",
        encode([[*k, v.name] for k, v in sorted(bundles.items())]),
    )
    batch = list(inputs())
    print(len(batch), digest(label), flush=True)
    pins = []
    for i in range(0, len(batch), 32):
        jobs = []
        waiting = []
        for q in batch[i : i + 32]:
            for arm in ARMS:
                rootname = arm + "-" + digest(q)
                folder = bundles[arm, *run.trials.address(q)]
                path = root / (rootname + ".json.gz")
                tmp = root / (rootname + ".part")
                waiting.append((path, tmp, q, folder.name))
                if path.exists() or tmp.exists():
                    continue
                payload = [{**q, "probes": run.LAST, "where": str(tmp)}]
                jobs.append(
                    Job(
                        rootname,
                        [
                            "node",
                            "--v8-pool-size=1",
                            str(root / "passage_replay.mjs"),
                            str(folder),
                            json.dumps(payload),
                        ],
                        env={"UV_THREADPOOL_SIZE": "1"},
                        timeout=150,
                    )
                )
        if jobs:
            for r in run_jobs(jobs, workers):
                require(
                    r.exitcode == 0
                    and not r.error
                    and not r.timed_out
                    and not r.stdout_truncated,
                    "failed " + r.key + " " + r.stderr.decode(errors="replace")[-720:],
                )
        for path, tmp, q, version in waiting:
            data = run.trials.previous.load(path if path.exists() else tmp)
            pins.append(run.validate(q, run.LAST, data, version))
            if not path.exists():
                tmp.replace(path)
        print("matched", len(pins) // 2, flush=True)
    for folder in bundles.values():
        verify_bundle(folder, folder.name)
    run.keep(root / "complete.json", encode({"index": digest(label), "runs": pins}))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("work", type=Path)
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args()
    register(args.work.resolve(), args.workers)
