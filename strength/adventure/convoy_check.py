"""Verify completed cells and checkpoint outside the sync tree. No partial results are ranked."""

import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import convoy_audit as audit
from . import convoy_inputs as info
from .chain_catalog import require
from .live_pilot import sha
from .ritual_trials import load, record
from .validation import digest, verify_bundle


def inventory():
    return {p.name: sha(p.read_bytes()) for p in [Path(audit.__file__), Path(__file__), Path(info.__file__)]}


def cells():
    return product(("repeat", "archive"), (1, 2), info.PEOPLE, info.SIDES)


def name(src, lv, driver, side):
    return f"{src}-{lv}-{driver}-{side}"


def check(routes, out, old, new, partial=False):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    out.mkdir(parents=True, exist_ok=True)
    codes = info.trial.programs(old / "clock", routes)
    info.prior.public()
    stamp = inventory()
    for src, lv, role, side in cells():
        tag = name(src, lv, role, side)
        path = routes / (tag + ".gz")
        if partial and not path.exists():
            continue
        signature = sha(path.read_bytes())
        if (out / (tag + ".gz")).exists():
            past = load(out, tag)
            require(
                (past["archive"], past["programs"], past["verifiers"]) == (signature, codes, stamp),
                "changed stage",
            )
            continue
        obs = info.observations(old, new, src, side)
        data = load(routes, tag)
        require(
            [x["q"] for x in data] == info.trial.queries(side, src, role, lv) and len(data) == 512,
            "missing replay",
        )
        profiles = info.sheet(old / "clock", lv, side)
        group = {m: {} for m in info.MODES}
        rows = []
        for x in data:
            k = info.a.addr(x)
            group[k[2]][k[:2]] = x
            try:
                r = audit.inspect(x, side, obs[k], profiles)
            except Exception:
                print(tag, k, x["reason"], flush=True)
                raise
            rows.append(dict(r, source=src))
        grid = info.j.grid.choose(group, info.a.audit.geometry)
        claim = {
            "programs": codes,
            "archive": signature,
            "raw": [len(data), digest(data)],
            "rows": rows,
            "grid": grid,
            "verifiers": stamp,
        }
        record(out, tag, claim)
        print(
            tag,
            len(rows),
            sum(r["cargo"] for r in rows),
            sum(r["escort"] for r in rows),
            grid["primary"],
            flush=True,
        )
    for code in codes.values():
        verify_bundle(routes / "programs" / code, code)


if __name__ == "__main__":
    check(*(Path(p) for p in sys.argv[1:5]), "--partial" in sys.argv)
