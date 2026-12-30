"""Check the exact previous totals, independently enumerate every reachable die and validate a paid branch."""

import csv
import gzip
import json
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import cache
from itertools import product
from pathlib import Path
from time import perf_counter_ns as tick

from court import PROOF, attempt, evaluate, panel, witness

from strength.adventure import nightsea_terms as sea
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

MODES = ("plain", "mean", "flash", "spent", "far", "hidden")
COLUMNS = "accept wind uses gain providers self conditional offers".split()


def peak_rss():
    """Optional process diagnostic. Never substitute zero for an unavailable reading."""
    if sys.platform == "win32":
        return None
    import resource

    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def archive(positions):
    with gzip.open(sea.PUBLIC / "methods.csv.gz", "rt", encoding="utf-8-sig") as f:
        return {
            (x["identity"], x["support"]): F(x["copy"])
            for x in csv.DictReader(f)
            if x["identity"] in positions
            and not x["variant"]
            and x["support"] in ("plain", "mean")
        }


@cache
def exact(check, wind, bonus):
    n = pass_count = spent = support = 0
    for dice in product(range(1, 21), repeat=1 + check.advantage):
        total = max(*dice, check.floor) + check.modifier
        for extra in range(1, 11) if wind else (0,):
            n += 1
            retry = total < 14 and bonus > 0
            support += retry
            now = total + bonus * int(retry)
            spent += int(now < 14 <= now + extra)
            pass_count += now + extra >= 14
    return F(pass_count, n), F(spent, n), F(support, n)


def expected(team, mode):
    plain = mode == "plain"
    stats = tuple(p[0] for p in team)
    h, die = sea.lead(stats, (0,), "plain" if plain else "mean")
    candidates = [
        i
        for i, z in enumerate(stats)
        if z[0] == (h.modifier, h.trained, h.floor == 10, bool(die))
    ]
    if plain:
        candidates = [
            i
            for i, z in enumerate(stats)
            if z[0][:3] == (h.modifier, h.trained, h.floor == 10)
        ]
    leader = min(candidates)
    sources = [
        (-adj, int(leader != i), i)
        for i, (_, n, adj) in enumerate(team)
        if n >= 7 and (mode == "flash" or (mode in ("far", "hidden") and i == leader))
    ]
    bonus = -min(sources)[0] if sources else 0
    return exact(h, die, bonus), leader, min(sources)[2] if sources else None


def rebuild(path, output):
    begin = tick()
    rows = panel(path)
    names = {k for k, *_ in rows}
    require(len(names) == 4 and len(rows) == 1144, "position")
    old = archive(names)
    require(len(old) == 8, "old no-support cells")
    groups = defaultdict(Counter)
    examples = None
    joined = []
    checks = Counter()
    active = set()
    for mode in MODES:
        results = evaluate(rows, mode)
        for k, trio, profiles in rows:
            val = results[k, trio]
            joined.append([k, "/".join(trio), mode, *[str(val[a]) for a in COLUMNS]])
            groups[k, mode].update(val)
            for team, w in profiles:
                after, used, doc = attempt(team, mode)
                (ok, wind, charge), speaker, supplier = expected(team, mode)
                require(
                    (after, used) == (ok, wind) and charge == (doc[4] if doc else 0),
                    "exact outcomes",
                )
                if doc:
                    require(
                        doc[2].actor == supplier
                        and doc[1] == speaker
                        and doc[3].charges == 0
                        and not doc[3].reaction,
                        "wrong contributor",
                    )
                if mode == "flash":
                    active.add(team)
                    checks["cells"] += 1
                    checks["offers"] += doc[0] if doc else 0
                    checks["conditional"] += int(doc is not None)
                    checks["canFail"] += int(charge > 0)
                    checks["helps"] += int(after > attempt(team, "mean")[0])
                    if doc and k == "Ref" and supplier != speaker and examples is None:
                        c, die = sea.lead(tuple(p[0] for p in team), (0,), "mean")
                        if die or c.floor != 1:
                            continue
                        face = 13 - c.modifier
                        if face < 1 or face > 20:
                            continue
                        branches = {
                            arm: witness(team, [face] * (1 + c.advantage), arm)
                            for arm in ("flash", "spent", "hidden", "far")
                        }
                        require(
                            bool(branches["flash"]["proposal"])
                            and all(
                                not branches[x]["proposal"]
                                for x in ("spent", "hidden", "far")
                            ),
                            "demonstration",
                        )
                        examples = dict(
                            subject=k,
                            companions=trio,
                            team=team,
                            weight=str(w),
                            branches=branches,
                        )
    for k in names:
        for mode in ("plain", "mean"):
            require(
                groups[k, mode]["accept"] / 286 == old[k, mode], "changed publication"
            )
        require(groups[k, "spent"] == groups[k, "mean"], "spent reaction")
    require(examples is not None, "no check")
    checks["distinct"] = len(active)
    checks["distinctOffers"] = sum(
        attempt(team, "flash")[2][0] for team in active if attempt(team, "flash")[2]
    )
    checks["distinctJobs"] = sum(
        attempt(team, "flash")[2] is not None for team in active
    )
    totals = [
        [k, mode, *[str(groups[k, mode][a]) for a in COLUMNS]]
        for k, mode in sorted(groups)
    ]
    output.mkdir()
    signature = digest(joined)
    with (output / "cells.json.gz").open("xb") as f:
        f.write(gzip.compress(encode(joined), mtime=0))
    require(
        digest(json.loads(gzip.decompress((output / "cells.json.gz").read_bytes())))
        == signature,
        "wrong table",
    )
    (output / "checked.json").write_bytes(
        encode(
            dict(
                eligible=False,
                proof=PROOF,
                prior=sea.LEVEL,
                cells=signature,
                columns=COLUMNS,
                checked=checks,
                example=examples,
                aggregate=totals,
            )
        )
    )
    print(
        checks,
        signature,
        tick() - begin,
        peak_rss(),
    )


if __name__ == "__main__":
    rebuild(*(Path(p) for p in sys.argv[1:]))
