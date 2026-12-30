"""Compare the two sides of an intervention separately, without scoring any day."""

import argparse
import csv
import io
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from .decision_trials import TASKS, table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .marginal import partition
from .validation import encode

BASE = ROOT / "docs/work-notes/adventure-policy-evidence/decisions-20261213"
PINS = {
    7: "836f237e210acd7238d50bd4c73fa1f502979133195e4f38b846e28cfdbda27e",
    8: "7b16ea1abaeaeb817a9f1d525d051fb7df9d6bc5e16c73d0ada3b3b7a13b834d",
}
ARMS = ("actor", "ref")
TEAM = ("mixed", "bard")
# Comparison before committing the lead, then explicit reminders, and the
# combined change. None promises a globally optimal player or frequency.
PAIRS = {
    "coordination": ("practised-quick", "practised-compare"),
    "reminder": ("fresh-compare", "practised-compare"),
    "combined": ("fresh-quick", "practised-compare"),
}


def matched():
    for level, pin in PINS.items():
        data = (BASE / f"L{level:02}.csv").read_bytes()
        require(sha(data) == pin, "unreviewed decision table")
        seen = defaultdict(dict)
        for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig"))):
            task = row["outcome"]
            expected = TASKS[task] == level
            require(row["matched"] == str(int(expected)), "mismatched chapter level")
            if not expected:
                continue
            key = level, task, row["key"], row["variant"]
            require(
                row["team"] in TEAM and row["team"] not in seen[key], "repeated team"
            )
            seen[key][row["team"]] = row
        for key, group in sorted(seen.items()):
            require(set(group) == set(TEAM), "paired teams missing")
            yield key, [group[t] for t in TEAM]


def decompose(rows, labels):
    # Each observation is an exact, configuration-weighted probability.
    # The two indices align teams, not independent random draws.
    def read(profile, arm):
        for i, row in enumerate(rows):
            value = F(row[f"{profile}-{arm}"])
            yield i, value, value

    p = partition(*(read(a, b) for a in labels for b in ARMS))
    own, ref, first, second, change = (
        p[k]["low"] for k in ("own", "ref", "first", "second", "change")
    )
    require(own - ref == change == second - first, "double counted policy effect")
    return first, second, own, ref, change


def report():
    headers = [
        "level",
        "task",
        "key",
        "variant",
        "decision",
        "initialNet",
        "laterNet",
        "partyChange",
        "refChange",
        "netChange",
        "mixedChange",
        "bardChange",
    ]
    lines = [headers]
    totals = defaultdict(Counter)
    for key, teams in matched():
        for label, pair in PAIRS.items():
            first, second, own, ref, change = decompose(teams, pair)
            single = [decompose([team], pair)[-1] for team in teams]
            require(sum(single) / 2 == change, "missing team")
            lines.append([*key, label, first, second, own, ref, change, *single])
            totals[key[1] + "/" + label].update(
                n=1,
                ownUp=own > 0,
                ownDown=own < 0,
                refUp=ref > 0,
                refDown=ref < 0,
                netUp=change > 0,
                netDown=change < 0,
                netSame=change == 0,
                onlyReference=own == 0 and ref != 0,
                opposite=own * change < 0,
                split=single[0] * single[1] < 0,
                signFlip=first * second < 0,
            )
    csv_data = table(lines)
    return csv_data, dict(
        rankEligible=False,
        inputs={str(k): v for k, v in PINS.items()},
        readings=len(lines) - 1,
        pairs=PAIRS,
        csv=sha(csv_data),
        byTask=totals,
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    require(not args.out.exists(), "use an empty destination")
    data, summary = report()
    write(args.out / "contribution.csv", data)
    write(args.out / "contribution.json", encode(summary))


if __name__ == "__main__":
    main()
