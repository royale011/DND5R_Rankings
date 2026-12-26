"""New seeds, one route each, confronting both declared enemy tactics."""

import gzip
import sys
from itertools import permutations
from pathlib import Path

from strength.storage import ROOT

from . import chime_pressure as study
from .chain_catalog import require
from .stone_days import NODE, jobs
from .validation import digest, encode, verify_bundle

SEEDS = tuple(n + i for n in (93591000, 97283000) for i in range(72))
ORDERS = tuple(permutations([1, 2, 3]))


def questions(plan):
    n, spell, guard = study.PLANS[plan]
    return [
        {
            "pressure": n,
            "pressureSpell": spell,
            "defense": guard,
            "order": list(ORDERS[i % 6]),
            "seed": s,
            "tableMode": hp,
            "npcPolicy": enemy,
        }
        for i, s in enumerate(SEEDS)
        for hp in ("blind", "open-hp")
        for enemy in ("dagger", "rotten-fate")
    ]


def run(root, out, n):
    require(
        1 <= n <= 16 and all(not a.resolve().is_relative_to(ROOT.resolve()) for a in [root, out]),
        "physical workers",
    )
    out.mkdir()
    parent = study.original.dismantle_edition.build(root)
    for rule in study.original.RULES:
        p = study.edition(root, parent, rule)
        for plan in study.PLANS:
            qs = questions(plan)
            lines = jobs([*NODE, str(p / "adventure/chime_target.mjs")], qs, n, 4)
            import base64
            import json

            rows = [json.loads(gzip.decompress(base64.b64decode(x, validate=True))) for x in lines]
            require([x["q"] for x in rows] == qs, "wrong scene")
            key = rule + "-" + plan
            (out / (key + ".gz")).write_bytes(
                gzip.compress(encode({"program": p.name, "trials": rows}), compresslevel=3, mtime=0)
            )
            print(key, len(rows), sum(x["won"] for x in rows), digest(rows), flush=True)
            verify_bundle(p, p.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
