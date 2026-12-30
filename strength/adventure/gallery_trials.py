"""Frozen museum openings with the same slot, no post-hoc selection."""

import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import gallery_lanes, gallery_party
from .chain_catalog import require
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
DRIVER = HERE / "gallery_roles.mjs"
SEEDS = tuple(week + r for week in (29122310, 30122310) for r in range(24))


def assignments():
    for seed in SEEDS:
        for team in gallery_party.TEAMS:
            for cls in ("Ref", *gallery_party.CLASSES):
                q = dict(
                    seed=seed, team=team, subject=cls, condition="gala", kit="class"
                )
                for policy in ["alone", "relay"]:
                    yield q | dict(plan=policy)
                if cls in ("Ref", "Rogue", "Artificer", "Fighter"):
                    for kit in ("none", "provided"):
                        yield q | dict(kit=kit, plan="relay")
                    yield q | dict(plan="relay", condition="near-watch")
                    yield q | dict(plan="relay", condition="late-contact")
                    yield q | dict(plan="catch")


def run(root, n, limit=None):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    folder = root / "1C"
    folder.mkdir(parents=True, exist_ok=True)
    base = gallery_lanes.build(root / "gallery")
    verify_bundle(base, base.name)
    plan = list(assignments())
    missing = {}
    script = digest(DRIVER.read_text())
    if limit:
        plan = plan[:limit]
    for case in plan:
        key = digest(case)
        path = folder / (key + ".json")
        if path.exists():
            r = json.loads(path.read_bytes())
            require(
                r["q"] == case
                and r["edition"] == base.name
                and r["driver"] == script
                and r["rankEligible"] is False,
                "wrong prior",
            )
        else:
            missing[key] = case
    width = 7
    jobs = []
    batch = list(missing.values())
    for i in range(0, len(batch), width):
        jobs.append(
            Job(
                str(i),
                ["node", str(DRIVER), str(base), json.dumps(batch[i : i + width])],
                timeout=210,
            )
        )
    print("scheduled", len(batch), len(jobs), flush=True)
    for i in range(0, len(jobs), n * 3):
        errors = []
        for r in run_jobs(jobs[i : i + n * 3], n):
            if r.error or r.exitcode or r.stdout_truncated or r.timed_out:
                errors.append(
                    [
                        r.key,
                        r.error,
                        r.exitcode,
                        r.stdout_truncated,
                        r.stderr.decode(errors="replace")[:700],
                    ]
                )
                continue
            rows = [json.loads(z) for z in r.stdout.splitlines()]
            require(
                [v["q"] for v in rows] == batch[int(r.key) : int(r.key) + width],
                "missing deployment",
            )
            for v in rows:
                require(not v["rankEligible"] and not v.get("fault"), "unqualified")
                with (folder / (digest(v["q"]) + ".json")).open("xb") as f:
                    f.write(encode(v | dict(edition=base.name, driver=script)))
        print(i, len(errors), errors[:1], flush=True)
        require(not errors, "bad trial")


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        int(sys.argv[2]),
        int(sys.argv[3]) if len(sys.argv) > 3 else None,
    )
