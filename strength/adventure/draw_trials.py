"""Two matched controls. A discarded draw is a measurement check, not an extra game action."""

import argparse
import json
from itertools import product
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_follow as later
from . import aftermath_trials as old
from . import draw_edition as edition
from .field_profiles import require
from .grid_policy import MODES
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

ARMS = ("shared", "shift", "separate", "placebo")
PLANS = {"2A": ("aid", "fallBack"), "4A": ("usual", "care")}
STARTS = {
    "2A": (21146101, 21679201, 31260801, 31912101),
    "4A": (23146101, 23679201, 32550401, 33927101),
}
SIZE = {"2A": 8, "4A": 16}


def inputs(day, pilot=False):
    for index, first in enumerate(STARTS[day][:1] if pilot else STARTS[day]):
        for n, plan, mode, control in product(
            range(1 if pilot else SIZE[day]), PLANS[day], MODES, (False, True)
        ):
            q = {
                "day": day,
                "seed": first + n,
                "plan": plan,
                "control": control,
                "mode": mode,
                "block": index,
            }
            if day == "2A":
                q["until"] = 144
            else:
                q["opening"] = "mass"
            yield q


def scripts():
    body = later.extend().decode()
    child = "aftermath_crown_probe.mjs"
    tower = (HERE / child).read_text(encoding="utf-8")
    stamp = """    words:(await load('adventure/draw_scopes')).ledger(h.day),\n    end: state(h),"""
    require(
        body.count("    end: state(h),") == tower.count("    end: state(h),") == 1,
        "different observer",
    )
    return {
        "run.mjs": body.replace("    end: state(h),", stamp).encode(),
        child: tower.replace("    end: state(h),", stamp).encode(),
    }


def address(q):
    return q["mode"], q["plan"], q["control"]


def contract(day, pilot):
    return {
        "day": day,
        "pilot": pilot,
        "rankEligible": False,
        "arms": list(ARMS),
        "jobs": digest(list(inputs(day, pilot))),
        "sources": {
            n: sha((HERE / n).read_bytes())
            for n in ("draw_trials.py", "draw_edition.py", "draw_scopes.mjs")
        },
        "runner": {n: sha(v) for n, v in scripts().items()},
    }


def keep(path, body):
    if not path.exists():
        write(path, body)
    require(path.read_bytes() == body, "different study")


def read(q, arm, item, version):
    require(
        item["input"] == {**q, "arm": arm}
        and item["edition"] == version
        and item["rankEligible"] is False
        and item["observation"]["words"],
        "unmatched observation",
    )
    return digest(item)


def run(root, day, workers, pilot):
    require(not root.is_relative_to(ROOT), "use external work space")
    batch = list(inputs(day, pilot))
    dest = root / (day + ("-pilot" if pilot else ""))
    dest.mkdir(parents=True, exist_ok=True)
    label = contract(day, pilot)
    keep(dest / "plan.json", encode(label))
    for name, data in scripts().items():
        keep(dest / name, data)
    versions = {
        key: edition.build(root / "bases", day, *key)
        for key in sorted({address(q) for q in batch})
    }
    keep(dest / "programs.json", encode([[*k, p.name] for k, p in versions.items()]))
    print(day, len(batch), digest(label), flush=True)
    seals = []
    for i in range(0, len(batch), 12):
        jobs = []
        parts = []
        for q, arm in product(batch[i : i + 12], ARMS):
            folder = versions[address(q)]
            k = digest({**q, "arm": arm})
            path = dest / (k + ".json.gz")
            part = dest / (k + ".part")
            parts.append((q, arm, folder, path, part))
            if not path.exists() and not part.exists():
                payload = [{**q, "arm": arm, "where": str(part)}]
                jobs.append(
                    Job(
                        k,
                        [
                            "node",
                            "--v8-pool-size=1",
                            str(dest / "run.mjs"),
                            str(folder),
                            day,
                            json.dumps(payload),
                        ],
                        timeout=180,
                        env={
                            "UV_THREADPOOL_SIZE": "1",
                            "DRAW_RULE": (
                                "separate"
                                if arm in ("separate", "placebo")
                                else "shared"
                            ),
                            "DRAW_CHECK": (
                                "discard" if arm in ("placebo", "shift") else "clean"
                            ),
                        },
                    )
                )
        if jobs:
            for r in run_jobs(jobs, workers):
                require(
                    r.exitcode == 0 and not r.error and not r.timed_out,
                    "fault " + r.key + " " + r.stderr.decode(errors="replace")[-1500:],
                )
        for q, arm, folder, path, part in parts:
            item = old.load(path if path.exists() else part)
            seals.append(read(q, arm, item, folder.name))
            if not path.exists():
                part.replace(path)
        print("receipts", len(seals), flush=True)
    for folder in versions.values():
        verify_bundle(folder, folder.name)
    keep(dest / "complete.json", encode({"plan": digest(label), "runs": seals}))


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("root", type=Path)
    arg.add_argument("day", choices=PLANS)
    arg.add_argument("--pilot", action="store_true")
    arg.add_argument("--workers", type=int, default=1)
    a = arg.parse_args()
    run(a.root.resolve(), a.day, a.workers, a.pilot)
