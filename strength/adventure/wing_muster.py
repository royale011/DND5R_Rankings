"""Change only the comparison seat. Preserve the Guide's actual earlier failures."""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import wing_staff as staff
from . import wing_team as team
from . import wing_trials as bard
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

STRIDE = 48
ARMS = {
    "survey": {},
    "quiet": {"quiet": True},
    "swift": {"continue": True},
    "both": {"continue": True, "quiet": True},
    "surprised": {"surprise": True},
    "hold": {"hold": True},
}
DEFAULT = {
    "quiet": False,
    "continue": False,
    "hold": False,
    "surprise": False,
    "free": True,
    "modify": True,
    "known": True,
}


def schedule():
    records = json.loads((bard.PRIOR / "inputs.json").read_bytes())["studies"][
        "return"
    ][1]
    for (m, uid, native, rows), (mode, base, parent, _) in zip(
        bard.parent.home.schedule(), records, strict=True
    ):
        if rows[0][0] != "Wizard":
            continue
        require(m == mode and uid == base, "different parent")
        template = next(v for seat, k, v in rows if k == "look")
        jobs = []
        for start in bard.parent.entryrun.starts.STARTS:
            for seed in range(start, start + 32):
                for role in staff.GROUP:
                    for name, arm in ARMS.items():
                        if role == staff.AU and name not in (
                            "survey",
                            "surprised",
                            "hold",
                        ):
                            continue
                        q = deepcopy(template)
                        q["world"].update(subject=role + staff.SUFFIX, seed=seed)
                        q["world"]["situation"]["wing"] = {**DEFAULT, **arm}
                        jobs.append((role, name, q))
        for role in staff.GROUP:
            for flag in (("free", "modify") if role == staff.AU else ("known",)):
                q = deepcopy(template)
                q["world"]["subject"] = role + staff.SUFFIX
                q["world"]["situation"]["wing"] = {**DEFAULT, flag: False}
                jobs.append((role, "without-" + flag, q))
        yield m, parent, native, jobs


def protocol():
    return {
        "parent": sha((bard.PRIOR / "summary.json").read_bytes()),
        "variants": ARMS,
        "defaults": DEFAULT,
        "inputs": digest(staff.records()),
        "files": {
            k: sha((HERE / k).read_bytes())
            for k in (*team.NEW, "wing_staff.py", "wing_team.py", "wing_muster.py")
        },
    }


def run(src, out, workers):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "new external lab",
    )
    out.mkdir(parents=True, exist_ok=True)
    plan = protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "changed plan")
    heads = []
    for m, uid, native, cases in schedule():
        new = staff.bundle(src, out, native)
        engine = team.build(src, out, uid, native, new)
        stamps = []
        for i in range(0, len(cases), STRIDE):
            jobs = [q for _, _, q in cases[i : i + STRIDE]]
            path = out / f"{engine.name}-{i}.json"
            if not path.exists():
                rows = bard.jobs(engine, jobs, workers)
                write(path, encode([digest(jobs), digest(rows), rows]))
            a, b, rows = json.loads(path.read_bytes())
            require(
                a == digest(jobs) and b == digest(rows) and len(jobs) == len(rows),
                "invalid receipt",
            )
            stamps.append([a, b])
            print(m, i + len(rows), len(cases), flush=True)
        verify_bundle(engine, engine.name)
        heads.append([m, uid, native, new.name, engine.name, stamps])
    write(out / "complete.json", encode([digest(plan), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run(args.source.resolve(), args.out.resolve(), args.workers)
