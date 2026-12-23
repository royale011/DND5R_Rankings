"""The printed Perception check, the V9 wall and actual patrols."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import gallery_driver, gallery_party, gallery_trials, gallery_wall
from .chain_catalog import require
from .validation import digest, encode


def assignments():
    for s in gallery_trials.SEEDS:
        for t in gallery_party.TEAMS:
            for name in ("Ref", *gallery_party.CLASSES):
                q = dict(
                    seed=s,
                    team=t,
                    subject=name,
                    plan="relay",
                    condition="gala",
                    kit="class",
                    patrol="pair",
                    otherWall=True,
                    delay=0,
                    glass=False,
                )
                yield q
                yield q | {"plan": "alone"}
                if name in ("Rogue", "Artificer", "Ref", "Fighter"):
                    for opts in (
                        {"patrol": "single", "otherWall": False},
                        {"otherWall": False},
                        {"patrol": "offset"},
                        {"kit": "none"},
                        {"kit": "provided"},
                        {"delay": 60},
                        {"glass": True},
                    ):
                        yield q | opts


def run(root, workers, limit=None):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= workers <= 16,
        "external",
    )
    pack = gallery_wall.build(root / "gallery")
    out = root / "wall"
    out.mkdir(exist_ok=True)
    driver = root / "view.mjs"
    if not driver.exists():
        driver.write_text(gallery_driver.plan())
    require(driver.read_text() == gallery_driver.plan(), "wrong policy")
    stamp = digest(driver.read_text())
    cases = []
    for spec in list(assignments())[:limit]:
        f = out / (digest(spec) + ".json")
        if f.exists():
            v = json.loads(f.read_bytes())
            require(
                v["q"] == spec
                and v["rankEligible"] is False
                and v["driver"] == stamp
                and v["edition"] == pack.name,
                "old passage",
            )
            continue
        cases.append(spec)
    group = 6
    jobs = [
        Job(
            str(i),
            ["node", str(driver), str(pack), json.dumps(cases[i : i + group])],
            timeout=165,
        )
        for i in range(0, len(cases), group)
    ]
    print(len(cases), len(jobs), flush=True)
    for i in range(0, len(jobs), workers * 3):
        errors = []
        for v in run_jobs(jobs[i : i + workers * 3], workers):
            if v.error or v.exitcode or v.timed_out or v.stdout_truncated:
                errors.append(
                    [
                        v.key,
                        v.error,
                        v.exitcode,
                        v.stdout_truncated,
                        v.stderr.decode(errors="replace")[:780],
                    ]
                )
                continue
            rows = [json.loads(z) for z in v.stdout.splitlines()]
            require(
                [x["q"] for x in rows] == cases[int(v.key) : int(v.key) + group],
                "missing trial",
            )
            for trial in rows:
                require(
                    trial["rankEligible"] is False and not trial.get("fault"),
                    "wrong flags",
                )
                with (out / (digest(trial["q"]) + ".json")).open("xb") as h:
                    h.write(encode(trial | {"edition": pack.name, "driver": stamp}))
        print(i, len(errors), errors[:1], flush=True)
        require(not errors, "bad run")


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        int(sys.argv[3]) if len(sys.argv) > 3 else None,
    )
