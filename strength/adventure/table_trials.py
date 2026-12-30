"""Select on table information. Commit every explicit appointment before scoring either team."""

import argparse
import json
from itertools import product
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import draw_trials as draws
from . import passage_choices as previous
from . import table_edition as edition
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle

PLANS = ("respond", "appointment", "late", "hold", "checkFirst", "unknown")


def briefing(name):
    require(name in PLANS, "unregistered plan")
    return {
        "recognized": name != "unknown",
        "coordination": name in ("appointment", "late"),
        "waitRounds": {"appointment": 1, "late": 2}.get(name, 0),
        "hold": name == "hold",
        "firstAid": name == "checkFirst",
    }


CONFIRMATION = (42631401, 43990151, 45136701, 46791201)


def inputs(pilot=False):
    for cohort, first, size in [
        ("prior", previous.FIRST[0], 16),
        ("newA", 34380701, 32),
        ("newB", 35421701, 32),
        ("closed", 36500501, 4),
        *((f"test{i+1}", start, 64) for i, start in enumerate(CONFIRMATION)),
    ]:
        for seed, layout, control in product(
            range(first, first + (1 if pilot else size)),
            ("near", "apart"),
            (False, True),
        ):
            yield {
                "day": "4D",
                "mode": "straight",
                "cohort": cohort,
                "seed": seed,
                "layout": layout,
                "control": control,
                "plan": "mass",
                "blocked": cohort == "closed",
            }


def schedule(pilot):
    return {
        "rankEligible": False,
        "calls": digest(list(inputs(pilot))),
        "plans": {k: briefing(k) for k in PLANS},
        "pilot": pilot,
        "files": {n: sha(b) for n, b in edition.scripts().items()},
        "builders": {
            k: sha((HERE / k).read_bytes())
            for k in ("table_edition.py", "table_trials.py", "draw_jobs.mjs")
        },
    }


def validate(q, record, version):
    require(
        not record["rankEligible"]
        and record["input"] == q
        and record["edition"] == version
        and len(record["result"]) == len(PLANS),
        "different roles or orders",
    )
    return digest(record)


def play(root, workers, pilot):
    require(not root.is_relative_to(ROOT), "need an isolated directory")
    label = schedule(pilot)
    dest = root / ("sample" if pilot else "actions")
    dest.mkdir(parents=True, exist_ok=True)
    draws.keep(dest / "plan.json", encode(label))
    for n, b in edition.scripts().items():
        draws.keep(dest / n, b)
    teams = edition.build(root / "bases")
    draws.keep(dest / "teams.json", encode([teams[c].name for c in (False, True)]))
    batch = list(inputs(pilot))
    receipts = []
    print(len(batch), digest(label), flush=True)
    for i in range(0, len(batch), 64):
        todo = []
        rows = []
        for q in batch[i : i + 64]:
            home = teams[q["control"]]
            k = digest(q)
            path = dest / (k + ".json.gz")
            part = dest / (k + ".part")
            rows.append((q, path, part, home.name))
            if path.exists() or part.exists():
                continue
            req = [{**q, "briefings": [briefing(n) for n in PLANS], "where": str(part)}]
            todo.append(
                Job(
                    k,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(dest / "table.mjs"),
                        str(home),
                        json.dumps(req),
                    ],
                    env={"UV_THREADPOOL_SIZE": "1"},
                    timeout=200,
                )
            )
        if todo:
            for r in run_jobs(todo, workers):
                require(
                    r.exitcode == 0 and not r.error and not r.timed_out,
                    r.key + " " + r.stderr.decode(errors="replace")[-1200:],
                )
        for q, path, part, v in rows:
            x = draws.old.load(path if path.exists() else part)
            receipts.append(validate(q, x, v))
            if not path.exists():
                part.replace(path)
        print("verified", len(receipts), flush=True)
    for home in teams.values():
        verify_bundle(home, home.name)
    draws.keep(
        dest / "complete.json", encode({"plan": digest(label), "records": receipts})
    )


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("root", type=Path)
    arg.add_argument("--pilot", action="store_true")
    arg.add_argument("--workers", type=int, default=1)
    opts = arg.parse_args()
    play(opts.root.resolve(), opts.workers, opts.pilot)
