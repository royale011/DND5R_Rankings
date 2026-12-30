"""A separate action policy after a personal movement failure. Re-run all seeds."""

import argparse
import json
import tempfile
from pathlib import Path

from . import expedition_run as run
from . import gatehouse
from . import gatehouse_trials as batch
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode, verify_bundle

OPTIONS = ("outfitted", "silentReturn", "silence")


def build(work, base, address, *, queue_only=False, selective=False):
    require(not work.resolve().is_relative_to(ROOT), "external scratch required")
    work.mkdir(parents=True, exist_ok=True)
    files = {n: (base / n).read_bytes() for n in verify_bundle(base, address)}
    install(
        files,
        gatehouse.MOUNT,
        [
            (
                "  function pcTurn(_,i){",
                """  const stuck=new Set();
  function pcTurn(_,i){""",
            ),
            (
                "    const observed=view(i);",
                """    const incoming=view(i);
    // Only the mover's OWN last physical result. No knowledge of the
    // blocker, of another adventurer, or of party completion.
    const alternate=stuck.has(i)&&incoming.order.pace==='fast';
    const observed=alternate?freeze({...incoming,order:{...incoming.order,pace:'ordinary'}}):incoming;
    if(alternate)record({action:'reconsider-movement',id:ids[i],point:incoming.point,sourceRef:ref('movement')});""",
            ),
            (
                "    if(able(a))movePC(i,choice.goal,budget);",
                """    if(able(a)){
      const old=pc[i];
      movePC(i,choice.goal,budget);
      if(budget>0&&choice.goal!==old&&old===pc[i]&&!rescue.hasLoad(i))stuck.add(i);else stuck.delete(i);
    }""",
            ),
            ("pc[i]===20&&able(day.party[i])", "pc[i]<=20&&able(day.party[i])"),
        ],
    )
    install(
        files,
        "adventure/stone_tooth.mjs",
        [("npc.point(id) === 20", "npc.point(id) <= 20")],
    )
    # Keep the lateral queue clear on a failed approach, too. The
    # existing post-success controller already walks on from 20 to 15.
    install(
        files,
        "adventure/mountain_return_policy.mjs",
        [
            (
                "  return previous({...v,order:{...v.order,goal:v.waitAtDoor?'hold':'withdraw'}});",
                """  const plan=previous({...v,order:{...v.order,goal:v.waitAtDoor?'hold':'withdraw'}});
  return !v.waitAtDoor&&v.point<=20&&v.own.able&&plan.goal===20&&
    !v.rescue.passenger&&!v.rescue.carriedBy?{...plan,goal:15}:plan;""",
            )
        ],
    )
    require(not (queue_only and selective), "one movement policy")
    if selective:
        install(
            files,
            gatehouse.MOUNT,
            [
                (
                    "const alternate=stuck.has(i)&&incoming.order.pace==='fast';",
                    """const observedBlock=stuck.has(i)&&incoming.order.pace==='fast'&&incoming.phase==='retreat'&&incoming.point>=90;
    // Reconsider fresh visible options. Never replace a Dash with waiting
    // merely because the path was obstructed on the last turn.
    const fallback=observedBlock?chooseMountainAction(freeze({...incoming,order:{...incoming.order,pace:'ordinary'}})):null;
    const alternate=!!fallback?.target&&incoming.foes.some(q=>q.id===fallback.target&&q.distance<=10&&
       q.point[0]>=90&&q.point[0]<=incoming.point);""",
                )
            ],
        )
    if queue_only:
        # Keep the extra five feet at the assembly point; remove the
        # generic action substitution, preserving the original action view.
        files[gatehouse.MOUNT] = (base / gatehouse.MOUNT).read_bytes()
        install(
            files,
            gatehouse.MOUNT,
            [("pc[i]===20&&able(day.party[i])", "pc[i]<=20&&able(day.party[i])")],
        )
    manifest = encode({k: sha(v) for k, v in files.items()})
    folder = work / sha(manifest)
    if not folder.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            for k, v in files.items():
                write(Path(tmp) / "child" / k, v)
            write(Path(tmp) / "child/manifest.json", manifest)
            (Path(tmp) / "child").rename(folder)
    verify_bundle(folder, folder.name)
    return folder


def run_all(root, workers):
    require(not root.is_relative_to(ROOT), "external logs required")
    src = root / "controls"
    inputs = json.loads((src / "gate.json").read_bytes())["editions"]
    out = root / "adaptive"
    out.mkdir()
    original, _ = run.eligible()
    openings = []
    journeys = []
    versions = {}
    for mode in run.MODES:
        addr = inputs["signal/" + mode]
        child = build(out, src / addr, addr)
        versions[mode] = child.name
        req = [
            {"choice": mode, "seed": x["seed"], "stage": "adaptive"}
            for x in original
            if x["choice"] == mode
        ]
        front = run.old.jobs(
            [*run.old.NODE, str(batch.SCRIPT), str(child)], req, workers, 6
        )
        write(out / (mode + ".jsonl"), run.old.lines(front))
        openings.extend(front)
        subset = [
            {"plan": plan, "choice": mode, "seed": x["seed"]}
            for x in front
            if x["stopped"] == "regroup-at-outer-edge"
            for plan in OPTIONS
        ]
        trials = run.old.jobs(
            [*run.old.NODE, str(run.SCRIPT), str(child), "journey"], subset, workers, 2
        )
        print(mode, len(front), len(trials), flush=True)
        journeys.extend(trials)
    from .expedition_limits import halves

    patients = []
    for mode, address in versions.items():
        pending = [
            {"choice": mode, "seed": x["seed"]}
            for x in openings
            if x["choice"] == mode
            and x["stopped"] != "regroup-at-outer-edge"
            and len(set(halves(x["occupants"], x["dead"], x["clear"]))) > 1
        ]
        if not pending:
            continue
        cases = run.old.jobs(
            [
                *run.old.NODE,
                str(run.HERE / "expedition_patients.mjs"),
                str(out / address),
            ],
            pending,
            workers,
            3,
        )
        patients.extend(cases)
    write(out / "patients.jsonl", run.old.lines(patients))
    write(out / "continuations.jsonl", run.old.lines(journeys))
    write(
        out / "adaptive.json",
        encode(
            {
                "rankEligible": False,
                "editions": versions,
                "front": digest(openings),
                "patients": digest(patients),
                "followup": digest(journeys),
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    args = p.parse_args()
    run_all(args.work.resolve(), args.workers)
