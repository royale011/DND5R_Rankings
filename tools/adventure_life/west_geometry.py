"""A second implementation derives movement and simultaneous threat distances from coordinates."""

import gzip
import json

from strength.adventure import grid_policy

from west_check import Counter, book, encode, home, packet, require, source


def scene(a, r):
    coords = {}
    alt = a["ruler"] == "alternating"
    profile = {
        f"seat{i}": book()[key if not key.startswith("Ref:") else "Ref"]["profile"]
        for i, key in enumerate(a["picks"])
    }
    b = r["battle"]
    participants = b["prior"]
    line = sorted(
        participants,
        key=lambda w: (-profile[w["id"]]["skills"][5], -w["armor"], w["id"]),
    )
    require(b["lead"] == line[0]["id"], "wrong leader")
    for v, s in zip(line, [[10, 6], [11, 6], [11, 7], [12, 7]], strict=True):
        coords[v["id"]] = s
    grid_policy.consistent(
        len(line) == 4 and len(set(tuple(z) for z in coords.values())) == 4,
        "overlapping approach",
    )
    prev = None
    budget = parity = 0
    checks = Counter()
    passed = []
    dead = set()
    for rd, t, k, kind, *e in b["moves"]:
        if (rd, k) != prev:
            budget = profile[k]["speed"] if k in profile else 0
            prev = (rd, k)
            parity = 0
        if kind == "stand":
            budget -= (profile[k]["speed"] + 1) // 2
            require(budget == e[0], "rise")
        if kind == "dash":
            budget += profile[k]["speed"]
            require(budget == e[0], "double speed")
        if kind in ("walk", "west"):
            seat, path, paid, rank, remains = e
            require(
                seat == k and coords[k] == path[0] and k in profile, "wrong traveler"
            )
            if kind == "west":
                require(rank == len(passed), "extra march")
            elif k in passed:
                require(passed.pop(rank) == k, "wrong return rank")
            else:
                require(rank == 0, "extra load")
            charge = rank * 5
            for p, q in zip(path, path[1:]):
                step = [abs(i - j) for i, j in zip(p, q, strict=True)]
                grid_policy.consistent(max(step) == 1, "non-adjacent travel")
                diag = int(min(step) == 1)
                charge += 5 * (
                    1 + int(q in ([8, 6], [10, 6])) + int(alt and diag and parity % 2)
                )
                parity += diag
                checks["steps"] += 1
            budget -= charge
            grid_policy.consistent(
                paid == charge and budget == remains >= 0, "movement price or overrun"
            )
            if kind == "west":
                require(path[-1] == [6, 5] and k not in passed, "queue")
                passed.append(k)
            else:
                grid_policy.consistent(
                    not any(
                        v == path[-1] and key != k and key not in passed
                        for key, v in coords.items()
                    ),
                    "occupied destination",
                )
            coords[k] = path[-1]
        if kind == "swept":
            name, origin, point = e
            grid_policy.consistent(
                name not in passed
                and coords[name] == origin
                and origin[0] >= 11
                and origin[1] < 12,
                "swept a sheltered member",
            )
            grid_policy.consistent(
                not any(v == point for v in coords.values()), "flood overlap"
            )
            coords[name] = point
        if kind == "injury" and e[-1]:
            dead.add(e[1])
        if kind == "death" and e[-1]:
            dead.add(k)
        if kind == "flood":
            risk = sorted(
                name
                for name, q in coords.items()
                if name not in passed and name not in dead and q[0] >= 11 and q[1] < 12
            )
            grid_policy.consistent(sorted(e[1]) == risk, "flood exposure")
        if kind == "collapse":
            group = sorted(
                name
                for name in coords
                if name not in passed
                and name not in dead
                and coords[name] in ([9, 6], [10, 6])
            )
            grid_policy.consistent(sorted(e[2]) == group and k in group, "slope extent")
        if kind == "recover":
            name, recipient, feet = e[:3]
            m, n = sorted(
                abs(x - y) for x, y in zip(coords[k], coords[recipient], strict=True)
            )
            grid_policy.consistent(
                feet == 5 * (n + int(alt) * (m // 2))
                and feet <= (60 if name == "Healing Word" else 5),
                "out of reach",
            )
        if kind == "message":
            require(e[2] == (30 if alt else 25), "messenger speed")
            checks["alarms"] += 1
        if kind == "balance":
            p = profile[k]
            require(
                "Acrobatics" not in p["trained"] and e[3] == p["stat"][1],
                "unsupported Acrobatics",
            )
            checks["balances"] += 1
    require(dead == set(b["fallen"]), "missing fatalities")
    require(
        b["queue"] == passed and all(x["point"] == coords[x["id"]] for x in b["final"]),
        "different end",
    )
    checks["replayed"] += 1
    return checks


def run(results):
    compare = {g: {} for g in grid_policy.MODES}

    def audit(mode, key, pair):
        if pair is not None:
            results[mode].update(scene(*pair))

    selected = grid_policy.MODES[0]
    conflicts = {}
    for side in ("ranged", "close"):
        origin = (
            source if side == "ranged" else source / "history-first" / "near-travel"
        )
        for n in range(572):
            entries = json.loads(
                gzip.decompress((origin / "road-2" / f"{n}.gz").read_bytes())
            )["rows"]
            for mode in ("torches-rested", "torches-first"):
                for r, z in zip(entries, packet(home, mode, side, n), strict=True):
                    key = (side, n, mode, r["edition"], r["role"])
                    require(
                        key not in compare[r["ruler"]]
                        and z["key"][0] == n
                        and z["key"][3:6] == [r["role"], r["ruler"], r["edition"]],
                        "grid pairing",
                    )
                    compare[r["ruler"]][key] = (r, z) if "battle" in z else None
            # Every conflict applies to the entire schedule. Do not mix modes.
            verdict = grid_policy.choose(compare, audit)
            if verdict["quarantined"]:
                selected = verdict["primary"]
                conflicts[f"{side}-{n}"] = verdict["quarantined"]
            for group in compare.values():
                group.clear()
    print(selected, results)
    (home / "geometry-final.json").write_bytes(
        encode(
            dict(
                eligible=False, counts=results, primary=selected, quarantined=conflicts
            )
        )
    )


if __name__ == "__main__":
    run({k: Counter() for k in grid_policy.MODES})
