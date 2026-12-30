"""Selection overhead on the existing panel, no events or enemy inputs."""

import json
import sys
from pathlib import Path
from statistics import median
from time import perf_counter_ns as tick

import choice
from verify_policy import fastest, read_selection

from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode


def measure(folder, out):
    samples = read_selection(folder)
    batch = []
    for _, _, src, data, (answer, score) in samples.values():
        # Rebuild the previous speed rule from the same paid facts. Exclude
        # preparation and the construction of the original priority from both times.
        crew, _, _, _ = choice.parse(data)
        values = [
            [
                p.hp,
                p.maximum,
                p.speed,
                p.bonus_dash,
                p.wall,
                p.climb,
                src["details"][i]["wisdom"],
                p.inspired,
            ]
            for i, p in sorted(crew.items())
        ]
        order = sorted(crew, key=lambda i: (-values[i][6], -values[i][0]))
        q = max(
            order,
            key=lambda i: (
                values[i][2] * (1 + values[i][3]),
                values[i][4],
                values[i][5],
                values[i][0],
                values[i][6],
            ),
        )
        raw = dict(base=order, view=values, key=data["current"], quick=q)
        fast = fastest(raw)
        batch.append((choice.parse(data), data, raw, fast, answer))

    def simple(src):
        # The live baseline has the contact ranking by this point.
        a = src["view"]
        q = max(
            src["base"],
            key=lambda i: (
                a[i][2] * (1 + int(a[i][3])),
                a[i][4],
                a[i][5],
                a[i][0],
                a[i][6],
            ),
        )
        return [q, q, int(q != src["key"])]

    series = []
    for i in range(12):
        timing = {}
        for item in (
            ["fast", "choice", "convert"]
            if i % 2 == 0
            else ["convert", "choice", "fast"]
        ):
            start = tick()
            if item == "fast":
                answers = [simple(row[2]) for row in batch]
            elif item == "choice":
                answers = [choice.choose(*row[0])[0] for row in batch]
            else:
                answers = [choice.choose(*choice.parse(row[1]))[0] for row in batch]
            timing[item] = tick() - start
            require(
                all(
                    list(plan) == row[3 if item == "fast" else 4]
                    for row, plan in zip(batch, answers, strict=True)
                ),
                "different answers",
            )
        series.append(timing)
    res = dict(
        eligible=False,
        rows=len(batch),
        roundsNS=series,
        medianNS={k: median(r[k] for r in series) for k in series[0]},
        extraNS=median(r["choice"] - r["fast"] for r in series),
    )
    with out.open("xb") as f:
        f.write(encode(res))
    print(json.dumps(res["medianNS"]), res["extraNS"])


if __name__ == "__main__":
    measure(*(Path(k) for k in sys.argv[1:]))
