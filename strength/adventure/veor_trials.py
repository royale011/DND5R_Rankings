"""Fresh same-opening runs for the Chapter 11 trigger, with separate party cost receipts."""

import base64
import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import chime_baseline as base
from . import chime_confirm as old
from . import chime_knock as knock
from . import chime_pressure as pressure
from . import chime_report
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
MAIN = "chapter"
CONTROL = "strict"
ENEMIES = ("dagger", "rotten-fate")
SEEDS = {"a": tuple(range(100771001, 100771073)), "b": tuple(range(101853001, 101853073))}
# Family, rounds before changing tactics, announced uses needed to stop,
# Paladin continues attacking, stop on an ally's warning.
PLANS = {
    "plain": ("count", 0, 0, False, False),
    "change": ("count", 5, 5, False, False),
    "knock": ("finish", 0, 0, False, False),
    "probe": ("finish", 1, 0, False, False),
    "three": ("finish", 5, 3, False, False),
    "five": ("finish", 5, 5, False, False),
    "warn": ("finish", 5, 5, False, True),
    "parallel": ("finish", 5, 5, True, False),
    "prepared": ("finish", 5, 5, False, False),
    "sight": ("asleep", 0, 0, False, False),
    "wait": ("asleep", 0, 0, False, False),
    "rays": ("asleep", 0, 0, False, False),
    "cover": ("asleep", 0, 0, False, False),
    "guarded": ("asleep", 0, 0, False, False),
}


def questions(key):
    family, rounds, cap, alongside, alert = PLANS[key]
    extra = {}
    if family == "finish":
        extra = {"cap": cap, "parallel": alongside, "warn": alert, "rays": False}
        if key == "prepared":
            extra["forecast"] = True
    if family == "asleep":
        extra = {
            "rays": key in ("rays", "guarded"),
            "forecast": key in ("sight", "cover", "guarded"),
            "delay": 3 if key in ("wait", "cover", "guarded") else 0,
        }
    return [
        dict(
            seed=seed,
            order=list(old.ORDERS[i % 6]),
            tableMode="blind",
            pressure=rounds,
            pressureSpell="Polymorph",
            defense="spend",
            npcPolicy=policy,
            maxRounds=24,
            **extra,
        )
        for seeds in SEEDS.values()
        for i, seed in enumerate(seeds)
        for policy in ENEMIES
    ]


def finish(files):
    # Preserve the real melee knockout, but restore the awake save engine.
    # This controller never attempts another hostile spell after the knockout.
    npc = files[base.NPC].decode()
    start = npc.index("  function forceSave(")
    end = npc.index("  function resolveChime(", start)
    source = (pressure.HERE / "chime_pressure.js.inc").read_text()
    install(
        files,
        base.NPC,
        [
            (npc[start:end], source[source.index("  function forceSave(") :]),
            ("if(!conf||!alive()", "if(asleep||!conf||!alive()"),
        ],
    )
    body = files[base.POLICY].decode()
    cut = body[
        body.index("        if(target){") : body.index("        if(tryAction(s,id,'pass'))continue;\n      }")
    ]
    install(
        files,
        base.POLICY,
        [
            ("function play(s,{forecast,", "function play(s,{signals,cap,parallel,warn,forecast,"),
            (
                "export function expedition({forecast=",
                "export function expedition({cap,parallel,warn,forecast=",
            ),
            ("play(scene.player,{forecast,", "play(scene.player,{signals,cap,parallel,warn,forecast,"),
            ("let confirmedRays=0;", "let calledOff=false;"),
            ("  const reason=play(", "  const signals=[];\n  const reason=play("),
            (
                "return {scene,report:scene.finish(reason)};",
                "return {scene,signals,report:scene.finish(reason)};",
            ),
            (cut, (HERE / "veor_choices.js.inc").read_text()),
        ],
    )
    install(
        files,
        base.SCENE,
        [
            (
                "return {...o,zone:zone(id)",
                "need(pc(id).p.hp>0,'missing health');return {...o,hurt:pc(id).hp*2<=pc(id).p.hp,zone:zone(id)",
            ),
        ],
    )


def edition(root, parent, family, rule):
    require(rule in (MAIN, CONTROL) and family in ("count", "finish", "asleep"), "unbound ruling")
    src = pressure if family == "count" else knock
    files = opened(src.edition(root, parent, rule))
    if family == "finish":
        finish(files)
    install(
        files,
        base.NPC,
        [
            (
                "    return before-a.hp;",
                """    note('injury',{id,amount,before,hp:a.hp,dead:!!a.dead,round,turn});
    return before-a.hp;""",
            ),
            (
                "if(face===20){a.hp=1;",
                """if(face===20 && entropic.has(id))note('recovery-blocked',{id});
      if(face===20&&!entropic.has(id)){a.hp=1;""",
            ),
        ],
    )
    install(
        files,
        "adventure/chime_target.mjs",
        [
            ("  console.log(", (HERE / "veor_costs.js.inc").read_text() + "  console.log("),
        ],
    )
    return seal(root, files)


def execute(program, qs, workers):
    data = jobs([*NODE, str(program / "adventure/chime_target.mjs")], qs, workers, 4)
    rows = [json.loads(gzip.decompress(base64.b64decode(s, validate=True))) for s in data]
    require([r["q"] for r in rows] == qs, "unpaired inputs")
    verify_bundle(program, program.name)
    return rows


def run(work, workers):
    require(
        1 <= workers <= 16 and not work.resolve().is_relative_to(ROOT.resolve()),
        "external work and physical cores",
    )
    chime_report.sources()
    chime_report.public()
    fresh = [s for group in SEEDS.values() for s in group]
    require(len(set(fresh)) == len(fresh) and set(fresh).isdisjoint(base.SEEDS + old.SEEDS), "reused opening")
    work.mkdir()
    root = work / "assembled"
    root.mkdir()
    parent = base.dismantle_edition.build(root)
    for family in dict.fromkeys(p[0] for p in PLANS.values()):
        programs = [edition(root, parent, family, rule) for rule in (CONTROL, MAIN)]
        for name, plan in PLANS.items():
            if plan[0] != family:
                continue
            qs = questions(name)
            runs = [execute(p, qs, workers) for p in programs]
            checks = [
                {"i": i, "q": a["q"]}
                for i, (a, b) in enumerate(zip(*runs, strict=True))
                if a["won"] != b["won"]
            ]
            proof = (
                jobs([*NODE, str(base.HERE / "chime_boundary.mjs"), *map(str, programs)], checks, workers, 6)
                if checks
                else []
            )
            require([x["i"] for x in checks] == [x["i"] for x in proof], "wrong divergent subset")
            payload = {"programs": [p.name for p in programs], "runs": runs, "proof": proof}
            (work / (name + ".gz")).write_bytes(gzip.compress(encode(payload), compresslevel=3, mtime=0))
            print(
                name,
                len(qs),
                sum(x["entered"] for x in runs[0]),
                [sum(x["won"] for x in r) for r in runs],
                len(checks),
                digest(payload),
                flush=True,
            )
            for p in programs:
                verify_bundle(p, p.name)
        if family == "count":
            # Same inputs as the previous blind trial, including the old
            # 16-round horizon. Do not pool these with the fresh openings.
            qs = [q for name in ("plain", "change") for q in old.questions(name) if q["tableMode"] == "blind"]
            earlier = [execute(p, qs, workers) for p in programs]
            (work / "recheck.gz").write_bytes(gzip.compress(encode(earlier), compresslevel=3, mtime=0))
    verify_bundle(parent, parent.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
