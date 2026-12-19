"""Check the personal-cue replays, reference seats and conditional outcomes."""

import argparse
import json
from pathlib import Path

from . import (
    approach_risk as watch,
    feedback_trials as scene,
    retreat_risk as risk,
    return_bounds,
    regroup_state,
    doorway_recheck,
    door_feedback,
    entry_recheck,
)
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode

EVIDENCE = ROOT / "docs/work-notes/adventure-policy-evidence/feedback-20261213"
PINS = {
    "feedback": "69f90cf74c9869ca2e6b54d2c1a98f7f9b97e540f43973b80d10c3867153b9fc",
    "watch": "b8b53dc33eecd4e91e70563ce8e27cd26c5f1cf48b14fbe2364268df8b30cf75",
    "retreat": "2fe02bae1e140ad83f5efc5d97740c3d127d2dce2b92bc98cbc3ae178a34811f",
    "recheck": "5c6b41b8961739c90d07b42332d91496697df03fc25c1734e48670df5298560e",
    "changes": "75edebb86cd05cf47fc3bcfda2a50f3095e62040d5ee100849c5f3f86ea55b16",
    "bounded": "5e35e2e58b65ad02c6850af2de7a06ac1f033851696051ce5094f44dfa7a0cbf",
    "open": "55f5273f54b80d84d37d92acacf92fee236673be306e4df2ef49bb752ff47153",
}


def code(program):
    require(
        all(sha((HERE / k).read_bytes()) == pin for k, pin in program.items()),
        "evidence code differs",
    )


def share(rows):
    return [
        r
        for r in rows
        if r["choice"] == "ordinary" and r["allOutside"] and not r["entrants"]
    ]


def verify(native=None, path=EVIDENCE):
    files = {}
    for k, pin in PINS.items():
        src = (path / (k + ".json")).read_bytes()
        require(sha(src) == pin, "different records " + k)
        files[k] = json.loads(src)
    prior = list(
        map(json.loads, (watch.EVIDENCE / "respite.jsonl").read_bytes().splitlines())
    )
    jobs = scene.schedule()
    rows = list(map(json.loads, (path / "feedback.jsonl").read_bytes().splitlines()))
    run = files["feedback"]
    plan = run["plan"]
    code(plan["program"])
    require(
        plan["rankEligible"] is False
        and digest(jobs) == plan["jobs"]
        and digest(prior) == plan["prior"]
        and digest(rows) == run["observations"]
        and plan["parent"] == scene.edition.PARENT,
        "failed binding",
    )
    require(
        encode(run)
        == encode(
            dict(
                plan=plan,
                observations=digest(rows),
                **scene.summarize(rows[: len(prior)], rows[len(prior) :], prior),
            )
        ),
        "feedback counts",
    )
    report = files["watch"]
    code(report["program"])
    data = (path / "watch.csv").read_bytes()
    require(
        sha(data) == report["table"] and report["geometry"] == watch.lane(),
        "different hearing or geometry",
    )
    if native is not None:
        table, source = watch.analysis(native)
        require(
            data == table and encode(source) == encode(report),
            "cannot reproduce paired teams",
        )

    trial, records = return_bounds.read_inputs(path)
    plan = trial["plan"]
    code(plan["code"])
    seeds = risk.cases(risk.FIRST)
    require(
        seeds == plan["seeds"]
        and encode(trial)
        == encode(
            dict(plan=plan, measurements=digest(records), **risk.report(records, seeds))
        ),
        "retreat schedule",
    )
    bounds = files["bounded"]
    require(
        bounds["program"] == sha(Path(return_bounds.__file__).read_bytes())
        and bounds["prior"] == digest(records),
        "different preconditions",
    )
    for k, conditional in return_bounds.limits(
        records, bounds["observations"], seeds
    ).items():
        require(bounds[k] == conditional, "changed upper bound")
    open_cases = files["open"]
    require(
        open_cases["program"] == sha(Path(regroup_state.__file__).read_bytes())
        and open_cases["prior"] == digest(bounds),
        "incompatible endpoints",
    )
    for prior, receipt in zip(
        regroup_state.pending(records, bounds), open_cases["observations"], strict=True
    ):
        require(
            (prior["seed"], prior["choice"], prior["witness"])
            == (receipt["seed"], receipt["choice"], receipt["prior"]),
            "changed open case",
        )
        require(
            receipt["allOutside"]
            == all(
                a[0] == "outside" and a[2] > 0 and not a[3]
                for a in receipt["positions"].values()
            ),
            "wrong regroup",
        )

    recheck = files["recheck"]
    code(recheck["plan"]["code"])
    old = doorway_recheck.read("feedback") + doorway_recheck.read("additional")
    require(digest(old) == recheck["plan"]["previous"], "unreviewed door observations")

    def key(r):
        return r["group"], r["choice"], r["seed"], r["mode"]

    edited = {key(r): r for r in files["changes"]}
    revised = [edited.pop(key(r), r) for r in old]
    require(
        not edited
        and encode(doorway_recheck.compare(old, revised))
        == encode(recheck["comparison"]),
        "different crossing corrections",
    )
    require(
        door_feedback.verify(
            doorway_recheck.read("exit"), [r for r in revised if r["group"] != "extra"]
        )
        == recheck["initial"],
        "wrong initial responses",
    )
    require(
        entry_recheck.summarize([r for r in revised if r["group"] == "extra"])
        == recheck["additional"],
        "different secondary responses",
    )
    return dict(
        days=len(rows),
        former=len(old),
        door=len(records),
        remaining=len(open_cases["observations"]),
        outside=len(share(open_cases["observations"])),
        rankEligible=False,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--native", type=Path)
    print(verify(parser.parse_args().native))
