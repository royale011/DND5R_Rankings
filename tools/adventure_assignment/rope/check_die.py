"""One local sensitivity test. Do not add any branch to the two sampled cohorts."""

import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

import run_wall as driver
from wall import Exit, supported_movement

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def run(roles, archive, path, output):
    trials = driver.read(path / "signed.json")
    verified = next(row for row in trials["records"] if row[0:2] == [238, 34])
    learned = driver.read(path / f"{verified[0]}.gz")
    require(digest(learned) == verified[-1], "different branch")
    deck, _, (heroes, opt, _, cost) = driver.old.ledger.prepare(roles)
    maps, geo = driver.choice_giant.verify_geometry()
    require(not geo["quarantined"], "geometry")
    config = driver.old.ledger.bundles(deck), heroes, opt, cost, maps
    (record,) = list(driver.select(archive, "pilot"))
    j, i, case, rows, _ = record
    team, slot, key, n, bag = driver.find(case, i, config)
    require([j, i, n] == learned[:3], "changed hand")
    data = []
    original = Exit.roll
    for m, mode in enumerate(driver.GRIDS):
        src = rows[mode]
        expected = learned[5 + m][1]
        for face in range(1, 11):

            def replace(self, key, n=20, face=face):
                if (
                    self.turn == 1
                    and key == f"climb/wall/{self.request[1]}/inspiration"
                ):
                    require(n == 10 and original(self, key, n) == 9, "targeted die")
                    return face
                return original(self, key, n)

            with (
                patch.object(
                    driver.choice_passage.Journey, "move", supported_movement()
                ),
                patch.object(Exit, "roll", replace),
            ):
                data0, output0 = driver.episode(
                    case, src, team, slot, key, cost, maps, bag, "pilot", None
                )
            require(digest(data0) == digest(learned[5 + m][0]), "other input")
            for arm in (
                "ordinary-die",
                "ordinary-flashFirst",
                "ordinary-team",
                "ordinary-teamBard",
            ):
                branch = output0[arm]
                check = next(k for k in branch["extra"] if k[3] == "wall" and k[6])
                require(
                    check[1] == 1 and check[9] == 6 and check[13][0][3] == face,
                    "not the exposed check",
                )
                if face == 9:
                    require(digest(branch) == digest(expected[arm]), "unmatched nine")
                result = branch["receipt"]
                data.append(
                    [
                        mode,
                        arm,
                        face,
                        check[-1],
                        result[0][4],
                        result[1],
                        result[0][16],
                        [p[13] for p in branch["extra"] if p[3] == "wall" and p[13]],
                        digest(branch),
                    ]
                )
    with output.open("xb") as f:
        f.write(encode(dict(eligible=False, opening=verified, records=data)))
    print(Counter((g, a, m[4].bit_count(), n) for g, a, u, v, n, m, *_ in data))


if __name__ == "__main__":
    run(*(Path(f) for f in sys.argv[1:]))
