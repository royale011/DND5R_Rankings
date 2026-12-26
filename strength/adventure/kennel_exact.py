"""Enumerate consequences of all possible times of the two chain successes.

Only the pack's check is conditioned. All other event keys remain intact.
Repeated deployments use the same lineage and do not become new observations.
"""

import base64
import gzip
import json
import sys
from collections import defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import kennel_runs as scene
from .chain_catalog import require
from .ritual_trials import load, record
from .validation import digest, verify_bundle
from .well_grid import source

ARMS = ("bond", "fire", "stand", "guarded", "immediate", "loose")
FIRST = F(7, 20)
SECOND = F(12, 20)


def op(x):
    return x["contact"]["operation"]


def pack(x):
    return op(x)["pack"]


def who(q):
    return q["posture"], q["level"], q["seed"], q["grid"]


def identity(x):
    q = x["q"]
    return who(q), tuple(q.get("forced", []))


def given(xs, s):
    return [x for c in scene.before.earlier.early.LOCATIONS for x in xs[c, s] if pack(x)["provoked"]]


def key(arm, side, passage):
    return f"{arm}-{side}-{passage}"


def play(upstream, links, qs, side, n):
    result = {}
    for level in (0,) if side == "full" else (1, 2):
        queries = [q for q in qs if level == 0 or q["level"] == level]
        if not queries:
            continue
        code = links[str(level or "main")]
        path = upstream / "programs" / code
        verify_bundle(path, code)
        output = source.stone_days.jobs(
            [*source.stone_days.NODE, str(path / source.HARNESS), str(path), "event"], queries, n, 2
        )
        for q, v in zip(queries, output, strict=True):
            x = json.loads(gzip.decompress(base64.b64decode(v, validate=True)))
            require(x["q"] == q and identity(x) not in result, "changed or repeated intervention")
            result[identity(x)] = x
    return [result[who(q), tuple(q.get("forced", ()))] for q in qs]


def stages(old, arm, side, query):
    originals = given(old, side)
    index = {who(x["q"]): x for x in originals}
    require(len(index) == len(originals), "duplicate subject")

    def stage(tag, plans):
        qs = [dict(index[k]["q"], forced=list(t)) for k, t in plans]
        rows = query(tag, qs)
        require([r["q"] for r in rows] == qs, "changed branches")
        return {identity(r): r for r in rows}

    no = stage("none", [(k, ()) for k in index])
    counts = {k: pack(v)["checks"] for (k, _), v in no.items()}
    # Only 'loose' can react to the first success. Other actors see the
    # effort, never the DC. Put all equivalent first successes at check one.
    first = stage(
        "loosen",
        [(k, (i,)) for k, n in counts.items() for i in range(1, (n if arm == "loose" else min(n, 1)) + 1)],
    )
    second = stage(
        "break", [(k, (i, j)) for (k, (i,)), x in first.items() for j in range(i + 1, pack(x)["checks"] + 1)]
    )
    weights = defaultdict(F)
    for k, n in counts.items():
        weights[k, ()] = (1 - FIRST) ** n
        for i in range(1, n + 1):
            start = i if arm == "loose" else 1
            a = first[k, (start,)]
            last = pack(a)["checks"]
            require(last >= i and (arm == "loose" or last == n), "first success changed hidden policy")
            cost = (1 - FIRST) ** (i - 1) * FIRST
            weights[k, (start,)] += cost * (1 - SECOND) ** (last - i)
            for j in range(i + 1, last + 1):
                weights[k, (start, j)] += cost * (1 - SECOND) ** (j - i - 1) * SECOND
        require(sum(v for (actor, _), v in weights.items() if actor == k) == 1, "missing outcomes")
    require(set(weights) == no.keys() | first.keys() | second.keys(), "unused branch")
    return index, no | first | second, dict(weights)


def run(home, work, n, arms):
    require(
        not work.resolve().is_relative_to(ROOT.resolve()) and 1 <= n <= 16 and set(arms) <= set(ARMS),
        "external or physical limit",
    )
    work.mkdir(exist_ok=True, parents=True)
    links = load(home, "links")
    for arm, side in product(arms or ARMS, scene.p.I.SIDES):
        base = {(c, side): load(home, f"{arm}-{c}-{side}") for c in scene.before.earlier.early.LOCATIONS}

        def collect(tag, qs, arm=arm, side=side):
            name = key(arm, side, tag)
            if not (work / (name + ".gz")).exists():
                record(work, name, play(home, links, qs, side, n))
            saved = load(work, name)
            print(name, len(saved), digest(saved), flush=True)
            return saved

        stages(base, arm, side, collect)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]), sys.argv[4:])
