"""Route control. Test preparedness for each individual exit, never grant a free group fall."""

import json
import subprocess
from pathlib import Path

from . import ironrot_paths
from .chain_catalog import require
from .grid_policy import choose, consistent
from .ironrot_grid import gap
from .landro_return import Opening, leave


def audit(mode, height, paths):
    z = int(height)
    require(len(paths) == 4 and z in (15, 30), "wrong throat section")
    for i, path in enumerate(paths):
        x = 5 * (i % 2)
        side = 10 if x else -5
        expected = ([[side, 10, z]] if i >= 2 else []) + [[x, 5, z]]
        expected.extend([x, 0, h] for h in range(z, -1, -5))
        expected.extend([[x, 5, 0]] + [[side if i >= 2 else x, y, 0] for y in range(10, 36, 5)])
        require(path["cells"] == expected and path["start"] == expected[0], "inconsistent routes")
        consistent(path["links"] == [gap(mode, path["start"], q["start"]) for q in paths], "range mismatch")
        # The side lane takes its second diagonal after a vertical section.
        prices = [5] * (len(expected) - 1)
        if mode == "alternating" and i >= 2:
            prices[z // 5 + 3] = 10
        consistent(path["prices"] == prices, "lost diagonal parity")
    require(len({tuple(p["cells"][-2]) for p in paths}) == 4, "occupied ledge")


def maps():
    mouth = json.loads(
        subprocess.check_output(["node", str(Path(__file__).with_name("roles_mouth.mjs"))], timeout=10)
    )
    a = choose(mouth, audit)
    shaft, b = ironrot_paths.build()
    exclusions = {**a["quarantined"], **b["quarantined"]}
    return {m: (shaft[m]["85"], mouth[m]) for m in mouth if m not in exclusions}, {
        "primary": "alternating" if exclusions else "square",
        "quarantined": exclusions,
    }


def descend(crew, paths, rng, secured, who, loose, turns=9):
    from types import SimpleNamespace

    require(turns in (7, 8, 9, 10), "unknown deadline")
    rule = SimpleNamespace(**(vars(Opening(reuse=True)) | {"turns": turns}))
    return leave(crew, paths, rule, rng, secured, who, loose)


def feather(people, needed=4):
    # Plan successive jumps, one per round, with the caster last. Each
    # landing is a *separate* trigger. No retroactive shared casting.
    return next(
        (q for q in people if q.hp and "Feather Fall" in q.available and sum(q.slots) >= needed), None
    )


def ledge(people, paths, mode, *, air, rope, who, loose, turns=9, mixed=False):
    require(all(p.hp for p in people), "assisted departure unresolved")
    fliers = {p.i for p in people if air or mixed and p.flying}
    guide = None if air else feather(people, 4 - len(fliers))
    require(air or rope and guide, "no paid route")
    if loose:
        people[who].carry = True
    # One joined rope within reach of both shaft cells. The next
    # climber waits until the first has cleared their vertical section.
    positions = [0] * 4
    out = set()
    jumps = 0
    for rnd in range(1, turns + 1):
        for i, p in enumerate(people):
            if i in out:
                continue
            p.react = True
            p.spent = False
            cells = paths[i]["cells"]
            flies = i in fliers
            rate = 60 if flies and not p.boot else p.h.entry.seat.speed
            height = cells[0][2]
            # Disengage in the first round of the stated pressure control.
            budget = (rate if rnd == 1 else 2 * rate) - (rate // 2 if p.prone else 0)
            p.prone = False
            k = positions[i]
            blocked = {
                tuple(paths[j]["cells"][v]) for j, v in enumerate(positions) if i != j and j not in out
            }
            parity = 0
            while k < len(cells) - 2:
                a, b = cells[k : k + 2]
                if (
                    not flies
                    and a[2] == height
                    and a[2] != b[2]
                    and any(0 < paths[j]["cells"][positions[j]][2] < height for j in range(4) if i != j)
                ):
                    break
                diag = sum(x != y for x, y in zip(a, b, strict=True)) > 1
                cost = (
                    5
                    + 5 * int(not flies and a[2] != b[2])
                    + 5 * int(diag and mode == "alternating" and parity)
                )
                if cost > budget:
                    break
                parity ^= int(diag)
                budget -= cost
                k += 1
                if tuple(b) not in blocked:
                    positions[i] = k
            if positions[i] != len(cells) - 2:
                continue
            if flies:
                if budget >= 5 and (p is not guide or len(out) == 3):
                    out.add(i)
            elif (
                budget >= 10
                and guide.react
                and all(j in out or v == len(paths[j]["cells"]) - 2 for j, v in enumerate(positions))
                and (p is not guide or len(out) == 3)
            ):
                require(gap(mode, cells[-1], paths[guide.i]["cells"][-2]) <= 60, "unseen jump")
                require(guide.pay("Feather Fall", 1), "lost reaction casting")
                guide.react = False
                out.add(i)
                jumps += 1
        if len(out) == 4:
            break
    return out, rnd, jumps, positions
