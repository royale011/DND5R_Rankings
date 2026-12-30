"""Compare the printed chapter trigger with a failed spell save on the same turns."""

import gzip
import sys
from itertools import permutations
from pathlib import Path

from strength.storage import ROOT

from . import dismantle_edition
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
SCENE = "adventure/dismantle.mjs"
NPC = "adventure/dismantle_combat.mjs"
POLICY = "adventure/dismantle_policy.mjs"
SEEDS = tuple(n + i for n in (71543000, 83321000) for i in range(16))
RULES = ("strict", "chapter")


def edition(folder, parent, rule):
    require(rule in RULES, "unknown interpretation")
    files = opened(parent)
    for name in ("chime_rules.mjs", "chime_base.mjs"):
        files["adventure/" + name] = (HERE / name).read_bytes()
    before = files[NPC].decode()
    cut = before[before.index("  // Called only for a completed") : before.index("  function applyChime")]
    install(
        files,
        NPC,
        [
            ("export const acOf", "import {resolve} from './chime_rules.mjs';\nexport const acOf"),
            (
                cut,
                """  function resolveChime(id,usesLeft){
    confronted=true;
    return resolve({id,hp,remaining:legendary,usesLeft,policy:'"""
                + rule
                + """',
       save:()=>dice.die(20),bonus:Number(row.save?.cha??Math.floor((row.cha-10)/2))});
  }
""",
            ),
            ("if(result.outcome==='legendary-resistance')legendary--;", "if(result.spend)legendary--;"),
        ],
    )
    install(
        files, SCENE, [("const result=vecna.resolveChime(id)", "const result=vecna.resolveChime(id,chime)")]
    )
    return seal(folder, files)


def questions():
    return [
        {"seed": seed, "order": list(road), "npcPolicy": npc, "tableMode": mode}
        for seed in SEEDS
        for road in permutations([1, 2, 3])
        for npc in ("dagger", "rotten-fate")
        for mode in ("blind", "open-hp")
    ]


def run(root, out, n):
    require(
        all(not f.resolve().is_relative_to(ROOT.resolve()) for f in (root, out))
        and not out.exists()
        and 1 <= n <= 16,
        "external work required",
    )
    parent = dismantle_edition.build(root)
    out.mkdir()
    qs = questions()
    for rule in RULES:
        p = edition(root, parent, rule)
        rows = jobs([*NODE, str(p / "adventure/chime_base.mjs")], qs, n, 6)
        require([r["q"] for r in rows] == qs, "unpaired trials")
        verify_bundle(p, p.name)
        print(rule, len(rows), sum(v["won"] for v in rows), p.name, digest(rows), flush=True)
        (out / (rule + ".gz")).write_bytes(
            gzip.compress(encode({"program": p.name, "trials": rows}), mtime=0)
        )
    verify_bundle(parent, parent.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
