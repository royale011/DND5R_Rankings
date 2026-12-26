"""At room 7, buy short-rest benefits with a real daily use instead of waiting."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import daystart_trials as base
from .chain_catalog import require
from .cove_eye_edition import install
from .validation import digest, encode, verify_bundle

CASES = {"prayer": "march", "prayer-quiet": "quiet"}


def prepare(who, name):
    return [{**q, "road": {**q["road"], "prayer": True}} for q in base.prepare(who, CASES[name])]


def programs(root, out):
    actors = {}
    for name, origin in base.relief_workshop.actors(root).items():
        files = base.seal.files(base.edition(origin))
        # Reuse the previous paid prayer implementation. All are present,
        # awake and touching in the pillar room. No simultaneous ritual.
        install(
            files,
            "workshop.mjs",
            [
                ("()=>beforeWard()&&!prepLedger.prayer", "()=>onApproach()&&!prepLedger.prayer"),
                (
                    "need(ctx.paid&&beforeWard()&&!prepLedger.prayer",
                    "need(ctx.paid&&onApproach()&&!prepLedger.prayer",
                ),
            ],
        )
        actors[name] = base.seal.seal(origin.parent, files)
    files = base.seal.files(base.driver(out).parent)
    install(
        files,
        "daystart_route.mjs",
        [
            (
                "  if(plan.pause){",
                """  if(plan.prayer){
    assert.ok(!plan.pause && !plan.query && !plan.early);
    const healer=pc('cleric').di;
    cast(healer?'cleric':'wizard',healer?'pray':'copy-pray',2);
    assert.ok(h.prep().prayer && war.slots[4]===4);
  }
  if(plan.pause){""",
            )
        ],
    )
    return base.seal.seal(out, files) / "driver.mjs", actors


def run(root, out, workers):
    require(
        1 <= workers <= 16 and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "external physical workers",
    )
    out.mkdir()
    program, actors = programs(root, out)
    pins = json.loads((base.HERE / "daystart_sources.json").read_bytes())["prayer"]
    require(
        program.parent.name == pins["driver"] and {k: v.name for k, v in actors.items()} == pins["versions"],
        "changed billing",
    )
    for name in CASES:
        for who, actor in actors.items():
            rows = base.old.trial.execute(program, actor, prepare(who, name), workers)
            verify_bundle(actor, actor.name)
            key = name + "-" + who
            (out / (key + ".json.gz")).write_bytes(gzip.compress(encode(rows), compresslevel=3, mtime=0))
            print(key, len(rows), digest(rows), sum("goal" in r for r in rows), flush=True)
    verify_bundle(program.parent, program.parent.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
