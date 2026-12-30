"""Paired cargo-first and rescue-first replays plus independently activated sentry assumptions."""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import captive_order as order
from . import wagon_edition as ed
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle

TRIAL = order.trial
SIDES = TRIAL.SIDES
ARMS = ("pursue", "deliver", "missing", "alert", "quiet", "unled")
# The approach, not the subsequent request or success, determines the opening.
PARENT = {"missing": "deliver", "alert": "deliver", "quiet": "deliver", "unled": "pursue"}


def query(q, name):
    first = name in ("deliver", "missing", "alert", "quiet")
    alarm = {"missing": "overdue", "alert": "alarm", "quiet": "post"}.get(name, "report")
    opt = {
        **TRIAL.BASE,
        "path": "unguided" if first or name == "unled" else "traps",
        "signal": "post" if alarm == "post" else "chief",
    }
    return dict(
        q, captive=opt, freight={"order": "deliver" if first else "pursue", "watch": alarm, "cargo": 2000}
    )


def active(x, name):
    c = x["checkpoint"]
    if name in ("missing", "alert"):
        return c["openH6"] and not c["bolted"]
    if name == "quiet":
        return bool(c["bolted"])
    if name == "unled":
        return c.get("escort", {}).get("passed", False)
    return True


def cases(side, name, parent):
    return [
        query(q, name)
        for q in TRIAL.inputs(side)
        if parent is None or active(parent[TRIAL.addr({"q": q})], name)
    ]


def match(side, name, parent, raw):
    qs = cases(side, name, parent)
    require([x["q"] for x in raw] == qs, "missing route")
    result = dict(parent or {})
    result.update((TRIAL.addr(x), x) for x in raw)
    require(len(result) == 1024, "partial rerun")
    return result


def programs(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "outside sync")
    codes = load(root, "links")
    require(codes == order.public()["runners"], "changed parent")
    return {k: ed.build(out / "programs", root / "programs" / p).name for k, p in codes.items()}


def run(root, out, n, tags):
    require(1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external and physical")
    out.mkdir(exist_ok=True)
    codes = programs(root, out)
    if (out / "links.gz").exists():
        require(load(out, "links") == codes, "program drift")
    else:
        record(out, "links", codes)
    for name in tags or ARMS:
        require(name in ARMS, "unknown route")
        for side in SIDES:
            base = PARENT.get(name)
            parent = match(side, base, None, load(out, base + "-" + side)) if base else None
            key = name + "-" + side
            qs = cases(side, name, parent)
            print(key, len(qs), flush=True)
            if (out / (key + ".gz")).exists():
                raw = load(out, key)
            else:
                raw = ed.ed.grid.play(out, codes, qs, side, n)
                record(out, key, raw)
            whole = match(side, name, parent, raw)
            print(
                key,
                sum(r["goals"][0] is True for r in whole.values()),
                sum(r["delivered"] for r in whole.values()),
                digest(raw),
                flush=True,
            )
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
