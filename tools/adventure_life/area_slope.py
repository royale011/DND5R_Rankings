"""Verify paid area casts at the slope separately from the earlier material check."""

import os
from collections import Counter, defaultdict
from pathlib import Path

from acid_check import assess, references
from west_check import packet, read

from strength.adventure.chain_catalog import require
from strength.adventure.grid_policy import MODES, choose
from strength.adventure.validation import digest, encode


def check(row):
    result = Counter(starts=1)
    if "battle" not in row:
        return result
    b = row["battle"]
    paid = Counter((v[0], v[1], v[2]) for v in b["fees"] if v[3] == "Acid Splash")
    marks = [m for m in b["moves"] if m[3] == "area"]
    if not marks and not paid:
        return result
    fail = set()
    aimed = {}
    dice = {tuple(f[:5]): f[-1] for f in b["draws"]}
    dead = set()
    before = sorted(b["prior"], key=lambda e: e["id"])
    for rd, t, by, kind, *payload in b["moves"]:
        if kind == "death" and payload[-1]:
            dead.add(by)
        if kind == "injury" and payload[-1]:
            dead.add(payload[1])
        if kind == "area":
            (mark,) = payload
            (target,) = assess(mark, 1, by, row["key"][4])
            require(
                {v[0] for v in mark["avoid"]} == {v["id"] for v in before} - dead,
                "unprotected squad",
            )
            require(
                target in ("serpent", "bridge")
                and mark["enemies"]
                == [[target, [8, 6, 0] if target == "serpent" else [14, 4, 4]]],
                "wrong defender",
            )
            require((rd, by, target) not in aimed, "double cast")
            aimed[rd, by, target] = t
            result["cast"] += 1
        if kind == "spell-save" and payload[1] == "Acid Splash":
            target, _, natural, mod, dc, ok = payload
            require(
                aimed.pop((rd, by, target)) == t
                and dice[rd, by, "save", target, 0] == natural
                and mod == (4 if target == "serpent" else 2)
                and ok == (natural + mod >= dc),
                "wrong save",
            )
            require(
                any(
                    q[2:6] == [by, "cast", "Acid Splash", target]
                    and q[0] == rd
                    and q[1] == t
                    for q in b["moves"]
                ),
                "free area",
            )
            charge = next(
                (x for x in paid if x[1:] == (by, target) and paid[x] > 0), None
            )
            require(charge, "unfunded slope spell")
            paid[charge] -= 1
            if not ok:
                fail.add((rd, by, target))
        if kind == "impact" and payload[-1] == "Acid Splash":
            target, old, harm, hp, _ = payload
            require(
                (rd, by, target) in fail
                and harm == dice[rd, by, "damage", target, 0]
                and hp == max(0, old - harm),
                "bad harm",
            )
            fail.remove((rd, by, target))
            result["hurt"] += 1
    require(not fail and not aimed and not +paid, "unrecorded effect")
    return result


def examine(root):
    parent = read(root / "lantern-report.json")
    geometry = read(root / "geometry-final.json")
    rows = defaultdict(Counter)
    faults = {}
    for side in ["ranged", "close"]:
        for stage in ["torches-first", "torches-rested"]:
            codes = []
            for j in range(572):
                bundle = packet(root, stage, side, j)
                codes.append([j, digest(bundle)])
                matrix = {mode: {} for mode in MODES}
                for i, x in enumerate(bundle):
                    a, b, _, role, mode, edition, _ = x["key"]
                    require(
                        (a, b) == (j, i) and (role, edition) not in matrix[mode],
                        "duplicate party",
                    )
                    matrix[mode][role, edition] = x

                def validate(mode, key, x, side=side, stage=stage):
                    rows[side, stage, mode, *key].update(check(x))

                verdict = choose(matrix, validate)
                if verdict["quarantined"]:
                    faults[f"{side}-{stage}-{j}"] = verdict["quarantined"]
            require(
                digest(codes) == parent["observed"][f"{side}-{stage}"],
                "not a continuation",
            )
    require(
        len(rows) == 32 and all(n["starts"] == 572 for n in rows.values()),
        "incomplete review",
    )
    doc = dict(
        eligible=False,
        sources=references(),
        parent=digest(parent),
        geometry=digest(geometry),
        quarantined=faults,
        primary="alternating" if faults else geometry["primary"],
        groups=[[*k, z] for k, z in rows.items()],
    )
    (root / "area-slope.json").write_bytes(encode(doc))
    print(sum(rows.values(), Counter()), digest(doc))


if __name__ == "__main__":
    examine(Path(os.environ["RIDGE"]))
