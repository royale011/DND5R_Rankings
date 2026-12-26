"""Reconstruct the eight selected regressions from the turn-only control (not a sample of frequency)."""

import argparse
import json
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import passage_audit
from . import table_cause as cause
from . import table_trials as t
from .decision_trials import table
from .draw_controls import xorshift
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode

EXAMPLES = (
    43990175,
    43990205,
    45136703,
    45136707,
    45136733,
    45136750,
    46791220,
    46791246,
)


def native_faces(seed):
    n = passage_audit.slot(seed, 3, "warlock")
    n = (n ^ (n >> 16)) * 0x85EBCA6B & 0xFFFFFFFF
    n = (n ^ (n >> 13)) * 0xC2B2AE35 & 0xFFFFFFFF
    first = xorshift((n ^ (n >> 16)) or 1)
    return [1 + v * 20 // 2**32 for v in (first, xorshift(first))]


def original(root):
    # Record the symptom as a regression, without reusing the old scores.
    rows = []
    for q in cause.run.inputs():
        if not q["control"] or q["seed"] not in EXAMPLES:
            continue
        record = t.draws.old.load(root / "actions" / (digest(q) + ".json.gz"))
        require(
            record["input"] == q and record["rankEligible"] is False, "different case"
        )
        items = record["result"]
        rows.append(
            [
                q["seed"],
                record["edition"],
                *[items[t.PLANS.index(n)]["main"] for n in cause.run.PLANS],
            ]
        )
    return rows


def check(rows):
    require([x[0] for x in rows] == list(EXAMPLES), "missing historical example")
    log = [
        [
            "seed",
            "window1",
            "window2",
            "reaction",
            "immediateDispel",
            "heldDispel",
            "priorEdition",
        ]
    ]
    for seed, version, left, right in rows:
        a = left["observation"]
        b = right["observation"]
        require(
            cause.fork({"main": left}, {"main": right}) == "afterMiss",
            "different initial decision",
        )
        first, second = native_faces(seed)

        def checks(r):
            return [
                e["face"]
                for e in r["checks"]
                if e["actor"] == "warlock" and e["at"] == 18
            ]

        (reaction,) = [e[2] for e in a["reactions"] if e[3:] == ["warlock", 18]]
        require(
            reaction in ("countered", "save-succeeded")
            and checks(a) == ([] if reaction == "countered" else [second])
            and checks(b) == [first]
            and not a["objective"]["disabled"]
            and b["objective"]["disabled"],
            "not a reaction example",
        )
        require(
            any(
                e["type"] == "opportunity-attack"
                and e["id"] == "cleric"
                and e["at"] == 18
                and e["enemy"] == "Trobriand"
                for e in b["events"]
            ),
            "missing earlier reaction",
        )
        log.append(
            [
                seed,
                first,
                second,
                reaction,
                None if not checks(a) else second,
                first,
                version,
            ]
        )
    return {"window.csv": table(log), "window.json": encode(rows)}


def rerun(work):
    """Replay just the preselected fault cases with the legacy turn allocation."""
    require(not work.is_relative_to(ROOT), "external work directory required")
    work.mkdir(parents=True, exist_ok=True)
    for n, b in t.edition.scripts().items():
        t.draws.keep(work / n, b)
    teams = t.edition.build(work / "bases", separate=False)
    tasks = []
    (work / "actions").mkdir(exist_ok=True)
    for q in cause.run.inputs():
        if not q["control"] or q["seed"] not in EXAMPLES:
            continue
        target = work / "actions" / (digest(q) + ".json.gz")
        if not target.exists():
            params = [
                {
                    **q,
                    "where": str(target),
                    "briefings": [t.briefing(n) for n in t.PLANS],
                }
            ]
            tasks.append(
                Job(
                    str(q["seed"]),
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(work / "table.mjs"),
                        str(teams[True]),
                        json.dumps(params),
                    ],
                    timeout=120,
                    env={"UV_THREADPOOL_SIZE": "1"},
                )
            )
    if tasks:
        for r in run_jobs(tasks, 4):
            require(
                r.exitcode == 0 and not r.error and not r.timed_out,
                "window diagnostic failed",
            )
    rows = original(work)
    require(
        all(v == teams[True].name for _, v, _, _ in rows), "not the control edition"
    )
    return check(rows)


PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/window-20261215"


def verify(where=PUBLIC):
    cases = json.loads((where / "window.json").read_bytes())
    data = check(cases)
    require(
        set(data) == {p.name for p in where.iterdir()}
        and all((where / k).read_bytes() == b for k, b in data.items()),
        "different turn diagnostic",
    )
    return len(cases)


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("--generate", nargs=2, type=Path)
    opts = arg.parse_args()
    if opts.generate:
        work, out = opts.generate
        require(
            not out.resolve().is_relative_to(ROOT) and not out.exists(),
            "fresh output required",
        )
        for k, v in rerun(work.resolve()).items():
            write(out / k, v)
    else:
        print(verify())
