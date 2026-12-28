"""Build an offline reader. Examples are selected after tallying, never for the controllers."""

import json
import lzma
import sys
from pathlib import Path

import evidence
import tally

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode


def samples(src):
    chosen = {}
    ranks = {}
    with lzma.open(src / evidence.TRACES) as f:
        for row in map(json.loads, f):
            i, b, g, seed, _, steps, single, *_ = row
            for rep, view, pairs in steps[:2]:
                task = "giant" if rep == -1 else "road"
                for pair in (
                    ["off/graze", "graze/guard"]
                    if b == "great"
                    else [tally.SIMPLE, tally.EXTRA]
                ):
                    kind, at, _ = pairs[pair]
                    if kind not in ("choice", "graze"):
                        continue
                    a, z = pair.split("/")
                    point = at[-2:]
                    if any(side[2][1] for side in point):
                        continue
                    focus = f"{b}/{g}/{task}/{pair}"
                    before = view[a][2]
                    after = (
                        single[a][rep + 1][1][2] if pair == tally.SIMPLE else view[z][2]
                    )
                    changes, delivered = tally.flags(before, after, rep)
                    different_target = point[0][0][0] != point[1][0][0]
                    key = (
                        delivered,
                        changes,
                        different_target,
                        point[0][2][0] == point[1][2][0],
                        -i,
                    )
                    if focus not in ranks or key > ranks[focus]:
                        ranks[focus] = key
                        chosen[focus] = [
                            seed,
                            at[0],
                            at[3],
                            at[4],
                            point,
                            before if rep == 0 else before[0],
                            after if rep == 0 else after[0],
                        ]
    return chosen


def render(src):
    report = json.loads((src / "summary.json").read_bytes())
    require(not report["rankEligible"], "unverified report")
    body = {
        k: {a: v for a, v in row.items() if a in ("total", "giant", "road")}
        for k, row in report["summary"].items()
    }
    for g, accuracy in report["accuracy"].items():
        portion = body["dex/" + g]
        portion["total"]["precision"] = accuracy["sample"]["all"]
        for task, values in accuracy["starts"].items():
            n = values["changed"]
            portion[task]["protect/precision"] = {
                "choice": n,
                "same": 572 - n,
                "shortMiss": values["missed"],
            }
    data = encode(
        {
            "groups": body,
            "cases": samples(src),
            "seconds": {
                k: [v["seconds"], v["wall"]] for k, v in report["timing"].items()
            },
        }
    )
    template = Path(__file__).with_name("viewer.html.in").read_bytes()
    require(
        template.count(b"__OBSERVED__") == 1 and b"<" not in data, "unexpected script"
    )
    return template.replace(b"__OBSERVED__", data)


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    evidence.c.protect(folder)
    (folder / "compare.html").write_bytes(render(folder))
