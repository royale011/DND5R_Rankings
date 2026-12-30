"""Reconstruct the actual square intersections, recipients and dice. No rating output."""

import gzip
import json
import os
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from strength.adventure.chain_catalog import read, require
from strength.adventure.cordon_grants import roll
from strength.adventure.grid_policy import MODES, choose, consistent
from strength.adventure.validation import digest, encode


def references():
    sphere = read("spells/spells-xphb.json", "/spell/0")
    require(
        sphere["name"] == "Acid Splash"
        and sphere["range"]["distance"]["amount"] == 60
        and "5-foot-radius" in str(sphere["entries"])
        and "1d6" in str(sphere["entries"]),
        "wrong spell",
    )

    def paragraph(volume, needle):
        doc = read("book/book-" + volume + ".json", "/bookData/0/data")

        def entries(v):
            if isinstance(v, str):
                if needle in v:
                    yield v
            elif isinstance(v, dict):
                for q in v.values():
                    yield from entries(q)
            elif isinstance(v, list):
                for q in v:
                    yield from entries(q)

        (a,) = list(entries(doc))
        return digest(a)

    return dict(
        spell=digest(sphere),
        intersection=paragraph("xdmg", "choose an intersection of squares or hexes"),
        simultaneous=paragraph("xphb", "roll the damage once for all the targets"),
    )


def planar(v):
    return tuple(v) if len(v) == 3 else (*v, 0)


def assess(mark, unit, actor, rule):
    # Work with integer half-square coordinates. Find the nearest centres
    # rather than comparing distances to a character's square.
    require(
        mark["unit"] == unit and mark["grid"] == rule and mark["actor"] == actor,
        "wrong frame",
    )
    ix, iy, h = (2 * a for a in mark["aim"])
    consistent(ix % 2 == iy % 2 == 1 and h % 2 == 0, "not an intersection")

    def adjacent(p):
        return abs(2 * p[0] - ix) == abs(2 * p[1] - iy) == 1

    x, y = int(ix // 2), int(iy // 2)
    expected = {(i, j, h // 2) for i, j in product([x, x + 1], [y, y + 1])}
    consistent(
        len(mark["footprint"]) == 4
        and {tuple(t) for t in mark["footprint"]} == expected,
        "wrong square footprint",
    )
    offset = sorted(
        abs(a - 2 * b) for a, b in zip((ix, iy, h), mark["origin"], strict=True)
    )
    distance = offset[2] + (2 * (offset[1] // 4) if rule == "alternating" else 0)
    consistent(distance * 5 == mark["range"] * 2 <= 120, "outside spell range")
    targets = [name for name, p in mark["enemies"] if adjacent(p)]
    require(
        mark["targets"] == targets
        and len(set(targets)) == len(targets) > 0
        and mark["count"] > 0,
        "wrong targets",
    )
    require(not any(adjacent(p) for name, p in mark["avoid"]), "unaccounted ally")
    require(
        all(not adjacent(p) or 2 * p[2] == h for name, p in mark["enemies"]),
        "different levels",
    )
    return targets


def check_road(row):
    A = "Acid Splash"
    s = row["seed"]
    rule = row["ruler"]
    d = Counter(starts=1)
    people = {w[0]: w[11] for w in row["before"]}
    gob = {f"road-goblin-{k + 1}": [15, y, 0] for k, y in enumerate((-10, -5, 5, 10))}
    occupied = dict(gob)
    spells = Counter(
        (t, who, to) for t, who, to, name, *rest in row["bills"] if name == A
    )
    draws = {}
    for stream, num, prev, after, n, observed, *key in row["rolls"]:
        if key[3] not in (A, "acid-save"):
            continue
        require(
            tuple(key) not in draws and roll(s, key[-2], "one-a", *key) == observed,
            "incorrect effect roll",
        )
        draws[tuple(key)] = observed
    paid = {}
    marks = []
    for rd, t, k, kind, x in row["tape"]:
        if kind == "move":
            path = x[0]
            party = occupied if k in gob else people
            require(path[0] == party[k], "incorrect trajectory")
            party[k] = path[-1]
        if kind == "area":
            m, harm = x
            targets = assess(m, 5, k, rule)

            # A separate coordinate replay includes fallen, unconscious
            # allies and the actual prisoner, not a filtered target list.
            def tiles(r):
                return {name: tuple(z // 5 for z in p) for name, p in r.items()}

            require(
                tiles(people) == {k: tuple(p) for k, p in m["avoid"]}
                and tiles(occupied) == {k: tuple(p) for k, p in m["enemies"]}
                and tiles(people)[k] == tuple(m["origin"]),
                "different occupants",
            )
            solutions = set()
            for p in tiles(occupied).values():
                for a, b in product((-0.5, 0.5), repeat=2):
                    u, v = p[0] + a, p[1] + b

                    def within(q, u=u, v=v):
                        return (q[0] - u) ** 2 + (q[1] - v) ** 2 < 1

                    lo, hi = sorted(
                        (abs(tiles(people)[k][0] - u), abs(tiles(people)[k][1] - v))
                    )
                    if hi + (int(lo // 2) if rule == "alternating" else 0) > 12:
                        continue
                    if any(within(g) for g in tiles(people).values()):
                        continue
                    solutions.add(
                        (u, v, sum(within(g) for g in tiles(occupied).values()))
                    )
            require(
                len(solutions) == m["count"]
                and max(q[2] for q in solutions) == len(targets),
                "missed safe alternative",
            )
            require(
                spells[t, k, targets[0]] == 1 and (rd, k) not in paid,
                "missing or repeated area",
            )
            spells[t, k, targets[0]] -= 1
            paid[rd, k] = targets
            require(
                draws.pop(("road", rd, k, A, "pool", 0, 6, 1)) == harm,
                "not one damage pool",
            )
            for name in targets:
                marks.append([rd, t, k, name, harm])
            d["cast"] += 1
            d["targets"] += len(targets)
            d["several"] += int(len(targets) > 1)
            d["other"] += int(m["initial"] not in targets)
        if kind == "save" and x[0] == A:
            r0, t0, by, to, harm = marks.pop(0)
            require(
                (r0, t0, by, to) == (rd, t, k, x[1])
                and x[2] == draws.pop(("road", rd, to, "acid-save", k, 0, 20, 1)) + 2,
                "wrong recipient",
            )
            if x[2] < x[3]:
                d["damaged"] += 1
                paid[rd, k, to] = harm
        if kind == "hurt":
            pc, how, was, n, after, caught = x
            if how == A:
                require(
                    paid.pop((rd, k, pc)) == n and not caught, "wrong shared damage"
                )
            if after == 0 or caught:
                where = occupied.pop(pc)
                if caught:
                    people[pc] = where
        if kind == "report-run":
            occupied.pop(k)
    require(
        not any(spells.values()) and not marks and not draws and len(paid) == d["cast"],
        "missing range record",
    )
    d["used"] = int(bool(d["cast"]))
    return d


def read8(folder, j):
    return json.loads(gzip.decompress((folder / f"{j}.gz").read_bytes()))["rows"]


def verify_road(base, previous):
    plan = references()
    impact = defaultdict(Counter)
    profiles = set()
    changes = set()
    prior = []
    totals = defaultdict(Counter)
    audited = []
    failed = {}
    for j in range(572):
        old = read8(previous / "road-2", j) if previous else None
        pack = read8(base / "road-2", j)
        require(len(pack) == 8, "missing trial")
        grouped = {t: {} for t in MODES}
        for i, x in enumerate(pack):
            k = x["role"], x["edition"]
            require(x["index"] == j and k not in grouped[x["ruler"]], "double count")
            grouped[x["ruler"]][k] = i

        def inspect(mode, k, i, pack=pack, j=j, old=old):
            x = pack[i]
            try:
                obs = check_road(x)
            except Exception:
                print(j, i, flush=True)
                raise
            label = mode, *k
            for wave in ("all", 1 + j // 286):
                totals[label + (wave,)].update(obs)
            if old:
                y = old[i]
                require(
                    all(
                        y[t] == x[t]
                        for t in (
                            "picks",
                            "seed",
                            "slot",
                            "before",
                            "arrival",
                            "index",
                            "ruler",
                            "role",
                            "edition",
                        )
                    ),
                    "moved start",
                )
                capable = any(n.startswith("Artificer:") for n in x["picks"])
                if capable:
                    profiles.add(j)
                if y != x:
                    require(capable, "only changed action may diverge")
                    changes.add(j)
                    impact[label]["different"] += 1
                else:
                    impact[label]["same"] += 1
                impact[label][
                    str(int(y["result"] == "road-clear"))
                    + str(int(x["result"] == "road-clear"))
                ] += 1

        choice = choose(grouped, inspect)
        if choice["quarantined"]:
            failed[j] = choice["quarantined"]
        audited.append(digest(pack))
        if old:
            prior.append(digest(old))
    out = dict(
        eligible=False,
        primary="alternating" if failed else "square",
        quarantined=failed,
        subject=digest(audited),
        sources=plan,
        earlier=digest(prior) if previous else None,
        qualifying=len(profiles) if previous else None,
        changedStarts=len(changes) if previous else None,
        impact=[[*k, v] for k, v in impact.items()],
        totals=[[*k, v] for k, v in totals.items()],
    )
    print(sum((v for k, v in totals.items() if k[-1] == "all"), Counter()))
    print("earlier", sum(impact.values(), Counter()), len(changes))
    (base / "acid-road.json").write_bytes(encode(out))


if __name__ == "__main__":
    prev = os.environ.get("BEFORE_AREA")
    verify_road(Path(os.environ["LC"]), Path(prev) if prev else None)
