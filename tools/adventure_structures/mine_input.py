"""Transport representation only, no assignments or success probabilities."""

import csv
import gzip
import itertools
import math
import sys
from fractions import Fraction as F
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.storage import checksum

from strength.adventure import mine_groups as original
from strength.adventure import mine_rotation as trial

SCALE = 20**6 * 12
MASS = 5000


def inputs():
    groups = trial.decode((original.PUBLIC / "projections.json").read_bytes())
    names = list(groups)
    roles = [names.index((k, "base", "")) for k in trial.watch_teams.CLASSES]
    require(
        tuple(itertools.combinations(trial.watch_teams.CLASSES, 3))
        == tuple(trial.TRIOS),
        "changed order",
    )
    teams = list(trial.supports(groups))
    specs = trial.board()[0]
    return groups, names, roles, teams, specs


def raw():
    groups, names, bases, teams, specs = inputs()
    src = list(groups.values()) + list(teams[0][1][:2])
    lines = [
        [
            len(src),
            len(specs),
            names.index(trial.BASE),
            bases[trial.watch_teams.CLASSES.index("Bard")],
        ],
        bases,
    ]
    for mode, test, v, feet in specs:
        require(
            v.trigger == "panel"
            and v.before
            and not v.operator
            and v.on_table
            and v.interaction
            and not v.obstruction
            and v.free_hand
            and not v.restrained
            and v.light == "bright"
            and not v.steal_later
            and v.still_holds,
            "untested floor",
        )
        lines.append(
            [feet, int(v.bonus_free), int(v.spare_action), int(v.observer_on_table)]
        )
    for group in src:
        den = math.lcm(*(w.denominator for _, w in group))
        require(den < 2**60, "wide weights")
        row = [len(group), den]
        for actor, w in group:
            row.append(int(den * w))
            for check in actor[:4]:
                require(not check.advantage, "prepaid advantage changed")
                row.extend([check.modifier, check.floor, int(check.trained)])
            row.extend([actor.speed, int(actor.swift), actor.dex])
        lines.append(row)
    return ("".join(" ".join(map(str, row)) + "\n" for row in lines)).encode("ascii")


def verify(result):
    groups, names, _, _, specs = inputs()
    answers = {}
    # Validate full and incremental probabilities against all previously
    # accepted columns for each identity, including the two fixed teams.
    with gzip.open(original.PUBLIC / "routes.csv.gz", "rt", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            k = (r["identity"], r["role"], r["variant"])
            answers[k, r["mode"], r["case"], r["team"]] = r
    width = 3 * 10 * 16
    require(len(result) == len(groups) * len(specs) * width, "partial output")
    read = 0
    seen = set()
    for i, name in enumerate(names):
        den = math.lcm(*(w.denominator for _, w in groups[name]))
        for j, (m, c, *_) in enumerate(specs):
            loc = (i * len(specs) + j) * width
            for k, team in enumerate(original.PARTIES):
                start = loc + k * 160
                d = SCALE * MASS * den * (286 if k == 2 else 1)
                values = [
                    int.from_bytes(result[p : p + 16], "little")
                    for p in range(start, start + 160, 16)
                ]
                require(
                    len(values) == 10 and all(0 <= v <= d for v in values),
                    "out of range",
                )
                key = name, m, c, team
                for col, v in zip(original.CUES, values, strict=True):
                    require(
                        F(v, d) == F(answers[key][col]),
                        ("mismatch", key, col, v, d, answers[key][col]),
                    )
                read += len(values)
                seen.add(key)
    require(len(seen) == len(answers) and read == 203760, "missing fields")
    return read


if __name__ == "__main__":
    path = Path(sys.argv[1])
    if sys.argv[2] == "prepare":
        path.write_bytes(raw())
        print(checksum(path))
    else:
        print(verify(path.read_bytes()), checksum(path))
