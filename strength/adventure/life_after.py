"""Replay every carry, never just the dead. Only renew a failed Help in safety."""

import argparse
import json
from pathlib import Path

from . import life_room as room
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode

LOADS = ("breast", "scale", "grip-breast", "grip-scale", "rush-breast")


def armor(name, mode):
    # Same AC as on the source profiles. No training, new spell, item
    # power or retroactive inventory change follows from this sensitivity.
    rules = json.loads((ROOT / "5etools-src/data/variantrules.json").read_bytes())[
        "variantrule"
    ][24]
    require(
        rules["name"] == "Carrying Capacity"
        and rules["source"] == "XPHB"
        and "5 feet" in rules["entries"][1],
        "changed carry rule",
    )
    items = json.loads((ROOT / "5etools-src/data/items-base.json").read_bytes())[
        "baseitem"
    ]
    for ix, item, ac, lb in [
        (201, "Studded Leather Armor", 12, 13),
        (24, "Breastplate", 14, 20),
        (167, "Scale Mail", 14, 45),
    ]:
        r = items[ix]
        require(
            (r["source"], r["name"], r["ac"], r["weight"]) == ("XPHB", item, ac, lb),
            "different armor",
        )
    require(mode in LOADS, "undeclared load")
    return {
        "Fighter": 13,
        "Barbarian": 0,
        "Ref": 20 if mode.endswith("breast") else 45,
    }[name]


def grapple_sources():
    # Conditional move. These checks establish the specific hold, not
    # precedence over the general carrying rules.
    path = ROOT / "5etools-src/data"
    entry = json.loads((path / "conditionsdiseases.json").read_bytes())["condition"]
    other = json.loads((path / "variantrules.json").read_bytes())["variantrule"]
    for r, name, phrase in (
        (entry[11], "Grappled", "1 extra foot"),
        (entry[29], "Unconscious", "automatically fail Strength"),
        (other[225], "Unarmed Strike", "hand free"),
        (other[117], "Grappling", "no action required"),
    ):
        require(
            r["name"] == name and r["source"] == "XPHB" and phrase in str(r["entries"]),
            "unknown grapple",
        )


def expanded(parent, surge=False, burden=None, grip=False, rush=False):
    files = room.base.files(parent)
    install(
        files,
        "aftermath_shop.mjs",
        [
            (
                "(id, t) => !tried(id, t),",
                """(id,t)=> at(id)===stop ? !actor(t).stable : !tried(id,t),""",
            ),
            (
                "    logAt('set-down',",
                """    const a=actor(patient);
    logAt('patient-at-release',{id,patient,hp:a.hp,dead:a.dead,stable:a.stable,failures:a.failures,room:at(patient)});
    logAt('set-down',""",
            ),
        ],
    )
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "if(!a.hp&&!a.dead)support.death(id);",
                """if(!a.hp&&!a.dead&&!a.stable){
        const before=a.failures;
        support.death(id);
        logAt('death-step',{id,room:at(id),before,failures:a.failures,successes:a.successes,
           dead:a.dead,stable:a.stable,hp:a.hp});
      }""",
            )
        ],
    )
    if burden:
        install(
            files,
            "aftermath_shop.mjs",
            [
                (
                    "const weight = [145, 150, 140, 126][roster.indexOf(target)];",
                    f"const weight = [145, 150, 140, 126][roster.indexOf(target)] + (id==='cleric'?{burden}:0);",
                )
            ],
        )
    if grip:
        grapple_sources()
        install(
            files,
            "workshop_exit.mjs",
            [
                (
                    "  const distance=(from,id)=>",
                    """  // On this unobstructed parallel lane the leading occupied square of
  // the Huge shell may follow a PC up to the first corner. Count the
  // nearest occupied square, not the center. No diagonal steps.
  let front=0;
  const along=id=>at(id)==='13'?(aid?.progress.get(id)??0):0;
  const gap=id=>Math.max(0,along(id)-front,front-10-along(id));
  const distance=(from,id)=>""",
                ),
                ("?shellDistance():5;", "?shellDistance()+gap(id):5;"),
                (
                    "    const attacks=[];",
                    """    if(choice.move==='Sword') {
      const previous=front;
      const travel=along(choice.target)-front;
      need(Math.abs(travel)+from-shellFeet<=rules['Iron Golem'].row.speed.walk &&
        shellFeet<=10 && along(choice.target)<20,'illegal pursuit');
      front+=travel;
      if(travel) logAt('follow',{actor:id,target:choice.target,previous,front,travel,
        spent:Math.abs(travel)+from-shellFeet,feet:distance(id,choice.target)});
    }
    const attacks=[];""",
                ),
                (
                    "stats.sword(id,shellDistance());",
                    "stats.sword(id,distance(enemy,id));",
                ),
            ],
        )
        if rush:
            install(
                files,
                "workshop_exit.mjs",
                [
                    (
                        "    const dash=simple(",
                        """    const surgeAt=new Map();
    const rapid=simple('surge-dash','Action Surge','free',o=>{
      const id=o.actorId,a=actor(id);
      return live() && id===c.active && a.p.cls==='Fighter' && a.p.level===17 && a.surge>0 &&
        at(id)==='13' && aid.subject(id) && !openMain(id) && left===0 && movement(id)===15 &&
        surgeAt.get(id)!==round?[{}]:[];
    },ctx=>{
      const id=ctx.actorId,a=actor(id);
      surgeAt.set(id,round);
      a.surge--;left+=movement(id);
      logAt('surge-dash',{id,action:ctx.actionId,available:left,remaining:a.surge});
    });
    const dash=simple(""",
                    ),
                    (
                        "...aid.adapters,...support.adapters",
                        "rapid,...aid.adapters,...support.adapters",
                    ),
                ],
            )
        install(
            files,
            "aftermath_shop.mjs",
            [
                (
                    "return { weight, capacity, drag: weight > capacity };",
                    """// Only the declared second-seat rescue of the Medium,
    // unconscious Wizard. It still needs a paid action and a hand.
    const grip=id==='cleric' && target==='wizard' && weight>capacity;
    return { weight, capacity, drag: !grip && weight>capacity, grip };""",
                ),
                (
                    "carrying.set(id, target);",
                    """if(load(id,target).grip)assert.ok(!actor(target).hp && !actor(target).dead &&
        inReach(id,target) && !inventory.forActor(id).read().held.length);
      carrying.set(id, target);""",
                ),
                (
                    "return t && load(id, t).drag ?",
                    """if(t && load(id,t).grip) {
      assert.ok(normal%10===0);
      return normal/2;
    }
    return t && load(id, t).drag ?""",
                ),
            ],
        )
    if surge:
        install(
            files,
            "aftermath_shop.mjs",
            [
                (
                    "  function pace(id, normal) {",
                    (Path(__file__).parent / "life_surge.js.inc").read_text()
                    + "\n  function pace(id, normal) {",
                ),
                ("      help,\n      lift,", "      help, surgeHelp,\n      lift,"),
            ],
        )
    return room.base.seal(parent.parent, files)


def replay(root, out, workers, mode="retry"):
    require(
        not out.exists() and not out.is_relative_to(ROOT), "outside workspace required"
    )
    meta = json.loads((root / "life.json").read_bytes())
    files = room.driver()
    install(
        files,
        "driver.mjs",
        [("['lay','wind'", "['patient-at-release','death-step','lay','wind'")],
    )
    if mode in ("walk", "surge", *LOADS):
        install(
            files,
            "driver.mjs",
            [
                (
                    """      case 'carry':
        spend(find('withdraw-dash'));
        move();""",
                    """      case 'carry':
        move();
        if (h.player.view(id).observation.visible.room!=='retreat-safe' && spend(find('withdraw-dash'))) move();""",
                )
            ],
        )
    if mode.startswith(("grip-", "rush-")):
        install(
            files,
            "driver.mjs",
            [("['patient-at-release'", "['follow','surge-dash','patient-at-release'")],
        )
        if mode.startswith("rush-"):
            install(
                files,
                "driver.mjs",
                [
                    (
                        "if (h.player.view(id).observation.visible.room!=='retreat-safe' && spend(find('withdraw-dash'))) move();",
                        """if(h.player.view(id).observation.visible.room!=='retreat-safe' &&
          (spend(find('withdraw-dash')) || spend(find('surge-dash'))))move();""",
                    )
                ],
            )
    if mode == "surge":
        install(
            files,
            "driver.mjs",
            [
                (
                    "    aid(choice);",
                    "    if(find('aid-lift')) spend(find('surge-help'));\n    aid(choice);",
                ),
                ("['patient-at-release'", "['surge-help','patient-at-release'"),
            ],
        )
    out.mkdir()
    runner = room.base.seal(out, files) / "driver.mjs"
    result = []
    for order, who, version, source, check in meta["batches"]:
        records = list(
            map(
                json.loads,
                (root / (order + "-" + who + ".jsonl")).read_bytes().splitlines(),
            )
        )
        require(
            digest(records) == check and digest([r["q"] for r in records]) == source,
            "changed run",
        )
        selected = [
            x for x in records if any(e["type"] == "aid-lift" for e in x["effects"])
        ]
        if not selected:
            continue
        if mode in LOADS:
            require(
                all(
                    e["id"] == "cleric" and e["target"] == "wizard"
                    for b in selected
                    for e in b["effects"]
                    if e["type"] == "aid-lift"
                ),
                "different carrying lane",
            )
        version = expanded(
            root / "bases/workshop_exit" / version,
            mode == "surge",
            armor(who, mode) if mode in LOADS else None,
            mode.startswith(("grip-", "rush-")),
            mode.startswith("rush-"),
        )
        rows = room.stone_days.jobs(
            [*room.stone_days.NODE, str(runner), str(version)],
            [x["q"] for x in selected],
            workers,
            3,
        )
        for old, new in zip(selected, rows, strict=True):
            require(
                new["q"] == old["q"] and new["begin"] == old["begin"],
                "changed expedition",
            )
            result.append(new)
    write(out / "rescues.jsonl", room.stone_days.lines(result))
    write(
        out / "proof.json",
        encode(
            {
                "mode": mode,
                "rows": digest(result),
                "runner": runner.parent.name,
                "rankEligible": False,
            }
        ),
    )
    print("carry replays", len(result))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument(
        "--mode", choices=("retry", "walk", "surge", *LOADS), default="retry"
    )
    a = p.parse_args()
    replay(a.root.resolve(), a.out.resolve(), a.workers, a.mode)
