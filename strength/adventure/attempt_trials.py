"""Replay the two choices at the cove, with every survivor and every order.
The observer reads the final crew only after play. No score is fed back.
"""

import argparse
import json
from copy import deepcopy
from pathlib import Path

from . import draw_cove as aligned
from . import draw_cove_report as draws
from . import grid_policy as grid
from . import split_edition as parent
from . import split_trials as split
from . import stone_days as driver
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PANELS = (("initial", split.ORIGINAL), ("repeat", split.FRESH))
ORDERS = (
    ("clear", "stay", 6),
    ("recover", "stay", 6),
    *(("recover", name, n) for name, n in split.MAIN),
)


def requests(control, pilot=False):
    pool = aligned.plans(control)
    by = {(q["world"]["seed"], q["world"]["situation"]["strategy"]): q for q in pool}
    require(len(pool) == len(by) == 256, "incomplete source panel")
    for cohort, openings in PANELS:
        for style, method, lag in ORDERS:
            for seed in (openings[:2] if pilot else openings):
                key = seed if cohort == "initial" else split.ORIGINAL[0]
                q = deepcopy(by[key, style])
                if cohort == "repeat":
                    q["label"] = "fresh"
                    q["world"]["seed"] = seed
                q["world"]["situation"].update(rescue=method, delay=lag)
                yield q


def groups(pilot=False):
    for control in (False, True):
        jobs = list(requests(control, pilot))
        for mode in grid.MODES:
            yield mode, control, jobs


def build(work, source, mode, control):
    base = parent.trials.edition.get(
        parent.trials.REF if control else parent.trials.WIZARD, mode
    )
    active = aligned.child(source, work, base, control, True)
    require(active.name == draws.programs(base, control, True), "changed dice")
    files = parent.reach_edition.load(active)
    for name in parent.FILES:
        files[name] = (HERE / name).read_bytes()
    parent.bind(files)
    install(
        files,
        "contest_aid.mjs",
        [
            ("  const ledger = [];", "  const ledger = [], examined=[];"),
            (
                "      if (face + mod >= 10) {",
                """      const battle=current(), actor=member(aid.from).actor;
      examined.push({at:clock(),index:battle.reveal().tape.length,action:ctx.actionId,actor:aid.from,
        patient:aid.to,mod:medicine(aid.from),helperHP:actor.hp,prior:[a.hp,!!a.dead,!!a.stable],
        feet:battle.distance(battle.by(aid.from),battle.by(aid.to))});
      if (face + mod >= 10) {""",
            ),
            (
                "return { help, healing, ledger, recover }",
                "return { help, healing, ledger, recover, examined }",
            ),
        ],
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "  const tape = () => battle?.reveal() ?? null;",
                """  const tape = () => battle?.reveal() ?? null;
  const boundaries=[];
  const checkpoint=reason=>{
    const c=tape();
    boundaries.push({at:clock(),reason,index:c?.tape.length??null,
      people:party.map(({id})=>{
        const a=member(id).actor;
        return [id,a.hp,!!a.dead,!!a.stable,a.failures,a.successes,at(id),a.con??null,able(id)];}),
      enemies:battle?battle.foes.map(e=>[e.id,e.hp]):[],
      responding:relief.waiting(),travelling:rally.report().trips.filter(x=>x.due>clock()).map(x=>x.id)});
  };""",
            ),
            ("    status = 'pending';", "    checkpoint(reason);status = 'pending';"),
            (
                "status='lost';ending=",
                "checkpoint('all four dead');status='lost';ending=",
            ),
            (
                "        status = 'cleared';",
                "        checkpoint('all defenders defeated');status = 'cleared';",
            ),
            (
                "        status = 'withdrew';",
                "        checkpoint('all travellers back');status = 'withdrew';",
            ),
            (
                "report,rally,relief,",
                "report,rally,relief,checkpoints:()=>structuredClone({boundaries,examined:aid.examined}),",
            ),
        ],
    )
    install(
        files,
        "contest_observer.mjs",
        [
            (
                "    victims,",
                """    victims,
    stopEvidence:{
      ...game.league.checkpoints(),at:game.session.now,
      people:game.party.actors.map(({id,actor:a})=>[id,a.hp,!!a.dead,!!a.stable,a.failures,a.successes,
        game.session.position(id).at,a.con??null]),
      pending:game.league.relief.waiting(),
      remaining:game.league.rally.report().trips.filter(x=>x.due>game.session.now).map(x=>x.id),
      faults:game.session.assessment().executionFaults,
    },""",
            )
        ],
    )
    return seal(work, files), active.name, base["native"]


def label(pilot=False):
    return {
        "rankEligible": False,
        "pilot": pilot,
        "plans": [[m, c, digest(q)] for m, c, q in groups(pilot)],
        "files": {
            n: sha((HERE / n).read_bytes())
            for n in (
                "attempt_trials.py",
                "draw_cove.py",
                "draw_strike.mjs",
                "split_edition.py",
                "split_trials.py",
                *parent.FILES,
            )
        },
        "previous": sha((draws.PUBLIC / "summary.json").read_bytes()),
    }


def run(source, work, workers, pilot):
    require(
        not work.is_relative_to(ROOT)
        and not work.is_relative_to(source)
        and not (work / "sealed.json").exists(),
        "external work required",
    )
    work.mkdir(exist_ok=True, parents=True)
    protocol = label(pilot)
    aligned.keep(work / "plan.json", encode(protocol))
    entries = []
    for mode, control, jobs in groups(pilot):
        program, previous, native = build(work, source, mode, control)
        print(mode, control, len(jobs), program.name, flush=True)
        pins = []
        for start in range(0, len(jobs), 64):
            batch = jobs[start : start + 64]
            path = work / f"{program.name}-{start}.json"
            if not path.exists():
                rows = driver.jobs(
                    [*driver.NODE, str(program / "contest_observer.mjs")],
                    batch,
                    workers,
                    2 if control else 1,
                )
                write(path, encode([digest(batch), digest(rows), rows]))
            plan, h, rows = json.loads(path.read_bytes())
            require(
                plan == digest(batch) and len(rows) == len(batch) and digest(rows) == h,
                "damaged batch",
            )
            pins.append(h)
            print(start + len(rows), flush=True)
        verify_bundle(program, program.name)
        entries.append([mode, control, program.name, previous, native, pins])
    write(work / "sealed.json", encode([digest(protocol), entries]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.source.resolve(), a.out.resolve(), a.workers, a.pilot)
