"""Offline comparison of measured segments, without extrapolating a full review."""

from __future__ import annotations
from pathlib import Path
import json, sys, csv
from collections import defaultdict
from strength.adventure.chain_catalog import require
from stage_opening import SUB


def model(path):
    def rows(name):
        with (path / name).open(encoding="utf-8") as f:
            return list(csv.DictReader(f))

    costs = defaultdict(dict)
    for row in rows("damage.csv"):
        costs[row["actor"]][row["mode"]] = [
            float(row[k]) for k in ("wall", "unpaused")
        ] + [int(row["new"])]
    for row in json.loads((path / "menus.json").read_bytes())["actors"]:
        costs[row["identity"]]["menus"] = [
            row["clock"][n] for n in ("wall", "unpaused", "new")
        ]
    report = []
    for name, who in zip(("勇士", "生命领域", "塑能师"), SUB, strict=True):
        times = {}
        for s in rows("segments.csv"):
            if s["identity"] != who or s["view"] != "wall":
                continue
            t = float(s["seconds"])
            times[s["part"]] = [t, t - float(s["pauseSeconds"])]
        options = costs[who]
        require(
            set(times) == {"input", "gate", "missionPair", "damage"}
            and set(options) == {"cold", "warm", "menus"}
            and abs(times["damage"][0] - options["menus"][0]) < 1e-8,
            "mixed measurements",
        )
        report.append(dict(name=name, measured=times, damage=options))
    return report


def render(folder):
    body = Path(__file__).with_name("timing.html.in").read_text(encoding="utf-8")
    data = json.dumps(
        model(folder), separators=(",", ":"), ensure_ascii=False, allow_nan=False
    )
    require(body.count("__DATA__") == 1 and "<" not in data, "unsafe embedded JSON")
    return body.replace("__DATA__", data)


if __name__ == "__main__":
    p = Path(sys.argv[1])
    (p / "timing.html").write_bytes(render(p).encode())
