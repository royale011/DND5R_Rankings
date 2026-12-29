"""Produce a standalone chart using the checked CSVs only."""

import csv, json, sys
from pathlib import Path


def report(folder, dest):
    def rows(name):
        with (folder / name).open(encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))

    costs = [
        [
            r["host"],
            r["task"],
            r["path"],
            r["policy"],
            int(r["MiB"]),
            round(float(r["medianWallMS"]), 3),
            int(float(r["hits"])),
            round(float(r["marginalSPerBudgetGiB"] or 0), 3),
        ]
        for r in rows("cache-cost.csv")
        if r["path"] != "scan"
    ]
    pairs = [
        [
            r["order"],
            int(r["MiB"]),
            r["arm"],
            round(float(r["wallMS"]), 3),
            int(float(r["hits"])),
            round(float(r["waitingForFeedMS"]), 3),
            round(float(r["savedVsAMS"]), 3),
            int(r["wins"]),
            host,
        ]
        for host, name in (("linux16", "four-arms.csv"), ("windows8", "four-pc.csv"))
        for r in rows(name)
    ]
    text = Path(__file__).with_name("curve.html.in").read_text(encoding="utf-8")
    data = json.dumps([costs, pairs], separators=(",", ":")).replace("<", "\\u003c")
    (dest / "cache.html").write_bytes(text.replace("__OBSERVATIONS__", data).encode())


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:3]))
