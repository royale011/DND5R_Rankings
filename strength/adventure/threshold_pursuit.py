"""One visible return target, one activation, no extra Dash or foreknowledge."""

import json
from functools import lru_cache
from heapq import heappop, heappush
from itertools import product

from . import dens_grid as grid
from . import recognition_archive as prior
from . import recognition_sources as earlier
from . import recognition_trials as original
from . import threshold_archive as archive
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE
from .validation import digest, encode

STARTS = HERE / "threshold_intercepts.json"


def distance(m, pos, to):
    return min(
        (
            grid.span(m, v, to)
            for z in (0, 5)
            for v in grid.squares((*pos[:2], z), 2)
            if grid.segment(tuple(v), tuple(to))
        ),
        default=999,
    )


@lru_cache(maxsize=256)
def close(m, origin, other, to):
    # The owl is at 10 ft over the floor. A Large ground creature
    # occupies four ground squares and can reach from its upper half.
    if not 10 < distance(m, origin, to) <= 50:
        return None
    occupied = set(grid.squares(other, 2))

    def free(q):
        return all(
            pt not in occupied and not grid.wall(pt) and not grid.water(pt)
            for pt in grid.squares(q, 2)
        )

    require(free(origin), "invalid starting footprint")
    queue = [(0, origin, 0, [origin])]
    seen = set()
    while queue:
        ft, p, phase, path = heappop(queue)
        if (p, phase) in seen:
            continue
        seen.add((p, phase))
        if distance(m, p, to) <= 10:
            return {
                "origin": list(origin),
                "other": list(other),
                "target": list(to),
                "feet": ft,
                "cells": list(map(list, path)),
            }
        for dx, dy in product((-5, 0, 5), repeat=2):
            if dx == dy == 0:
                continue
            point = p[0] + dx, p[1] + dy, 0
            cost, odd = grid.price(m, p, point, phase)
            if ft + cost > 40 or (point, odd) in seen:
                continue
            if all(free(x) for x in grid.sweep(p, point)):
                heappush(queue, (ft + cost, point, odd, path + [point]))
    return None


def opportunity(m, r):
    f = r["route"]
    initial = [[5 * x, 5 * y, 0] for x, y in grid.MAP["sentries"]]
    trail = []
    for x in f["watch"]:
        k = x["k"]
        initial[k] = (x["trail"] or {}).get("cells", [x["from"]])[-1]
        if x.get("close"):
            return (x["round"], k, x["close"], digest(trail), x["recharge"])
        if (
            x["round"] > 2
            and 18 <= x["i"] <= 35
            and x["recharge"] in (1, 2, 3, 4)
            and not x.get("trail")
            and x["last"] is not None
        ):
            goal = (*grid.TRACK[x["i"]][:2], 10)
            path = close(m, tuple(initial[k]), tuple(initial[1 - k]), goal)
            if path:
                return (x["round"], k, path, digest(trail), x["recharge"])
        trail.append(x)
    return None


def selected():
    keys, paths = json.loads(STARTS.read_bytes())
    require(
        keys == sorted(keys) and len(keys) == len(set(map(tuple, keys))),
        "bad chase list",
    )
    return set(map(tuple, keys)), paths


def choices(points):
    routes = {digest(v[2]): v[2] for v in points.values()}
    return encode([sorted(points), [routes[k] for k in sorted(routes)]])


def select(root):
    active = {}
    for tag in ("damage", "gate", "edge"):
        if tag == "damage":
            records = prior.restore(earlier.signed(original.PUBLIC, tag), tag)
        else:
            records = archive.restore(
                archive.ledger.read(root / (tag + "-packed"), tag), tag
            )
        for k, _, r in records:
            if k[-1] == "dodge":
                continue
            option = opportunity(k[0], r)
            if option:
                active[(*k[:-1], "through" if tag == "damage" else k[-1])] = option
    return choices(active)


def attach(files):
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "h.situation.threshold==='edge'?'wait':'through'",
                "['wait','edge'].includes(h.situation.threshold)?'wait':'through'",
            ),
        ],
    )
    install(
        files,
        "wing_watch.mjs",
        [
            ("  const log = [];", "  const log = []; let pursued=false;"),
            (
                "      if (g.charged) {\n        const key",
                """      if(!pursued && !g.charged && !row.trail && p[2]===10 && !sees(k,p,10)){
        const path=h.situation.intercepts.find(x=>String(x.origin)===String(g.cell)&&
          String(x.other)===String(posts[1-k].cell)&&String(x.target)===String(p));
        if(path){
          const other=new Set(footprint(posts[1-k].cell,2).map(String));
          const route=rule.walk(path.cells,{blocked:v=>footprint(v,2).some(t=>solid(t)||acid(t)||other.has(String(t)))});
          assert.ok(route && route.feet===path.feet && route.feet<=40);
          g.cell=path.cells.at(-1);
          assert.ok(sees(k,p,10));
          pursued=true;
          row.close=path;
        }
      }
      if (g.charged) {
        const key""",
            ),
            ("toFeet, near, footprint", "toFeet, near, footprint, solid, acid"),
        ],
    )
    return files
