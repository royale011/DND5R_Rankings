"""Build sealed scenario-only derivatives outside both checkouts."""

import json
import sys
from pathlib import Path

import bridge
import compare
import dispatch
import doors
import paired
import procession
import quiet
import street

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import digest, encode, verify_bundle
from strength.storage import ROOT

HERE = Path(__file__).resolve().parent
MODES = ("parent", "fixed", "orders", "team")
ROAD = "0c67f9a1c9317363988211afbb81ebd28a7724ee59a7a0f6bcc380095702733d"


def bind_rules():
    out = {}
    for cls, i, name, level in [
        ("cleric", 212, "Disciple of Life", 3),
        ("cleric", 215, "Blessed Healer", 6),
        ("cleric", 213, "Life Domain Spells", 3),
        ("warlock", 80, "Healing Light", 3),
        ("rogue", 91, "Psionic Power", 3),
        ("rogue", 93, "Psi-Bolstered Knack", 3),
    ]:
        file = f"5etools-src/data/class/class-{cls}.json"
        obj = json.loads((ROOT / file).read_bytes())["subclassFeature"][i]
        require(
            obj["source"] == "XPHB" and obj["name"] == name and obj["level"] == level, "new rules"
        )
        out[name] = [file + f"#/subclassFeature/{i}", digest(obj)]
    file = "5etools-src/data/spells/spells-xphb.json"
    for i, row in enumerate(json.loads((ROOT / file).read_bytes())["spell"]):
        if row["name"] in ("Aid", "Healing Word", "Cure Wounds"):
            out[row["name"]] = [file + f"#/spell/{i}", digest(row)]
    require(len(out) == 9, "scope")
    return out


def edit(s, a, b, count=1):
    require(s.count(a) == count, (a, s.count(a)))
    return s.replace(a, b)


def add(files, sub):
    files[sub + "choice.mjs"] = (HERE / "choice.mjs").read_bytes()
    files[sub + "adaptation.json"] = encode({"rules": bind_rules(), "rankEligible": False})


def patch(files, file, changes, load=True):
    text = files[file].decode()
    for q in changes:
        text = edit(text, *q)
    files[file] = (("import * as delta from './choice.mjs';\n" if load else "") + text).encode()


def town(prog):
    files = opened(prog)
    add(files, "adventure/")
    patch(
        files,
        "adventure/giants_turns.mjs",
        [
            (
                "restored=healAmount(t.actor,rolled)",
                "restored=delta.restore(healAmount,pc.id,t.id,a,t.actor,rank,rolled,frame.now)",
            )
        ],
    )
    patch(
        files,
        "adventure/aftermath_aid.mjs",
        [
            (
                "restored = healAmount(t.actor, rolled);",
                "restored = delta.restore(healAmount,r.id,t.id,r.actor,t.actor,rank,rolled,frame().now);",
                2,
            )
        ],
    )
    patch(
        files,
        "adventure/frontier_aid.mjs",
        [
            (
                "const targets = protect(order, offer(pc.pc, 'Aid'), menu);",
                "const ready=offer(pc.pc,'Aid');\n    const targets=protect(ready?delta.shapeAid(order,pc,view,menu,protect):order,ready,menu);",
            )
        ],
    )
    return seal(prog.parent, files)


def dungeon(prog):
    files = opened(prog)
    add(files, "")
    patch(
        files,
        "doomvault.mjs",
        [
            (
                "const healed=healAmount(a,payload.amount);",
                "const healed=ctx.attempt.route==='slot'?delta.restore(healAmount,actor,actor,a,a,ctx.attempt.rank,payload.amount,clock()):healAmount(a,payload.amount);",
            ),
            (
                "before=health(id),healed=healAmount(a,payload.amount);",
                "before=health(id),healed=ctx.attempt.route==='slot'?delta.restore(healAmount,ctx.actorId,id,body(ctx.actorId),a,ctx.attempt.rank,payload.amount,clock()):healAmount(a,payload.amount);",
            ),
        ],
    )
    patch(
        files,
        "doomvault_approach_policy.mjs",
        [
            (
                "if(healing)return healing;",
                """if(healing)return delta.conserve(v,healing,
            a.find(is('cast-healing-word',{target:wounded,route:'slot',rank:1})));""",
            )
        ],
    )
    return seal(prog.parent, files)


def road(work):
    folder = work / "road"
    guided = work / "guided"
    if not (folder / ROAD).exists():
        root = guided / "units" / compare.road_reuse.parent.posts.PACKS["XMM"]
        raw = compare.road_reuse.build(root, folder)
        base = compare.road_prune.build(compare.light_road.build(raw, folder), folder)
        final = quiet.build(compare.improve(compare.pair.prepare(base, folder), folder), folder)
        require(final.name == ROAD, "new road")
    verify_bundle(folder / ROAD, ROAD)
    files = opened(folder / ROAD)
    add(files, "adventure/")
    # Both entrances continue to the camp. This is the route adjustment in giant_choices.
    patch(
        files,
        "adventure/road_pair.mjs",
        [
            ("if(r.node!=='junction2')", "if(!['junction','junction2'].includes(r.node))", 2),
            (
                "assert.ok(r===guide&&r.hasDirections&&wait==='camp');",
                """assert.ok(r===guide&&r.hasDirections);
    if(wait!=='camp'){missing('The scout returned without a confirmed listener at camp');return;}""",
            ),
        ],
        False,
    )
    ref = bind_rules()["Healing Light"][0]
    patch(
        files,
        "adventure/steading_turns.mjs",
        [
            # Keep an actual opportunity to aid a visible fallen ally inside idle periods.
            ("(!a.hp && !a.dead && !a.stable) ||", "(!a.hp && !a.dead) ||"),
            (
                "let choice=chooseSteading(v);",
                """let choice=delta.light(v,chooseSteading(v));
  // A previously agreed handover does not consume a bonus action. Pay
  // before walking away or handing the turn to the exploration controller.
  if(choice.bonus?.name==='Healing Light')bonusAction(r,choice.bonus);""",
            ),
            (
                "const target=byId.get(q.target);if(q.name==='Healing Word'){",
                """const target=byId.get(q.target);
  if(q.name==='Healing Light'){
    delta.payLight(own,healAmount,r,target,visible(r,target)&&near(r,target,60),'REF',clock());
    recovery.delete(target.id);return;
  }
  if(q.name==='Healing Word'){""".replace("'REF'", repr(ref)),
            ),
        ],
    )
    return seal(folder, files)


def crossing(original):
    root = original.parent
    files = opened(original)
    cf = json.loads(files["column.json"])
    old = root / cf["parent"]
    base = opened(old)
    add(base, "")
    patch(
        base,
        "evacuation_t5.mjs",
        [
            (
                "const total=Math.max(minimum,...faces)+modifier-2*a.exhaust;",
                """const provisional=Math.max(minimum,...faces)+modifier-2*a.exhaust;
    const die=delta.knack(ctx.actorId,provisional,provisional>=20,clock(),delta.face());
    const total=provisional+die;""",
            ),
            (
                "exhaustion:a.exhaust,total,success:total>=20",
                "exhaustion:a.exhaust,...(die?{die}:{}),total,success:total>=20",
            ),
            (
                "tried=true;if(d.information[0].success)",
                "if(d.information[0].die)delta.payKnack(clock(),d.information[0].success,d.information[0].die);tried=true;if(d.information[0].success)",
            ),
        ],
    )
    cf["parent"] = seal(root, base).name
    files["column.json"] = encode(cf)
    patch(
        files,
        "evacuation_column.mjs",
        [
            (
                "bind:env=>bindColumn(env,{alternateCapacity,authorizer,pursuit,unwilling,blockedSpellArrival})",
                "bind:env=>{authorizer=delegate.speaker(env,env.clock());return bindColumn(env,{alternateCapacity,authorizer,pursuit,unwilling,blockedSpellArrival});}",
            )
        ],
        False,
    )
    files["evacuation_column.mjs"] = (
        "import * as delegate from '../" + cf["parent"] + "/choice.mjs';\n"
    ).encode() + files["evacuation_column.mjs"]
    return seal(root, files)


def prepare(work):
    root = work / "cases"
    require(
        work.is_absolute() and not work.resolve().is_relative_to(ROOT.resolve()),
        "external work required",
    )
    rows = []

    def put(label, p, q, prior=None, helper="adventure/choice.mjs"):
        rows.append(
            {
                "day": label,
                "unit": str(p.relative_to(work)),
                "helper": helper,
                "request": q,
                "prior": prior,
            }
        )

    for label, kind in [("2A", "2A"), ("2E", "2E"), ("doors", "2E")]:
        location = root if label != "doors" else work / "wider"
        if label == "doors" and not (location / "2E/catalog.json").exists():
            doors.setup(location)
        for (script, unit), jobs in paired.profiles(location, kind, label == "doors").items():
            patched = street.derive(kind, unit) if kind == "2A" else dispatch.derive(kind, unit)
            sub = town(patched) if kind == "2A" else dungeon(patched)
            for q, h, _ in jobs:
                put(label, sub, q, h, ("" if kind == "2E" else "adventure/") + "choice.mjs")
    unit = road(work)
    for r in compare.load(work / "guided"):
        put("3A", unit, r["spec"], digest(r))
    for label, source in procession.build(root / "4C").items():
        p = crossing(source)
        for seed in bridge.faces.SEEDS:
            put(
                "4C",
                p,
                {"start": label, "seed": seed},
                None,
                "../" + bridge.index(p)[1] + "/choice.mjs",
            )
    for r in compare.load(work / "guided"):
        spec = r["spec"]
        put("3A", unit, {**spec, "plan": "rotate", "q": {**spec["q"], "map": "rotate"}})
    require(len(rows) == 192 + 52 + 256 + 32 + 40, "wrong panel")
    (work / "catalog.json").write_bytes(encode(rows))
    print("prepared", len(rows))


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
