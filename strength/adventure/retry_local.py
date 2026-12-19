"""Native clocks for hidden searches, doors, Influence and repeated spell payments."""

import argparse
import json
from pathlib import Path

from . import exit_trials as exits
from . import museum_watch_edition as museum
from . import parley_edition as parley
from . import passage_edition as feature
from . import passage_matched as shop
from . import stone_days
from . import stone_tooth_edition as stone
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, write
from .validation import digest, encode, verify_bundle

DAYS = ("1C", "1E", "4B", "4D")
STYLE = ("usual", "short")


def supply():
    return {
        k: (HERE / k).read_bytes()
        for k in ("retry_days.mjs", "retry_rules.mjs", "card_contracts.mjs")
    }


def pitched(base, style):
    manifest = verify_bundle(base, stone.FRONT)
    files = {n: (base / n).read_bytes() for n in manifest}
    files.update({"adventure/" + k: v for k, v in supply().items()})
    name = "adventure/mountain_turns.mjs"
    files[name] = (
        b"import {bind} from './retry_days.mjs';\nconst decideDoor=bind('1E','entrance','force-door');\n"
        + files[name]
    )
    install(
        files,
        name,
        [
            (
                "failedPush.set(i,{modifier:fields.modifier,at:frame.now});",
                """failedPush.set(i,{modifier:fields.modifier,at:frame.now,
        count:1+(failedPush.get(i)?.count??0),hp:day.party[i].hp,exhausted:fields.face===20});""",
            ),
            (
                """    const prior=failedPush.get(i);
    const v=freeze({...observed,exhaustedPush:prior?.modifier===a.p.stat[0],
        waitAtDoor:true&&prior!==undefined&&observed.at<=prior.at+12}),choice=chooseMountainAction(v);""",
                (HERE / "retry_door.js.inc")
                .read_text()
                .replace("RETRY_STYLE", json.dumps(style)),
            ),
        ],
    )
    return seal(base.parent, files)


def workshop():
    s = exits.SCRIPT.read_text()
    start = s.index("for (const { where, ...q }")
    engine = s[:start] + (HERE / "retry_work_tail.js.inc").read_text()
    files = {
        **supply(),
        "exit_orders.mjs": (HERE / "exit_orders.mjs").read_bytes(),
        "driver.mjs": b"import {bind} from './retry_days.mjs';\n" + engine.encode(),
    }
    install(
        files,
        "driver.mjs",
        [
            (
                "function run(q, order) {",
                """function run(q, order) {
  const retryPillar=bind('4D','workshop','dispel-pillar');
  const lastByActor=new Map(),decisions=[];""",
            ),
            (
                "    const decision = route(order, t.round, id, here.room, pillars, !!carry, !!spell);",
                (HERE / "retry_work.js.inc").read_text(),
            ),
            (
                "      const stopped = stoppedHere(view);",
                """      const stopped = stoppedHere(view);
      lastByActor.set(id,{who:id,place:'13',target:target.id,signal:stopped?'success':'failure',
        sequence:(lastByActor.get(id)?.sequence??0)+1,at:t.round*6,action:'dispel-pillar'});""",
            ),
            (
                "return { observation, points, statuses };",
                "return {observation,decisions};",
            ),
        ],
    )
    return files


def plan(day, pilot=False):
    count = 2 if pilot else 32
    seeds = [s + i for s in (51673101, 52673101) for i in range(count)]
    if day == "1C":
        return {
            "museum": [
                {"seed": n, "mode": style, "search": search, "path": path}
                for n in seeds
                for style in STYLE
                for search, path in (
                    ("unknown", "latch"),
                    ("team", "latch"),
                    ("informed", "latch"),
                    ("team", "vent"),
                )
            ]
        }
    if day == "1E":
        path = stone_days.PUBLIC / "prefix.jsonl"
        seeds = [json.loads(row)["seed"] for row in path.read_bytes().splitlines()]
        require(len(set(seeds)) == len(seeds) == 512, "different front")
        return {
            style: [{"seed": n, "style": style} for n in seeds[:: 128 if pilot else 4]]
            for style in STYLE
        }
    if day == "4B":
        return {
            "treaty": [
                {"seed": n, "bringBonds": b} for n in seeds for b in (False, True)
            ]
        }
    require(day == "4D", "unknown day")
    jobs = {}
    for x in shop.inputs():
        if x["cohort"] not in ("validation", "new"):
            continue
        if pilot and x["seed"] not in (25864101, 27380501):
            continue
        k = x["plan"] + ("-ref" if x["control"] else "-cleric")
        jobs.setdefault(k, []).append(x)
    return jobs


def prepare(day, root):
    root.mkdir(exist_ok=True, parents=True)
    if day == "1C":
        return {
            "museum": museum.build(root, ["Rogue:1:0:0:0:0"] * 4)
        }, HERE / "retry_museum.mjs"
    if day == "4B":
        return {"treaty": parley.build(root)}, HERE / "retry_parley.mjs"
    if day == "1E":
        base = stone.cold(root)
        return {
            style: pitched(base, style) for style in STYLE
        }, HERE / "retry_mountain.mjs"
    if day != "4D":
        raise ValueError(day)
    raw = exits.materialize(root)
    boxes = {
        p + ("-ref" if ctrl else "-cleric"): shop.build(feature.apply(base), "with")
        for (p, ctrl), base in raw.items()
    }
    return boxes, seal(root, workshop()) / "driver.mjs"


def run(day, root, workers, pilot=False):
    require(
        not root.resolve().is_relative_to(ROOT) and not root.exists(),
        "fresh outside output",
    )
    versions, script = prepare(day, root)
    batches = plan(day, pilot)
    require(versions.keys() == batches.keys(), "missing comparison")
    result = []
    for arm, req in batches.items():
        path = versions[arm]
        verify_bundle(path, path.name)
        data = stone_days.jobs(
            [*stone_days.NODE, str(script), str(path)],
            req,
            workers,
            3 if day == "1E" else 5,
        )
        verify_bundle(path, path.name)
        require(
            len(data) == len(req) and all(x["rankEligible"] is False for x in data),
            "incomplete episode",
        )
        result.append([arm, path.name, digest(req), digest(data)])
        write(root / (arm + ".jsonl"), b"".join(encode(x) + b"\n" for x in data))
        print(day, arm, len(data), flush=True)
    write(root / "seal.json", encode(result))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("days", nargs="+", choices=DAYS)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    for day in a.days:
        run(day, a.work / day, a.workers, a.pilot)
