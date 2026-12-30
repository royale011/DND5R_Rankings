"""Use the issued book menu and signed legacy vectors to bound possible reuse.
No matching number by itself justifies reusing a future observation.
"""

import json
import sys
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

from strength import range_check
from strength.adventure import capacity_shelves as census
from strength.adventure import inputs
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest
from strength.scoring import Scores
from strength.storage import read_only


def covered():
    publication = data(range_check.BASELINE)
    keys = {(t["身份"], t["书目"]): t["书目版本身份"] for t in publication}
    folder = ROOT / "data/strength"
    matrix = Scores(
        folder
        / "local"
        / json.loads((folder / "current.json").read_bytes())["release"],
        include_keys=set(keys.values()),
    )
    ids = {matrix.by_key[canonical].id: k for k, canonical in keys.items()}
    flags = {}
    with closing(read_only(matrix.path)) as db:
        for (
            sid,
            lv,
            team,
            match,
        ) in db.execute("""SELECT a.subject,a.level,a.team,a.layout=b.layout AND a.values_f64le=b.values_f64le
          FROM level_basis a JOIN level_basis b ON a.subject=b.subject AND a.level=b.level AND a.team=b.team
          WHERE a.environment=0 AND b.environment=1"""):
            if sid in ids:
                k, s = ids[sid]
                flags[k, lv, s, team] = bool(match)
    return flags


def measure(src, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "new directory",
    )
    rows = [
        json.loads(s)
        for f in sorted(src.glob("*.jsonl"))
        for s in f.read_bytes().splitlines()
    ]
    old = covered()
    legacy = {(k, lv, s): choices for k, lv, s, choices in rows}
    require(
        len(legacy) == len(rows) == 11520 and len(old) == 23040, "different coverage"
    )
    summary = defaultdict(Counter)
    proof = defaultdict(list)
    with inputs.full_vocabulary():
        import settings

        for (key, l, s), choices in sorted(legacy.items()):
            v = choices[0]
            count = v[0]
            sameMenu = s == "related" and v == legacy[key, l, "same"][0]
            share = settings.fraction(key, l)
            match = old[key, l, s, 0] and old[key, l, s, 1]
            require(0 <= share <= 1, "setting")
            group = summary[l]
            group.update(
                books=1,
                profiles=count,
                duplicate=count * sameMenu,
                neutral=int(share == 0),
                matched=int(match),
                screen=int(share == 0 and match),
                screenCards=count * (share == 0 and match),
            )
            proof[l].append([key, s, v, share, old[key, l, s, 0], old[key, l, s, 1]])
    out.mkdir()
    require(
        census.summarize(rows)
        == [
            {
                k: int(v) if v.isdigit() else False if v == "False" else v
                for k, v in t.items()
            }
            for t in data(census.ROOT / "docs/work-notes/capacity-20261227/shelves.csv")
        ],
        "menu drift",
    )
    print(
        save(
            out,
            "reuse",
            [
                {"level": l, **g, "digest": digest(proof[l]), "rankEligible": False}
                for l, g in sorted(summary.items())
            ],
        )
    )
    print(sum(summary.values(), Counter()))


if __name__ == "__main__":
    measure(*map(Path, sys.argv[1:]))
