"""Register actual decisions before the paired runs. No results are loaded here."""

import argparse
import json
from itertools import product
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import table_edition as source
from . import table_reserve as reaction
from . import table_trials as table
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode, verify_bundle

STYLES = ("cautious", "regular", "bold")
ORDERS = tuple(product(("respond", "appointment"), STYLES))
PRIMARY = ("respond", "regular")
FOES = ("spend", "reserve")
LIMITS = (75, 85, 90, 95)
TARGETS = (70, 75, 80, 85)
BLOCKS = (
    ("calibration", table.CONFIRMATION[0], 64),
    ("first", 51738001, 128),
    ("second", 53156101, 128),
    ("blocked", 55438001, 4),
)
BLOODIED = {
    "5etools-src": "849e509695afbfdfbcead845c7494b70b794350d6812ada1fdba1e32a8b8f3bc",
    "5etools-cn": "065fcc5be7b2af2c74719085c99f9b4db86b272fecf4fbef828690cb91b13999",
}


def signed_inputs():
    for tree, pin in BLOODIED.items():
        record = json.loads(
            (ROOT / tree / "data/conditionsdiseases.json").read_bytes()
        )["status"][0]
        require(
            record["source"] == "XPHB" and digest(record) == pin,
            "changed personal condition",
        )
    return BLOODIED


def inputs(pilot=False):
    used = {q["seed"] for q in table.inputs()}
    seen = set()
    for cohort, start, count in BLOCKS:
        for seed in range(start, start + (1 if pilot else count)):
            require(
                seed not in seen and (seed not in used or cohort == "calibration"),
                "overlapping openings",
            )
            seen.add(seed)
            for layout, foe, control in product(("near", "apart"), FOES, (False, True)):
                yield {
                    "day": "4D",
                    "mode": "straight",
                    "seed": seed,
                    "block": cohort,
                    "layout": layout,
                    "enemy": foe,
                    "plan": "mass",
                    "control": control,
                    "blocked": cohort == "blocked",
                }


def policy():
    return [{**table.briefing(name), "style": style} for name, style in ORDERS]


def scripts():
    files = source.scripts()
    src = files["table.mjs"].decode()
    changes = [
        (
            "import {assist,act,agreement,leaveAfter} from './table_policy.mjs';",
            "import {assist,decide,agreement,leaveAfter,deadline} from './frontier_policy.mjs';",
        ),
        ("const orders = [],", "const choices = []; const orders = [],"),
        (
            "const decision=act(prior,{round:t.round,",
            """const self=h.party.actors.find(m=>m.id===id).actor;
    const view={round:t.round,""",
        ),
        (
            "work:!!spell,vessel:!!find('dagger-body')});",
            """work:!!spell,vessel:!!find('dagger-body')};
    const decision=decide(prior,view,self.hp*2<=self.p.hp);
    choices.push([id,orders.length,self.hp,self.p.hp,view,decision]);""",
        ),
        (
            "return { observation, points, statuses };",
            "return { observation, points, statuses, choices };",
        ),
        (
            "points.find(p=>p.t===3)",
            "points.find(p=>p.t===deadline(briefings[i].style))",
        ),
    ]
    for a, b in changes:
        require(src.count(a) == 1, "different observation seam")
        src = src.replace(a, b)
    files["table.mjs"] = src.encode()
    files["frontier_policy.mjs"] = (HERE / "frontier_policy.mjs").read_bytes()
    return files


def contract(pilot=False):
    return {
        "rankEligible": False,
        "pilot": pilot,
        "calls": digest(list(inputs(pilot))),
        "primary": list(PRIMARY),
        "decisions": policy(),
        "limits": list(LIMITS),
        "targets": list(TARGETS),
        "bloodied": signed_inputs(),
        "scripts": {n: sha(v) for n, v in scripts().items()},
        "drivers": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "frontier_trials.py",
                "table_edition.py",
                "table_reserve.py",
                "table_trials.py",
                "draw_jobs.mjs",
            )
        },
    }


def validate(q, row, version):
    require(
        row["rankEligible"] is False
        and row["input"] == q
        and row["edition"] == version
        and len(row["result"]) == len(ORDERS),
        "wrong crew or incomplete plans",
    )
    return digest(row)


def run(root, workers, pilot):
    require(not root.is_relative_to(ROOT), "external directory required")
    dest = root / ("pilot" if pilot else "series")
    dest.mkdir(parents=True, exist_ok=True)
    header = contract(pilot)
    keep = table.draws.keep
    keep(dest / "plan.json", encode(header))
    for k, v in scripts().items():
        keep(dest / k, v)
    main = source.build(root / "work")
    teams = {
        "spend": main,
        "reserve": {k: reaction.reserve(p) for k, p in main.items()},
    }
    keep(
        dest / "editions.json",
        encode({n: [b[False].name, b[True].name] for n, b in teams.items()}),
    )
    queue = list(inputs(pilot))
    receipts = []
    print("opening", len(queue), digest(header), flush=True)
    for i in range(0, len(queue), 64):
        jobs = []
        todo = []
        for q in queue[i : i + 64]:
            path = teams[q["enemy"]][q["control"]]
            token = digest(q)
            final = dest / (token + ".json.gz")
            tmp = dest / (token + ".part")
            todo.append((q, path.name, tmp, final))
            if final.exists() or tmp.exists():
                continue
            req = [{**q, "briefings": policy(), "where": str(tmp)}]
            jobs.append(
                Job(
                    token,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(dest / "table.mjs"),
                        str(path),
                        json.dumps(req),
                    ],
                    timeout=180,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
        if jobs:
            for r in run_jobs(jobs, workers):
                require(
                    not r.error and not r.timed_out and r.exitcode == 0,
                    r.key + " " + r.stderr.decode(errors="replace")[-1000:],
                )
        for q, key, tmp, final in todo:
            item = table.draws.old.load(final if final.exists() else tmp)
            receipts.append(validate(q, item, key))
            if not final.exists():
                tmp.replace(final)
        print("verified", len(receipts), flush=True)
    for sides in teams.values():
        for p in sides.values():
            verify_bundle(p, p.name)
    keep(dest / "complete.json", encode({"plan": digest(header), "records": receipts}))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("work", type=Path)
    a.add_argument("--workers", type=int, default=1)
    a.add_argument("--pilot", action="store_true")
    opts = a.parse_args()
    run(opts.work.resolve(), opts.workers, opts.pilot)
