"""A second look is optional. Decide at the end of listening, before exposure."""

import gzip
import json
import sys
from pathlib import Path

from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

from . import niche_play as main
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle

STAGES = ("sample", "repeat", "extra", "roles", "guard")


def selected(view):
    return not view["growl"] and (
        sum(v["fit"] for v in view["members"]) < 3
        or not any(v["aid"] for v in view["members"])
    )


def signature(view):
    return {"members": view["members"], "growl": view["growl"], "seen": []}


def candidates(home):
    for label in STAGES:
        for v in load(home, "inspected-" + label)["views"]:
            if v["key"].endswith("listen-regular"):
                yield label, v


def binding(parent, folder, leader):
    verify_bundle(parent, parent.name)
    tool = main.cap.old.road.old
    files = tool.opened(parent)
    main.cap.change(
        files,
        main.BOOK,
        [
            (
                """        if(dim)need(step(head,'rim-hide'),'unpaid Hide');
        if(assess.mode!=='direct'&&assess.mode!=='show')need(step(head,'rim-listen'),'unpaid Search');""",
                """        need(assess.mode==='embers' && assess.policy==='regular','unknown observation');
        need(step(head,'rim-listen'),'unpaid Search');""",
            ),
            (
                "        const before=observe({seed:deal.seed,listen:deal.listen,noise:via.noise,glow:via.glow,",
                """        const scout=equipped(head);
        const context=observe({seed:deal.seed,listen:deal.listen,noise:via.noise,glow:via.glow,
             contact:s.now,external:npc.interior().warned||trip.threat==='overdue'});
        const {view:signal}=inspectRim({seed:deal.seed,grid:deal.grid,head,
            perception:scout.mod.Perception,stealth:scout.mod.Stealth,
            mail:selected(picks[level][ids.indexOf(head)]).armor==='Scale Mail',
            ...npc.rimState(),cues:context,members,mode:'listen',policy:'regular'});
        need(!signal.growl&&(signal.members.filter(t=>t.fit).length<3||
            !signal.members.some(t=>t.aid)),'should end after the listen');
        need(step(head,'rim-hide'),'unpaid Hide');
        const before=observe({seed:deal.seed,listen:deal.listen,noise:via.noise,glow:via.glow,""",
            ),
        ],
    )
    if leader:
        main.cap.change(
            files,
            main.cap.LOG,
            [
                (
                    "const reached=result.trace.some(t=>t.type==='breach');",
                    "const reached=true;",
                )
            ],
        )
    (folder / "programs").mkdir(parents=True, exist_ok=True)
    return tool.seal(folder / "programs", files)


def packets(root):
    lookup = {}
    for label in (*STAGES[:-1], "wolf-roles", "wolf-sample"):
        for file in (root / label / "records").glob("*/*.gz"):
            key = label, file.stem
            require(key not in lookup, "multiple copies of same route")
            lookup[key] = file
    known = {}
    for label, v in candidates(root):
        if not selected(v["point"]["study"]["view"]):
            continue
        group = (
            ("wolf-roles" if v["key"].startswith("wolf/lead/") else "wolf-sample")
            if label == "guard"
            else label
        )
        file = lookup[group, v["leaf"]]
        parent = root / group / "programs" / file.parent.name
        folder = root / "second" / group
        program = known.get((group, parent.name))
        if not program:
            program = known[group, parent.name] = binding(
                parent, folder, group.endswith("roles")
            )
        yield group, v, file, main.address(folder, program, v["leaf"]), program


def run(root, n):
    require(
        1 <= n <= 16 and not root.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    jobs = []
    for group, v, file, out, prog in packets(root):
        out.parent.mkdir(exist_ok=True, parents=True)
        if out.exists():
            continue
        x = json.loads(gzip.decompress(file.read_bytes()))["arms"]["listen-regular"]
        q = {k: a for k, a in x["q"].items() if k != "rim"}
        args = {
            "q": q,
            "file": str(out),
            "baseline": False,
            "arms": [["embers", "regular"]],
        }
        cmd = [
            *main.cap.runner.source.stone_days.NODE,
            str(prog / main.cap.runner.source.HARNESS),
            str(prog),
            "event",
            json.dumps([args]),
        ]
        jobs.append(
            Job(group + v["leaf"], cmd, timeout=240, env={"UV_THREADPOOL_SIZE": "1"})
        )
    print("second look", len(jobs), flush=True)
    for i in range(0, len(jobs), 144):
        for j in run_jobs(jobs[i : i + 144], n):
            require(
                not j.timed_out
                and not j.error
                and not j.exitcode
                and not j.stdout_truncated,
                f"{j.key} {j.error} {j.stderr.decode(errors='replace')[:1600]}",
            )
        print("completed", min(i + 144, len(jobs)), len(jobs), flush=True)


def verify(root):
    stamps = []
    for group, v, old, new, prog in packets(root):
        first = json.loads(gzip.decompress(old.read_bytes()))["arms"]
        x = first["embers-regular"]
        baseline = first["listen-regular"]
        y = json.loads(gzip.decompress(new.read_bytes()))["arms"]["embers-regular"]
        a = x["trace"]
        b = y["trace"]
        i = next(i for i, t in enumerate(a) if t["type"] == "rim-hide")
        require(
            a[i + 1]["type"] == "rim-listen"
            and b[i]["type"] == "rim-listen"
            and b[i + 1]["type"] == "rim-hide",
            "wrong costs",
        )
        require(
            a[i] | {"type": "rim-listen"} == b[i]
            and a[i + 1] | {"type": "rim-hide"} == b[i + 1]
            and b[i] == baseline["trace"][i]
            and b[:i] == baseline["trace"][:i],
            "different approach",
        )
        require(
            y | {"trace": b[:i] + a[i : i + 2] + b[i + 2 :]} == x,
            "changed result or state",
        )
        obs = next(t for t in b if t["type"] == "rim-decision")
        require(
            signature(obs["study"]["view"]) == v["point"]["study"]["view"],
            "new hearing",
        )
        stamps.append([group, v["leaf"], prog.name, digest(x), digest(y)])
    return stamps


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
