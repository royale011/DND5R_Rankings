"""Replay the same 1E rescue instruction with a Cleric, a spell control and the ordinary seat."""

import json
from functools import cache
from pathlib import Path

from . import recovery_run as gate
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import packet_rows, require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

REF = "Ref:3:0:0:0:0"
PRIEST = "Cleric:3:0:0:0:0"
ORDINARY = "ordinary_seat.mjs"
ROOM = "adventure/mountain.mjs"
TURNS = "adventure/mountain_turns.mjs"
ARMS = ("cleric", "withoutHealing", "reference")
PROFILE = "9855457f47b2d9fbb461e0e7632261cce17ee9fe2290bc1fd7802188ebe406f0"
SOURCE = "d222a6244ef619e2beb8ea4a13b930f0f53980b0b5167e66466c51929bddec66"


@cache
def control():
    (row,) = packet_rows("Ref", 3, None)
    require(
        row["digest"] == PROFILE and row["source"] == SOURCE,
        "unreviewed ordinary profile",
    )
    p = row["profile"]
    path = "docs/work-notes/base-class-trial/cards.py"
    require(
        b'if cls=="Ref":return (12,14,14,14,14,14)' in (ROOT / path).read_bytes()
        and p["cls"] == "Ref"
        and p["stat"] == [1, 2, 2, 2, 2, 2]
        and (p["hp"], p["ac"], p["speed"]) == (20, 16, 30)
        and not any(p[k] for k in ("known", "trained", "gear")),
        "wrong control",
    )

    def pin(file, ptr):
        return {
            "path": file,
            "pointer": ptr,
            "sourceId": file + "#" + ptr,
            "sha256": sha((ROOT / file).read_bytes()),
            "visibility": "public",
        }

    base = pin(path, "attributes/Ref")
    filename = "5etools-src/data/variantrules.json"
    rules = json.loads((ROOT / filename).read_bytes())["variantrule"]
    rests = {}
    for name in ("Short Rest", "Long Rest"):
        (i,) = [
            i
            for i, r in enumerate(rules)
            if r["name"] == name and r["source"] == "XPHB"
        ]
        rests[name] = pin(filename, "/variantrule/" + str(i))
    sel = {
        "identity": "Ref",
        "level": 3,
        "profile": p,
        "sourceId": "adventure-source-input-v1:"
        + SOURCE
        + "#/profiles/0/alternatives/0",
        "access": {"classRef": base},
        "martial": {"resources": [], "ruleRefs": rests},
    }
    return sel, [base, *rests.values()]


def ordinary(f):
    packet = json.loads(f["packet.json"])
    sel, pins = control()
    packet["control"] = sel
    packet["sources"] += pins
    f["packet.json"] = encode(packet)
    f["adventure/" + ORDINARY] = (HERE / ORDINARY).read_bytes()
    install(
        f,
        "adventure/" + ORDINARY,
        [
            ("member.id === 'warlock'", "member.id === 'cleric'"),
            ("sel.level === 10", "sel.level === 3"),
        ],
    )
    install(
        f,
        "adventure/party_source.mjs",
        [
            (
                "import {loadEdition}",
                "import {referenceRow,bindReference} from './ordinary_seat.mjs';\nimport {loadEdition}",
            ),
            (
                "for(const member of members){",
                "for(const member of members){\n    if(member.pick==='"
                + REF
                + "'){rows.set(member.id,referenceRow(member,packet.control));continue;}",
            ),
            (
                "for(const [id,r] of rows){",
                "for(const [id,r] of rows){\n    if(r.reference){actors.push(bindReference(r,world,{index,catalog,dice,rests:()=>rests,currentTurn}));continue;}",
            ),
        ],
    )
    install(
        f,
        "adventure/party_battle.mjs",
        [
            (
                "const chassis=new Set(['Wizard','Cleric','Warlock','Rogue']);",
                "const chassis=new Set(['Wizard','Cleric','Warlock','Rogue','Ref']);",
            )
        ],
    )
    binding = "adventure/mountain-binding.json"
    b = json.loads(f[binding])
    require(b["picks"][1] == PRIEST, "wrong seat")
    b["picks"][1] = REF
    b["qualified"][REF] = {
        "profileRef": sel["sourceId"],
        "profileSha256": digest(sel["profile"]),
        "armor": None,
        "shield": False,
        "strength": 12,
        "strengthWitness": pins[0],
        "classRefs": [],
        "originRefs": [],
        "bookRef": None,
    }
    f[binding] = encode(b)
    levels = "adventure/battle-levels.json"
    x = json.loads(f[levels])
    x[REF] = {"level": 3, "profileRef": sel["sourceId"], "gaps": []}
    f[levels] = encode(x)
    install(
        f,
        ROOM,
        [
            ("if(i<=1)k.pouch", "if(i===0)k.pouch"),
            ("propose:o=>!prepared&&o.actorId==='cleric'?[{}]:[]", "propose:()=>[]"),
            (
                "All four are original level-3 XPHB base-class source selections",
                "Seat two uses the ordinary level-3 profile. The three other seats are original base-class selections",
            ),
        ],
    )


def child(work, base, arm):
    require(
        not work.resolve().is_relative_to(ROOT) and arm in ARMS,
        "external work and declared arm only",
    )
    if arm == "cleric":
        verify_bundle(base, base.name)
        return base
    files = {k: (base / k).read_bytes() for k in verify_bundle(base, base.name)}
    if arm == "reference":
        ordinary(files)
    else:
        install(
            files,
            TURNS,
            [
                (
                    "function spellReady(i,name){",
                    "function spellReady(i,name){if(i===1&&['Cure Wounds','Healing Word'].includes(name))return false;",
                ),
                (
                    "function cast(i,name){",
                    "function cast(i,name){need(!(i===1&&['Cure Wounds','Healing Word'].includes(name)),'disabled rescue magic');",
                ),
            ],
        )
    work.mkdir(parents=True, exist_ok=True)
    return seal(work, files)


def observer(root):
    # Gameplay and the pay/visibility checks stay in the sealed engine.
    # Preserve the original scene record plus who was actually down, when
    # that was knowable and which ally or spell changed the condition.
    src = gate.SCRIPT.read_text()
    start = "    rankEligible: false,"
    extra = """    role:h.party.actors[1].identity,
    hpStart:h.party.actors[1].actor.p.hp,
    initialBudget:h.party.actors[1].actor.p.slots.slice(0,2),
    light:!!h.party.actors[1].sourceInventory.find(g=>g.resource==='Light'),
    injuries:log.filter(e=>e.action==='injury' && e.before.hp>0 && e.after.hp===0)
        .map(e=>[e.at,e.actorId,!!e.after.dead]),
    decisions:log.filter(e=>e.action==='pc-decision' && e.id==='cleric' &&
        e.view.allies.some(x=>x.visible&&x.down&&!x.dead&&x.id!==e.id))
        .map(e=>[e.at,e.view.allies.filter(x=>x.visible&&x.down&&!x.dead&&x.id!==e.id)
          .map(x=>[x.id,x.distance]),e.choice.main,e.choice.bonus?.name??null]),
    medicine:log.filter(e=>e.action==='first-aid').map(e=>[e.at,e.actorId,e.id,e.face,e.modifier,e.after.stable]),
    care:log.filter(e=>e.action==='hp-restored' || e.action==='lift').map(e=>
      e.action==='lift'?[e.at,e.actorId,e.id,'lift',e.mode,e.totalLb]:
                        [e.at,log.slice(0,log.indexOf(e)).findLast(d=>d.action==='pc-decision')?.id,e.actorId,e.spell,e.before.hp,e.after.hp]),
"""
    require(src.count(start) == 1, "changed observation")
    script = root / "gate_observer.mjs"
    data = src.replace(start, extra + start).encode()
    if not script.exists():
        write(script, data)
    require(script.read_bytes() == data, "observer mismatch")
    return script


def plan():
    return [
        {
            "seed": start + i,
            "choice": pace,
            "policy": policy,
            "plan": "stand",
            "detail": True,
        }
        for start in (18492101, 19351601)
        for i in range(64)
        for pace in gate.MODES
        for policy in ("prior", "volunteer")
    ]


def run(root, workers, sources=None):
    require(not root.resolve().is_relative_to(ROOT), "external folder only")
    root.mkdir(parents=True, exist_ok=True)
    versions = (
        gate.build(root / "gate")
        if sources is None
        else {
            key: sources / addr
            for key, addr in json.loads((gate.PUBLIC / "inputs.json").read_bytes())[
                "base"
            ]["versions"].items()
        }
    )
    requests = plan()
    script = observer(root)
    assembler = sha(Path(__file__).read_bytes())
    specs = {}
    batches = []
    # Only merge job outputs, never state or rolls from different runs.
    for pace, path in versions.items():
        for arm in ARMS:
            branch = child(root / "branches", path, arm)
            spec = {
                "pace": pace,
                "arm": arm,
                "base": path.name,
                "edition": branch.name,
                "assembly": assembler,
                "observer": sha(script.read_bytes()),
            }
            selected = [q for q in requests if q["choice"] == pace]
            specs[pace, arm] = spec, selected
            for j in range(0, len(selected), 64):
                jobs = selected[j : j + 64]
                claim = digest([spec, jobs])
                receipt = root / (claim + ".json")
                if receipt.exists():
                    document = json.loads(receipt.read_bytes())
                    require(
                        document["claim"] == claim
                        and digest(document["rows"]) == document["records"],
                        "changed gate chunk",
                    )
                    rows = document["rows"]
                else:
                    rows = gate.batch.jobs(
                        [*gate.batch.NODE, str(script), str(branch)], jobs, workers, 2
                    )
                    write(
                        receipt,
                        encode({"claim": claim, "rows": rows, "records": digest(rows)}),
                    )
                require(
                    all(
                        (r["seed"], r["choice"], r["plan"], r["policy"])
                        == (q["seed"], q["choice"], q["plan"], q["policy"])
                        for r, q in zip(rows, jobs, strict=True)
                    ),
                    "unpaired trial",
                )
                batches.append((pace, arm, rows))
                print(
                    pace,
                    arm,
                    j + len(rows),
                    sum(bool(r["credit"]["withdrawal"]) for r in rows),
                    flush=True,
                )
    table = []
    for (pace, arm), (spec, jobs) in sorted(specs.items()):
        rows = [r for m, k, b in batches if (m, k) == (pace, arm) for r in b]
        table.append({**spec, "plan": digest(jobs), "records": digest(rows)})
        write(root / (pace + "-" + arm + ".jsonl"), gate.batch.lines(rows))
    write(root / "gate.json", encode({"batches": table, "rankEligible": False}))


if __name__ == "__main__":
    import argparse

    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--episodes", type=Path)
    args = p.parse_args()
    run(args.work.resolve(), args.workers, args.episodes)
