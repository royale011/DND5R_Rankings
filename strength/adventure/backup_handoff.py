"""Allow each person to volunteer once. An offer cannot reserve the only seat."""

import argparse
import json
from pathlib import Path

from . import backup_consent as original
from . import backup_signal as branch
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def bind(files):
    original.bind(files)
    branch.install(
        files,
        "split_return.mjs",
        [
            (
                "    willing = null;",
                """    willing = null;
  const volunteers=[];
  function currentPassenger() {
    return volunteers.find(v=>meet(v)&&h.load(v)<=h.strength(v)*15)??null;
  }""",
            ),
            (
                "!going && willing && meet(willing) && h.load(willing) <= h.strength(willing) * 15 ? willing : null",
                "going ? null : currentPassenger()",
            ),
            (
                "meet(ids[1]) && ids[1] === willing",
                "meet(ids[1]) && ids[1] === currentPassenger()",
            ),
            ("      !willing &&", "      !volunteers.includes(o.actorId) &&"),
            (
                "      willing = ctx.actorId;",
                "      willing = ctx.actorId; volunteers.push(willing);",
            ),
            (
                "access.standby() && !inward && willing && meet(willing)",
                "access.standby() && !inward && currentPassenger()",
            ),
            ("x.friend===willing", "x.friend===currentPassenger()"),
        ],
    )


def label():
    return {
        "previous": original.plan(),
        "rankEligible": False,
        "code": sha((HERE / "backup_handoff.py").read_bytes()),
    }


def run(root, path, workers):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(root)
        and not (path / "complete.json").exists(),
        "isolated continuation required",
    )
    path.mkdir(exist_ok=True, parents=True)
    plan = label()
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(plan))
    require((path / "plan.json").read_bytes() == encode(plan), "changed volunteer rule")
    records = []
    for mode, base, native, jobs in original.groups():
        verify_bundle(root / base, base)
        branch.clone(root, path, native)
        body = branch.trials.first.parent.reach_edition.load(root / base)
        bind(body)
        prog = branch.seal(path, body)
        pins = []
        for i in range(0, len(jobs), 64):
            batch = jobs[i : i + 64]
            file = path / f"{prog.name}-{i}.json"
            if not file.exists():
                data = branch.trials.first.driver.jobs(
                    [
                        *branch.trials.first.driver.NODE,
                        str(prog / "contest_observer.mjs"),
                    ],
                    batch,
                    workers,
                    1,
                )
                write(file, encode([digest(batch), digest(data), data]))
            q, pin, rows = json.loads(file.read_bytes())
            require(
                q == digest(batch) and pin == digest(rows) and len(rows) == len(batch),
                "unmatched response",
            )
            pins.append(pin)
            print(
                mode,
                i + len(rows),
                sum(len(r["gestures"]) == 2 for r in rows),
                flush=True,
            )
        records.append([mode, prog.name, pins])
    write(path / "complete.json", encode([digest(plan), records]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("original", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.original.resolve(), a.dest.resolve(), a.workers)
