"""Subject-keyed update of two distinct continuous effects in the published window."""

import json
import subprocess
import sys
from fractions import Fraction as F
from pathlib import Path

from freedom import IDENT
from mine_input import MASS, SCALE, inputs, raw, trial
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from ua_replay import OLD


def run(root, checkout, out):
    pins = {
        "Unlight Revelation": "9e8caa3bd5f552c93f32debd3c1d8ad8aa75e51edc59b1476e28c0dee05cf62d",
        "Piercing Irradiance": "8124387d828d037818a643cb9dcf9b2d0e63a2785732bea51b3e8b4a060a1914",
    }
    for item in (checkout / "5etools-unearthed-arcana").glob(
        "*/*2026*Underdark Options*.json"
    ):
        obj = json.loads(item.read_bytes())
        for f in obj["subclassFeature"]:
            if f["name"] in pins:
                require(digest(f) == pins.pop(f["name"]), "review revision again")
    require(not pins, "missing version")
    groups, names, _, support, board = inputs()
    bid = names.index((OLD[0], "subclass", ""))
    cid = names.index((IDENT, "subclass", ""))
    ((b, w),) = groups[names[bid]]
    ((c, v),) = groups[names[cid]]
    require(
        w == v == 1
        and b.eye.trained
        and b.eye.modifier == 3
        and b == groups["Barbarian", "base", ""][0][0]
        and c.dex == 2,
        "changed role",
    )
    revised = b._replace(eye=b.eye._replace(modifier=6))
    trained = c._replace(dex=5)
    old = [b, c]
    prior = [revised, trained]
    current = [b, trained._replace(swift=True)]

    # The same budget also occurs under a paid Dash. Do not count the two routes twice.
    def write(path, people):
        txt = raw().decode("ascii").splitlines()
        for i, p in zip([bid, cid], people, strict=True):
            a = txt[14 + i].split()
            require(len(a) == 18, "multiple builds")
            a[3] = str(p.eye.modifier)
            a[16] = str(int(p.swift))
            a[17] = str(p.dex)
            txt[14 + i] = " ".join(a)
        path.write_text("\n".join(txt) + "\n", encoding="ascii")

    results = []
    timing = []
    for i, pair in enumerate([old, prior, current, [b, trained]]):
        first = root / "x.txt"
        second = root / "y.txt"
        write(first, [old, old, prior, current][i])
        write(second, pair)
        a = root / "update.bin"
        p = root / "ref.bin"
        delta = subprocess.check_output([root / "delta", first, second, a], timeout=15)
        timing.append([json.loads(v) for v in delta.splitlines()])
        subprocess.run(
            [root / "mine", "1", "1", second, p],
            timeout=15,
            check=True,
            capture_output=True,
        )
        actual = a.read_bytes()
        require(actual == p.read_bytes(), "delta mismatch")
        for who, subject in zip((bid, cid), pair, strict=True):
            for j, (mode, k, s, feet) in enumerate(board):
                values = [F() for _ in range(10)]
                for _, helpers in support[2:]:
                    for team, mass in trial.weighted(helpers):
                        for n, x in enumerate(
                            trial.evidence((subject, *team), s, feet)
                        ):
                            values[n] += mass * x / 286
                at = (who * 12 + j) * 480 + 320
                require(
                    all(
                        F(
                            int.from_bytes(
                                actual[at + 16 * n : at + 16 * n + 16], "little"
                            ),
                            SCALE * MASS * 286,
                        )
                        == x
                        for n, x in enumerate(values)
                    ),
                    "fractional mismatch",
                )
                results.append([who, i, mode, k, *map(str, values)])
    out.write_bytes(
        encode(
            {
                "rankEligible": False,
                "ids": [bid, cid],
                "timing": timing,
                "values": results,
            }
        )
    )
    print(len(results), len(results) * 10)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
