"""Replay every already split start where nobody was due at H3. No pseudo-zeros."""

import sys
from itertools import product
from pathlib import Path

from . import responder_runs as base
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle


def admission(home, journeys, c, side):
    key = f"ordinary-{c}-{side}"
    raw = load(journeys, key)
    previous = load(home, key)
    hit = {base.k.p.I.a.addr(v) for v in previous if v["contact"]["operation"]["pack"]["alarm"]}
    require([x["q"] for x in raw] == base.k.before.queries("ordinary", c, side), "different enrollment")
    qs = [
        dict(v["q"], kennel="ordinary", replacement="local", relay="call", behavior="join")
        for v in raw
        if base.k.p.I.a.addr(v) not in hit
    ]
    require(len(qs) + len(hit) == len(raw), "different dispatch set")
    return qs


def process(home, journeys, out, n):
    require(1 <= n <= 16, "physical cores")
    codes = base.programmes(home, out)
    for c, side in product(base.CASES, base.SIDES):
        allq = admission(home, journeys, c, side)
        name = f"base-{c}-{side}"
        if not (out / (name + ".gz")).exists():
            gathered = []
            for i in range(0, len(allq), 24):
                tag = f"{name}-{i}"
                qs = allq[i : i + 24]
                if not (out / (tag + ".gz")).exists():
                    record(out, tag, base.k.p.I.j.stage.ed.ed.grid.play(out, codes, qs, side, n))
                data = load(out, tag)
                require([x["q"] for x in data] == qs, "wrong roster")
                gathered.extend(data)
                print(tag, len(data), sum(t["delivered"] for t in data), flush=True)
            record(out, name, gathered)
        data = load(out, name)
        require(
            [x["q"] for x in data] == allq
            and not any(x["contact"]["operation"]["pack"]["arrival"] for x in data),
            "new contact in common population",
        )
        print(name, len(data), digest(data), flush=True)
    for code in codes.values():
        verify_bundle(out / "programs" / code, code)


if __name__ == "__main__":
    process(*(Path(t) for t in sys.argv[1:4]), int(sys.argv[4]))
