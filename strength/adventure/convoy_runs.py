"""Real road, one committed wagon and the remaining rescue team, on one session."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import convoy_edition as ed
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

j = ed.base.trial


def queries(side, source, role, level):
    require(role in ed.PEOPLE and source in ed.base.BLOCKS, "unknown side or role")
    block = j.run.cases(side, "pursue", None) if source == "archive" else ed.base.questions(side, "pursue")
    return [dict(v, driver=role) for v in block if v["level"] == level]


def programs(clock, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "outside sync")
    parent = ed.base.gate.public()["clock"]["pursue"]
    require(load(clock, "pursue-links") == parent, "wrong base")
    root = out / "programs"
    root.mkdir(parents=True, exist_ok=True)
    codes = {k: ed.build(root, clock / "programs" / v).name for k, v in parent.items()}
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "changed child")
    else:
        record(out, "links", codes)
    return codes


def run(clock, out, n, source, level, limit, roles):
    require(1 <= n <= 16 and level in (1, 2) and 0 <= limit <= 256, "physical workers")
    codes = programs(clock, out)
    for role in roles or ed.PEOPLE:
        for side in j.run.SIDES:
            qs = queries(side, source, role, level)
            if limit:
                ids = list(dict.fromkeys(x["seed"] for x in qs))[:limit]
                qs = [x for x in qs if x["seed"] in ids]
            key = f"{source}-{level}-{role}-{side}"
            print(key, len(qs), flush=True)
            if not (out / (key + ".gz")).exists():
                batch = j.stage.ed.ed.grid.play(out, codes, qs, side, n)
                record(out, key, batch)
            batch = load(out, key)
            require([r["q"] for r in batch] == qs, "missing records")
            print(
                key,
                len(batch),
                sum(bool(x["haul"].get("split")) for x in batch),
                sum(x["delivered"] for x in batch),
                digest(batch),
                flush=True,
            )
    for v in codes.values():
        verify_bundle(out / "programs" / v, v)


if __name__ == "__main__":
    run(
        Path(sys.argv[1]),
        Path(sys.argv[2]),
        int(sys.argv[3]),
        sys.argv[4],
        int(sys.argv[5]),
        int(sys.argv[6]),
        sys.argv[7:],
    )
