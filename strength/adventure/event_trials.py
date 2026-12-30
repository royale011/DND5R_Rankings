"""Real alternative assignments, one extra action, and an unused referee draw."""

import argparse
import json
from importlib import import_module
from itertools import product
from pathlib import Path

from strength.physical_workers import Job, run_jobs

from . import aftermath_edition as edition
from . import draw_inventory as inventory
from . import grid_policy as grid
from .cove_eye_edition import install
from .draw_trials import keep
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest, encode

SEEDS = tuple(n + i for n in (58082301, 58193901) for i in range(32))
TASKS = {
    "3C": ("direct", "study", "reverse"),
    "3D": ("guard", "late", "retry", "wait", "ordinary"),
    "4C": ("wizard", "warlock", "rogue", "cleric"),
    "4E.17": ("pass", "ask", "offer"),
}
ARMS = ("original", "shift", "paired", "unused")


def modes(day):
    return grid.MODES if day == "3D" else ("zones",)


def child(path, day, mode, arm):
    files = edition.files(path)
    folder = "" if day == "4C" else "adventure/"
    for name in ("draw_jobs.mjs", "event_jobs.mjs"):
        edition.add(files, name, folder)

    def patch(name, edits, header=False):
        target = folder + name + ".mjs"
        install(files, target, edits)
        if header:
            files[target] = (
                b"import {referee} from './event_jobs.mjs';\n" + files[target]
            )

    job = f"referee('{day}',seed,dice,{json.dumps(arm in ('paired','unused'))},{json.dumps(arm in ('shift','unused'))})"
    if day == "3C":
        patch(
            "allies",
            [
                ("new Dice(seed),initial=", "new Dice(seed),job=" + job + ",initial="),
                ("notesBinding({rules,make", "notesBinding({job,rules,make"),
            ],
            True,
        )
        patch(
            "allies_transit",
            [
                ("function notesBinding({rules", "function notesBinding({job,rules"),
                (
                    "const faces=[dice.die(20),...(adv.Arcana===true?[dice.die(20)]:[])]",
                    "const d=job(study?'study':'travel',id),faces=[d(20),...(adv.Arcana===true?[d(20)]:[])]",
                ),
                (
                    "const damageDice=study?[]:Array.from({length:success?5:10},()=>dice.die(8));",
                    "const harm=study?null:job('arrival',id), damageDice=study?[]:Array.from({length:success?5:10},()=>harm(8));",
                ),
            ],
        )
    elif day == "4C":
        patch(
            "evacuation_t5",
            [
                ("dice=new Dice(seed);", "dice=new Dice(seed),job=" + job + ";"),
                (
                    "const faces=[dice.die(20),...(adv.Persuasion?[dice.die(20)]:[])];",
                    "const d=job('bargain'),faces=[d(20),...(adv.Persuasion?[d(20)]:[])];",
                ),
            ],
            True,
        )
    elif day == "4E.17":
        patch(
            "avernus",
            [
                (
                    "new Dice(seed), deadline",
                    "new Dice(seed), job=" + job + ", deadline",
                ),
                ("const faces = [dice.die(20)];", "const d=job(skill),faces=[d(20)];"),
                (
                    "if (advantage) faces.push(dice.die(20));",
                    "if (advantage) faces.push(d(20));",
                ),
            ],
            True,
        )
    else:
        require(day == "3D", "unexpected day")
        # A portal traversal charges its 5-foot approach. The new square on
        # the other side is a teleport, never a second overland step.
        edition.add(files, "grid_geometry.mjs", folder)
        patch(
            "breach_geometry",
            [
                (
                    "export const distance=(a,b)=>squareFeet*Math.max(Math.abs(a[0]-b[0]),Math.abs(a[1]-b[1]));",
                    f"""import {{grid}} from './grid_geometry.mjs';
const rule=grid('{mode}'), feet=p=>[5*p[0],5*p[1],0];
export const ranges=[],moves=[];
export const reset=()=>{{ranges.length=moves.length=0;}};
export const distance=(a,b)=>{{const n=rule.distance(feet(a),feet(b));ranges.push([a,b,n]);return n;}};
export const quote=(a,b,prior)=>same(a,b)?{{feet:5,carry:prior}}:rule.cost(feet(a),feet(b),prior);""",
                )
            ],
        )
        patch(
            "breach",
            [
                (
                    "dice=new Dice(seed);",
                    "dice=new Dice(seed),job=" + job + ";reset();",
                ),
                (
                    "bays,landing,distance,diameter",
                    "bays,landing,distance,reset,quote,moves,diameter",
                ),
                ("const hours=dice.die(8)", "const hours=job('cooldown',item)(8)"),
                (
                    "const target=guard??doctor,face=dice.die(20)",
                    "const target=guard??doctor,d=job('swipe',String(round())),face=d(20)",
                ),
                (
                    "dice.sum(face===20?4:2,10)+4",
                    "Array.from({length:face===20?4:2},()=>d(10)).reduce((a,b)=>a+b,4)",
                ),
                (
                    "function walkCost(id){spent.set(turn(id),(spent.get(turn(id))??0)+5);}",
                    """const carry=new WeakMap();
  function price(id,to){return quote(cell(id),to,carry.get(turn(id))??0);}
  function walkCost(id,to){
    const key=turn(id), cost=price(id,to), left=remaining(id);
    need(cost.feet<=left,'overdrawn movement');
    moves.push([time(),id,cell(id),to,carry.get(key)??0,cost.carry,left,cost.feet]);
    spent.set(key,(spent.get(key)??0)+cost.feet);carry.set(key,cost.carry);
  }""",
                ),
                (
                    "distance(cell(id),to)===5&&vacant",
                    "distance(cell(id),to)===5&&price(id,to).feet<=remaining(id)&&vacant",
                ),
                ("walkCost(id);cells.set(id,to)", "walkCost(id,to);cells.set(id,to)"),
                (
                    "walking(id);need(PCs.includes(id)&&visibleMouth",
                    "walking(id);need(PCs.includes(id)&&price(id,face(itemId,zone(id))).feet<=remaining(id)&&visibleMouth",
                ),
                (
                    "walkCost(id);cells.set(id,p)",
                    "walkCost(id,face(itemId,zone(id)));cells.set(id,p)",
                ),
            ],
            True,
        )
    return edition.seal(path.parent, files)


def scheduled(seeds=SEEDS):
    for day, actions in TASKS.items():
        for mode, arm, seed, action in product(modes(day), ARMS, seeds, actions):
            yield {"day": day, "mode": mode, "arm": arm, "seed": seed, "action": action}


def stamp():
    return {
        n: sha((HERE / n).read_bytes())
        for n in (
            "event_trials.py",
            "event_jobs.mjs",
            "event_play.mjs",
            "draw_jobs.mjs",
            "grid_geometry.mjs",
        )
    }


def run(root, workers, pilot):
    require(not root.is_relative_to(ROOT), "external work required")
    root.mkdir(parents=True, exist_ok=True)
    seeds = SEEDS[:2] if pilot else SEEDS
    jobs = []
    spec = []
    for day, actions in TASKS.items():
        title = inventory.BINDINGS[day] + "_edition"
        p = root / day
        p.mkdir(exist_ok=True)
        parent = import_module("." + title, __package__).build(p)
        for mode, arm in product(modes(day), ARMS):
            program = child(parent, day, mode, arm)
            spec.append([day, mode, arm, parent.name, program.name])
            for i in range(0, len(seeds), 4):
                out = root / f"{day}-{mode}-{arm}-{i}.json"
                require(not out.exists(), "fresh directory required")
                jobs.append(
                    Job(
                        out.name,
                        [
                            "node",
                            "--v8-pool-size=1",
                            str(HERE / "event_play.mjs"),
                            str(program),
                            day,
                            str(out),
                            json.dumps(seeds[i : i + 4]),
                            json.dumps(actions),
                        ],
                        timeout=180,
                        env={"UV_THREADPOOL_SIZE": "1"},
                    )
                )
    keep(
        root / "spec.json",
        encode(
            {
                "spec": spec,
                "code": stamp(),
                "pilot": pilot,
                "plan": digest(list(scheduled(seeds))),
            }
        ),
    )
    for r in run_jobs(jobs, workers):
        require(
            not r.error and not r.timed_out and r.exitcode == 0,
            r.key + " " + r.stderr.decode(errors="replace")[-1200:],
        )
        print(r.key, flush=True)
    keep(
        root / "seal.json",
        encode({j.key: sha((root / j.key).read_bytes()) for j in jobs}),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.out.resolve(), a.workers, a.pilot)
