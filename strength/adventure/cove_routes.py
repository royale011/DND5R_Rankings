"""Map and exposure audit for the two actual entrances to the loot vault.
Geometry is necessary, but never grants a physical passage, a spell or a map.
"""

import argparse
import json
import subprocess
from itertools import pairwise, product
from pathlib import Path

from . import backup_paths as recon
from . import grid_audit as rules
from . import grid_edition, shuttle_report
from . import grid_policy as grid
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = shuttle_report.PUBLIC.parent / "cove-routes-20261215"
MAP = json.loads((HERE / "cove_routes.json").read_bytes())


def inside(image, xy):
    """Check a chosen square against the room region, never use it for cover."""
    i, j = xy
    (p,) = [r["points"] for r in image["mapRegions"] if r["area"] == "2e4"]
    x = i * 10.91 * image["width"] / 900
    y = j * 10.92 * image["height"] / 1166
    return (
        sum(
            (v > y) != (w > y) and x < (c - u) * (y - v) / (w - v) + u
            for (u, v), (c, w) in zip(p, p[1:] + p[:1])
        )
        % 2
        == 1
    )


def cells(anchor):
    return [(anchor[0] + i, anchor[1] + j) for i, j in product(range(2), repeat=2)]


def source():
    pins = dict(grid_edition.sources())
    require(
        pins["map"]
        == "57fb09217fe3fe4c9d6ebbf20e7d9d94d532e9567f19f91b84c2c2340988b57f",
        "different player map",
    )
    pins["recon"] = digest(recon.rules()[0])
    for lang in ("src", "cn"):
        root = ROOT / ("5etools-" + lang) / "data"
        e = json.loads((root / (recon.BOOK + ".json")).read_bytes())["adventureData"][
            0
        ]["data"][1]["entries"][7]["entries"]
        image = e[0]["images"][0]
        zones = e[6]["entries"]
        require(
            [zones[k]["id"] for k in (2, 4, 5, 6, 9, 12, 13)]
            == ["2c1", "2cb", "2d1", "2d3", "2dd", "2e4", "2e6"],
            "room ids",
        )
        pins[lang] = [
            digest(e[4]),
            digest(e[5]),
            *[digest(zones[k]) for k in (2, 4, 5, 6, 9, 12, 13)],
        ]
        if lang == "src":
            require(
                [v["id"] for v in zones[4]["entries"] if type(v) is dict][1:4]
                == ["2cd", "2ce", "2cf"],
                "kitchen conditions",
            )
            require(
                not any(inside(image, p) for p in cells((43, 10)))
                and all(inside(image, p) for p in cells((55, 21))),
                "review old sentries",
            )
            require(
                all(
                    inside(image, p)
                    for anchor in MAP["watchers"].values()
                    for p in cells(anchor)
                ),
                "sentry outside B12",
            )
    return pins


def trace(names):
    points = []
    for name in names:
        p = MAP["paths"][name]
        require(not points or points[-1] == p[0], "disconnected route")
        points.extend(p[1:] if points else p)
    way = [[x * 5, y * 5, 0] for x, y in points]
    return [way[0]] + [q for a, b in pairwise(way) for q in rules.trail(a, b)[1:]]


def obstruction(path):
    """Only the confirmed obstructions in the manual audit. An empty result
    says nothing about doors, bystanders, other walls, patrols or visibility."""
    closed = {tuple(k) for k in MAP["closedEdge"]}
    rock = {tuple(k) for k in MAP["blocked"]}
    report = []
    for i, (p, q) in enumerate(pairwise(path), 1):
        a, b = [(x // 5, y // 5) for x, y, _ in (p, q)]
        if {a, b} == closed:
            report.append((i, "kitchen-wall", b))
        for t in sorted(set(product((a[0], b[0]), (a[1], b[1]))) & rock):
            if t != a:
                report.append((i, "rock" if t == b else "corner", t))
    return report


def previous(mode, part):
    d = rules.atlas("original", mode)
    path = [p for edge in d[part] for p in d["paths"][edge][:-1]] + [
        d["paths"][d[part][-1]][-1]
    ]
    return path


def legacy(mode, _key, part):
    grid.consistent(
        not obstruction(previous(mode, part)), "known rock or closed corner"
    )


def prior_result():
    try:
        return grid.choose(
            {m: {"floor": "floor", "eye": "eye"} for m in grid.MODES}, legacy
        )
    except grid.RangeConflict:
        require(
            all(
                obstruction(previous(m, p))
                for m in grid.MODES
                for p in ("floor", "eye")
            ),
            "unexpected failure",
        )
        return {
            "primary": None,
            "quarantined": list(grid.MODES),
            "reason": "shared-topology",
        }


def measure(points, mode):
    # Uninterrupted horizontal movement, no resets at a waypoint or Dash.
    answer = [0]
    parity = False
    for a, b in pairwise(points):
        dx = [abs(i - j) for i, j in zip(a, b, strict=True)]
        grid.consistent(max(dx) == 5 and set(dx) <= {5, 0}, "nonadjacent edge")
        diag = mode == "alternating" and sum(k > 0 for k in dx) > 1
        answer.append(answer[-1] + (10 if diag and parity else 5))
        parity ^= diag
    return answer


def gap(p, anchor, mode):
    return min(
        rules.span(rules.diff(p, [5 * x, 5 * y, 0]), mode) for x, y in cells(anchor)
    )


def fold(mode, name, item):
    data, exposure = item
    v = trace(name.split("-"))
    grid.consistent(
        data["path"] == v
        and data["costs"] == measure(v, mode)
        and not obstruction(v)
        and data["clearOfListedRocks"],
        "inconsistent trace or blocked route",
    )
    pirates = {(52, 53), (52, 54), (53, 54), (54, 54), (54, 53), (55, 53), (54, 52)}
    require(
        data["pirateCells"] == [p for p in v if (p[0] // 5, p[1] // 5) in pirates],
        "ignored guard",
    )
    if name.endswith("vault"):
        require([305, 230, 0] in v and v[-1] == [315, 230, 0], "missing vault door")
    if "kitchen" in name:
        require(
            [235, 370, 0] in v and [290, 330, 0] in v and data["pirateCells"],
            "unaccounted kitchen",
        )
    else:
        require(
            [240, 245, 0] in v and [290, 330, 0] not in v and not data["pirateCells"],
            "different door",
        )
    if not name.endswith("north"):
        return
    tail = v[v.index([250, 100, 0]) :]
    grid.consistent(tail[-1] == [160, 90, 0], "wrong destination")
    for z in range(5, 40, 5):
        altitude = [[x, y, z] for x, y, _ in tail]
        series = measure(altitude, mode)
        for i, p in enumerate(altitude):
            distances = {
                k: gap(p, origin, mode) for k, origin in MAP["watchers"].items()
            }
            grid.consistent(
                exposure[mode, z, i]
                == dict(mode=mode, z=z, i=i, p=p, distance=series[i], **distances),
                "sentry or movement mismatch",
            )


def bearing(mode, origin, target):
    return rules.span(rules.diff(origin, target), mode)


def maps(mode):
    """If (and only if) a map has furnished bearings. Use exact *bounds*,
    not a probability distribution for the cook's scale or accuracy."""
    result = []
    for name, p in (
        ("cove", [375, 470, 0]),
        ("kitchen", [245, 360, 0]),
        ("west-door", [240, 245, 0]),
    ):
        for x, y in ((160, 90), (165, 85)):
            d = bearing(mode, p, [x, y, 0])
            offsets = [
                bearing(mode, p, [x + dx, y + dy, 0])
                for dx, dy in product((-5, 0, 5), repeat=2)
            ]
            result.append(
                {
                    "grid": mode,
                    "origin": name,
                    "x": x,
                    "y": y,
                    "nominal": d,
                    "minNear": min(offsets),
                    "maxNear": max(offsets),
                    "within": d <= 500,
                    "hasMap": None,
                    "usableLanding": None,
                }
            )
    return result


def render():
    book = source()
    raw = json.loads(
        subprocess.check_output(
            ["node", "--v8-pool-size=1", str(HERE / "cove_routes.mjs")]
        )
    )
    reports = {m: {} for m in grid.MODES}
    exposure = {(v["mode"], v["z"], v["i"]): v for v in raw["observations"]}
    require(len(exposure) == len(raw["observations"]) == 336, "missing sample")
    for v in raw["rows"]:
        group = reports[v["mode"]]
        require(v["name"] not in group, "duplicate trial")
        group[v["name"]] = (v, exposure)
    require(all(len(g) == 4 for g in reports.values()), "incomplete entrances")
    legacy_grid = prior_result()
    require(legacy_grid["primary"] is None, "revisit historical comparison")
    choice = grid.choose(reports, fold)
    records = []
    costs = []
    fly = []
    doors = []
    for m in grid.MODES:
        for kind in ("floor", "eye"):
            for i, reason, (x, y) in obstruction(previous(m, kind)):
                records.append(
                    {
                        "grid": m,
                        "path": kind,
                        "step": i,
                        "reason": reason,
                        "x": x,
                        "y": y,
                    }
                )
        if m in choice["quarantined"]:
            continue
        doors.extend(maps(m))
        for k, (v, _) in reports[m].items():
            costs.append(
                {
                    "grid": m,
                    "path": k,
                    "steps": len(v["path"]) - 1,
                    "uninterruptedFeet": v["costs"][-1],
                    "kitchen": "kitchen" in k,
                    "passageLock": "kitchen" in k,
                    "chestRoomLock": k.endswith("vault"),
                    "occupied": len(v["pirateCells"]),
                    "entered": None,
                    "delivered": None,
                }
            )
        for z in range(5, 40, 5):
            line = [exposure[m, z, i] for i in range(24)]
            first = line[0]
            last = line[-1]
            pos = next(e for e in reversed(line) if e["distance"] <= 120)
            fly.append(
                {
                    "grid": m,
                    "height": z,
                    "westAtStart": first["west"],
                    "eastAtStart": first["east"],
                    "dashFeet": pos["distance"],
                    "x": pos["p"][0],
                    "y": pos["p"][1],
                    "toEntry": last["distance"],
                    "atEntry": last == pos,
                    "observed": None,
                    "returned": None,
                }
            )
    out = {
        "legacy.csv": csv(records),
        "routes.csv": csv(costs),
        "flight.csv": csv(fly),
        "bearing.csv": csv(doors),
        "trace.json": encode(raw),
    }
    out["summary.json"] = encode(
        {
            "rankEligible": False,
            "legacy": legacy_grid,
            "candidates": choice,
            "routes": "conditional-distance-only",
            "map": book,
            "shuttle": sha((shuttle_report.PUBLIC / "summary.json").read_bytes()),
            "code": {
                k: sha((HERE / k).read_bytes())
                for k in (
                    "cove_routes.py",
                    "cove_routes.json",
                    "cove_routes.mjs",
                    "grid_policy.py",
                    "grid_audit.py",
                    "grid_geometry.mjs",
                    "horizon_map.mjs",
                )
            },
            "files": {k: sha(v) for k, v in out.items()},
        }
    )
    return out


def verify(path=PUBLIC):
    out = render()
    require(
        set(out) == {v.name for v in path.iterdir()}
        and all((path / k).read_bytes() == data for k, data in out.items()),
        "different corridors",
    )
    return json.loads(out["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", type=Path)
    opts = p.parse_args()
    if opts.generate:
        path = opts.generate
        require(
            not path.exists() and not path.resolve().is_relative_to(ROOT),
            "fresh external output only",
        )
        result = render()
        for k, data in result.items():
            write(path / k, data)
        meta = json.loads(result["summary.json"])
    else:
        meta = verify()
    print(meta["legacy"], meta["candidates"])
