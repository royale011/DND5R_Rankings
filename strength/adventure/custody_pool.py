"""Replay the fork from the road, then branch at the observed H2 window.

An opening's original d4 is authoritative until the start of a new branch.
A model condition cannot select a seed, a die, or a different preamble.
"""

import sys
from pathlib import Path

from strength.storage import ROOT

from . import custody_reach as reach
from . import custody_run as core
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

c = core.c
f = core.f
ARMS = ("loose", "attempt", "approach", "willing", "signal", "call")
KEYS = ("main", "1", "2")


def bind(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external only")
    dst = out / "programs"
    dst.mkdir(parents=True, exist_ok=True)
    codes = {}
    for k, code in load(root / "line", "links").items():
        loc = root / "line" / "programs" / code
        verify_bundle(loc, code)
        files = opened(loc)
        reach.walk(files)
        codes[k] = seal(dst, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "different program")
    return codes


def main_requests(home):
    pools = {k: {} for k in KEYS}
    for g in f.groups():
        tag = c.name(g)
        before = load(home / "route", tag)
        require([x["q"] for x in before] == f.requests(*g), "new road decisions")
        name = "main" if g[2] == "full" else str(g[3])
        for x in before:
            q = dict(x["q"], lanePlan="both", custody="quiet")
            pools[name].setdefault(digest(q), q)
    return {k: list(t.values()) for k, t in pools.items()}


def complement(x):
    if not x["contact"]:
        return []
    face = c.v.wave(x)["asked"]
    return [dict(x["q"], d4=d) for d in range(1, 5) if face and face != d]


def paired(y):
    return bool(y["contact"] and c.v.op(y)["interruptions"])


def requests(data):
    return [dict(x["q"], custody=arm) for x in data if paired(x) for arm in ARMS]


def run(home, root, n, phase):
    require(1 <= n <= 16 and phase in ("pilot", "full", "controls"), "physical")
    out = root / ("trial" if phase == "pilot" else "pool")
    codes = bind(root, out)
    pooled = main_requests(home)
    for key in KEYS:
        name = "aid-" + key
        qs = pooled[key]
        data = c.launch(out, name, codes[name], qs if phase != "pilot" else qs[:3], n)
        key2 = "faces-" + key
        missing = [q for x in data for q in complement(x)]
        rest = c.launch(out, key2, codes[key2], missing, n) if missing else []
        for tag, cohort in ((name, data), (key2, rest)):
            extra = requests(cohort)
            print(tag, "snap", len(extra), "episodes", len(cohort), flush=True)
            if phase == "controls" and extra:
                c.launch(out, tag + "-reaction", codes[tag], extra, n)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4])
