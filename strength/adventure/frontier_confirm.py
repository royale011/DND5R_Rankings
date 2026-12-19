"""Fixed confirmation of the F2 controller on two additional independent seed ranges."""

import argparse
import json
from itertools import product
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_evidence as old
from . import draw_report as archive
from . import frontier_crown_report as crown
from . import frontier_follow as study
from . import frontier_follow_report as follow
from . import grid_policy as grid
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/frontier-confirm-20261215"
PANELS = (("first", 70485201), ("second", 72149801))
SIZE = 64


def inputs():
    past = {q["seed"] for q in study.crown.inputs()}
    for block, first in PANELS:
        for n in range(SIZE):
            seed = first + n
            require(seed not in past, "overlapping opening")
            past.add(seed)
            for mode, control, variant in product(
                grid.MODES, (False, True), ("ordinary", *study.REGIMES)
            ):
                yield {
                    "day": "4A",
                    "seed": seed,
                    "mode": mode,
                    "control": control,
                    "plan": "care",
                    "opening": "mass",
                    "block": block,
                    "version": "both",
                    "style": "regular",
                    "arm": "separate",
                    "option": variant,
                }


def label():
    return {
        "rankEligible": False,
        "inputs": digest(list(inputs())),
        "sameDecisions": study.label("4A", False),
        "program": sha((HERE / "frontier_confirm.py").read_bytes()),
        "panels": PANELS,
        "size": SIZE,
    }


def enroll(root):
    actors = {}
    for mode, control in product(grid.MODES, (False, True)):
        base = study.crown.build(root, mode, control, "both", "regular")
        actors[mode, control, "ordinary"] = base
        for option in study.REGIMES:
            actors[mode, control, option] = study.bind(base, option)
    return actors


def play(work, workers):
    execute(
        work, workers, "4A", label(), study.scripts("4A"), enroll, inputs, study.address
    )


def execute(work, workers, day, info, scripts, build, schedule, address):
    require(not work.is_relative_to(ROOT), "external folder required")
    folder = work / "trials"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    keep = study.draws.keep
    keep(folder / "plan.json", encode(info))
    for name, b in scripts.items():
        keep(folder / name, b)
    versions = build(work / "bases")
    keep(folder / "actors.json", encode([[*k, p.name] for k, p in versions.items()]))
    rows = list(schedule())
    print(len(rows), digest(info), flush=True)
    seals = []
    for j in range(0, len(rows), 64):
        files = []
        batch = []
        for q in rows[j : j + 64]:
            v = versions[address(q)]
            name = digest(q)
            p = folder / (name + ".json.gz")
            part = folder / (name + ".part")
            files.append((q, p, part, v.name))
            if p.exists() or part.exists():
                continue
            batch.append(
                Job(
                    name,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(folder / "run.mjs"),
                        str(v),
                        day,
                        json.dumps([{**q, "where": str(part)}]),
                    ],
                    timeout=180,
                    env={
                        "DRAW_CHECK": "clean",
                        "DRAW_RULE": "separate",
                        "UV_THREADPOOL_SIZE": "1",
                    },
                )
            )
        if batch:
            for r in run_jobs(batch, workers):
                require(
                    not r.error and not r.timed_out and r.exitcode == 0,
                    r.key + r.stderr.decode(errors="replace")[-1200:],
                )
        for q, p, part, name in files:
            item = study.draws.old.load(p if p.exists() else part)
            seals.append(study.crown.validate(q, item, name))
            if not p.exists():
                part.replace(p)
        print(len(seals), flush=True)
    keep(folder / "complete.json", encode({"label": digest(info), "records": seals}))


def raw(root):
    source = root / "trials"
    marker = json.loads((source / "complete.json").read_bytes())
    info = label()
    require(
        marker["label"] == digest(info)
        and (source / "plan.json").read_bytes() == encode(info)
        and all((source / k).read_bytes() == v for k, v in study.scripts("4A").items()),
        "protocol mismatch",
    )
    versions = json.loads((source / "actors.json").read_bytes())
    for *_, v in versions:
        verify_bundle(root / "bases/icecrown_finish" / v, v)
    rows = []
    for q, pin in zip(inputs(), marker["records"], strict=True):
        row = study.draws.old.load(source / (digest(q) + ".json.gz"))
        require(digest(row) == pin, "corrupt confirmation")
        rows.append(row)
    return versions, old.condense("4A", rows), rows


def render(versions, hist, rows):
    expected = {}
    for package in (crown.PUBLIC, follow.PUBLIC):
        for m, other, *details, v in json.loads(
            (package / "4A-inputs.json").read_bytes()
        )[0]:
            if package == crown.PUBLIC:
                if details != ["both", "regular"]:
                    continue
                variant = "ordinary"
            else:
                (variant,) = details
            expected[m, other, variant] = v
    require(
        len(versions) == len(expected) == 16
        and expected == {tuple(k): v for *k, v in versions},
        "different executable",
    )
    normal = []
    tests = []
    pairs = {m: {} for m in grid.MODES}
    for q, item in zip(inputs(), rows, strict=True):
        study.crown.validate(q, item, expected[study.address(q)])
        r = item["observation"]
        archive.verify_words(q, "separate", r["words"])
        key = q["seed"], q["control"], q["option"]
        require(key not in pairs[q["mode"]], "reused seed")
        pairs[q["mode"]][key] = {**r, "request": q}
        if q["option"] == "ordinary":
            require(
                not r["wishPayments"]
                and not any(e["kind"] == "wish-attempt" for e in r["events"]),
                "unexpected wish",
            )
            normal.append(item)
        else:
            tests.append(item)

    def inspect(mode, k, r):
        crown.inspect(mode, k, r)
        if k != ("coverage",) and r["request"]["option"] != "ordinary":
            follow.cost(r["request"], r)

    decision = grid.choose(
        {m: {**v, ("coverage",): (hist[m], v)} for m, v in pairs.items()}, inspect
    )
    data = {
        **archive.pack("4A", versions, hist, rows),
        **follow.paired_wish(normal, tests, decision, SIZE),
        "plan.json": encode(label()),
    }
    result = {
        "rankEligible": False,
        "runs": len(rows),
        "grid": decision,
        "checker": sha((HERE / "frontier_follow_report.py").read_bytes()),
        "files": {k: sha(v) for k, v in data.items()},
    }
    data["summary.json"] = encode(result)
    return data


def verify(folder=PUBLIC):
    report = render(*archive.restore(folder, "4A"))
    require(
        set(report) == {p.name for p in folder.iterdir()}
        and all((folder / k).read_bytes() == v for k, v in report.items()),
        "changed independent check",
    )
    return json.loads(report["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    task = p.add_mutually_exclusive_group()
    task.add_argument("--run", type=Path)
    task.add_argument("--generate", type=Path, nargs=2)
    task.add_argument("--verify", type=Path, default=PUBLIC)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    if args.run:
        play(args.run.resolve(), args.workers)
    elif args.generate:
        root, folder = args.generate
        require(
            not folder.exists() and not folder.resolve().is_relative_to(ROOT),
            "fresh report required",
        )
        result = render(*raw(root))
        for k, v in result.items():
            write(folder / k, v)
        print(json.loads(result["summary.json"])["grid"])
    else:
        print(verify(args.verify)["runs"])
