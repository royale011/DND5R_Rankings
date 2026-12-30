"""Isolate rolls for the 2D day. Preserve the commoner initiative and the first rally face."""

import json
import sys
from pathlib import Path

from strength.adventure import fire_receipt as earlier
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.validation import encode, verify_bundle
from strength.storage import ROOT

if __package__:
    from . import tavern_orders as orders
else:
    import tavern_orders as orders

HERE = Path(__file__).parent


def build(parent, folder):
    f = opened(parent)
    require(
        "fire_rescue.mjs" in f
        and f["fire_rescue.mjs"] == (HERE / "fire_rescue.mjs").read_bytes(),
        "wrong contract",
    )
    f["respite_rolls.mjs"] = (HERE / "respite_rolls.mjs").read_bytes()
    change(
        f,
        "storm.mjs",
        [
            (
                "import {readFileSync}",
                "import {taskRolls} from './respite_rolls.mjs';\nimport {readFileSync}",
            ),
            (
                "dice=new Dice(seed),gaps=",
                "dice=new Dice(seed),uniform=taskRolls(seed),gaps=",
            ),
            (
                "for(const roll of order)emitTurn",
                "uniform.reserve(dice.die(20));\n    for(const roll of order)emitTurn",
            ),
            (
                "const physicalChecks=(id,skill,dc,adv=false)=>{",
                "const physicalChecks=(id,skill,dc,adv,action,target)=>{\n    const event=uniform.event(id,action,target);",
            ),
            (
                "const faces=[dice.die(20),...(adv?[dice.die(20)]:[])]",
                "const faces=[event.die(20),...(adv?[event.die(20)]:[])]",
            ),
            (
                "physicalChecks(ctx.actorId,'Athletics',dc,leverage)",
                "physicalChecks(ctx.actorId,'Athletics',dc,leverage,'rescue',target)",
            ),
            (
                "physicalChecks(ctx.actorId,ctx.attempt.skill,12)",
                "physicalChecks(ctx.actorId,ctx.attempt.skill,12,false,'rally','passersby')",
            ),
            (
                "physicalChecks(ctx.actorId,'Stealth',15)",
                "physicalChecks(ctx.actorId,'Stealth',15,false,'hide',at(ctx.actorId))",
            ),
            (
                "physicalChecks(ctx.actorId,'Tools',20,g.toolsProficient&&g.sleightProficient)",
                "physicalChecks(ctx.actorId,'Tools',20,g.toolsProficient&&g.sleightProficient,'unlock','B6-lock')",
            ),
            (
                "amount=dice.sum(2*ctx.attempt.rank,4)",
                "amount=uniform.event(ctx.actorId,'Healing Word',ctx.attempt.target).sum(2*ctx.attempt.rank,4)",
            ),
            ("moveEffect,dice,flames:", "moveEffect,dice,uniform,flames:"),
            (
                "checks:()=>plain(checks)",
                "rollHistory:()=>uniform.proof(),checks:()=>plain(checks)",
            ),
        ],
    )
    change(
        f,
        "storm_cove.mjs",
        [
            (
                "physicalChecks(ctx.actorId,'Tools',20,g.toolsProficient&&g.sleightProficient)",
                "physicalChecks(ctx.actorId,'Tools',20,g.toolsProficient&&g.sleightProficient,'pick-passage','B5-lock')",
            ),
            (
                "const faces=occupied?Array.from({length:4},()=>dice.die(6)):[];",
                """const impact=occupied?h.uniform.event(id,'blocked door',to):null;
        const faces=occupied?Array.from({length:4},()=>impact.die(6)):[];""",
            ),
            (
                "a.hit(amount,dice);",
                "a.hit(amount,h.uniform.event(id,'impact saves',to));",
            ),
        ],
    )
    change(
        f,
        "verify.mjs",
        [
            (
                "  return {seed:original.seed,label,prior:",
                """  return {rollProof:game.rollHistory(),order:game.initiative().map(x=>[x.id,x.face,x.modifier]),
    checks:game.checks().map(x=>[x.actorId,x.skill,x.faces,x.total,x.passed]),seed:original.seed,label,prior:""",
            )
        ],
    )
    folder.mkdir(exist_ok=True, parents=True)
    return seal(folder, f)


def run(base, out, n, small):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16, "external"
    )
    registry = json.loads((base / "equivalent.json").read_bytes())
    pairs = []
    for name, old, live, _ in orders.groups(registry):
        root = build(base / old, out)
        earlier.source.clone(
            base, out, json.loads((root / "storm.json").read_bytes())["native"]
        )
        targets = live[:1] if small else live
        keys = [(i, k, orders.issue(q, k)) for i, q in targets for k in orders.BRANCHES]
        runner = earlier.source.runner
        # Each saved receipt is checked against the original action and roster
        # before a resumed batch can become a comparison.
        path = out / (root.name + ".json")
        if not path.exists():
            result = runner.jobs(
                [*runner.NODE, str(root / "verify.mjs"), str(root)],
                [x for _, _, x in keys],
                n,
                2,
            )
            packed = [[i, k, x] for (i, k, _), x in zip(keys, result, strict=True)]
            with path.open("xb") as dst:
                dst.write(encode(packed))
        verify_bundle(root, root.name)
        data = json.loads(path.read_bytes())
        require(
            len(data) == len(keys)
            and all(
                x[0:2] == [i, k]
                and x[2]["seed"] == q["world"]["seed"]
                and x[2]["route"].get("assignment", {}).get("subject")
                == q["world"].get("subject")
                for x, (i, k, q) in zip(data, keys, strict=True)
            ),
            "wrong replay",
        )
        pairs.append([old, root.name, len(data)])
        print(name, len(data), flush=True)
        if small and len(pairs) == 3:
            break
    (out / "clocks.json").write_bytes(encode(pairs))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), len(sys.argv) > 4)
