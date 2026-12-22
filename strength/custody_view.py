"""Build the offline 1A post-collapse comparisons. Read public tables only."""

import json
import sys
from collections import Counter
from fractions import Fraction
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from .adventure import custody_report as data
from .adventure.chain_catalog import require

PAGE = ROOT / "docs/weight-preview/custody.html"
TEMPLATE = ROOT / "strength/weight-preview/custody.html"


def repeatability():
    """Decompose the signed score in each existing 32-start block."""
    stats = data.stats
    days = stats.oldrows()
    runs = data.read_table(data.PUBLIC / "routes.csv.gz")
    items = {}
    for r in runs:
        k = stats.old.address(r)
        tasks = int(r["cargo"]), int(r["hostage"])
        if r["mode"] == "quiet":
            require(k not in items, "repeated charge")
            items[k] = (*tasks, int(r["stop"] == "road" and not int(r["cargo"])))
        else:
            require(items[k][:2] == tasks, "display branch-specific deliveries")
    panels = {}
    for l, case, grid, plan in product(
        (1, 2), ("scout", "wade"), ("square", "alternating"), stats.PLANS
    ):
        sides = [stats.old.paths(days, plan, case, l, grid, s) for s in ("full", "ref")]
        series = []
        for cohort in ("archive", "repeat"):
            columns = []
            for team in sides:
                totals = Counter()
                starts = 0
                for group in team.values():
                    if days[next(iter(group.values()))]["source"] != cohort:
                        continue
                    starts += 1
                    for k in group.values():
                        for label, n in zip(
                            ("cargo", "hostage", "road"), items[k], strict=True
                        ):
                            totals[label] += Fraction(n, len(group))
                require(starts == 32, "partial openings")
                columns.append(totals)
            sums = {
                k: [float(s[k]) for s in columns] for k in ("cargo", "hostage", "road")
            }
            a, b = columns
            sums["gap"] = float(
                (75 * (a["cargo"] - b["cargo"]) + 25 * (a["hostage"] - b["hostage"]))
                / 32
            )
            series.append(sums)
        panels[f"{l}/{case}/{grid}/{plan}"] = series
    return panels


def model():
    meta = data.public()

    def rows(tab):
        return data.read_table(data.PUBLIC / (tab + ".csv"))

    fields = [
        "cargo",
        "hostage",
        "village",
        "dead",
        "uncertain",
        "selfAlive",
        "selfDead",
        "teamSafe",
        "teamDead",
        "hitWindow",
        "acted",
        "halted",
        "all",
        "unfinished",
    ]
    scores = {}
    for r in rows("summary"):
        key = "/".join(r[k] for k in ("level", "case", "grid", "plan", "mode"))
        require(key not in scores and r["n"] == "64", "unpaired rows")
        scores[key] = {
            f: [float(Fraction(r[s + "_" + f])) for s in ("full", "ref")]
            for f in fields
        }
        scores[key]["gap"] = float(Fraction(r["gap"]))
    batches = repeatability()
    for key, pair in batches.items():
        require(
            sum(s["gap"] for s in pair) / 2 == scores[key + "/quiet"]["gap"],
            "wrong denominator",
        )
    emergency = {}
    for r in rows("emergencies"):
        mode = emergency.setdefault(r["mode"], Counter())
        for k in ("n", "acted", "halted", "all", "dead", "possible"):
            mode[k] += int(r[k])
    after = {}
    for r in rows("replicates"):
        after["/".join(r[k] for k in ("side", "start", "ground"))] = {
            k: int(r[k]) for k in ("up", "won", "hostage", "n")
        }
    paired = {}
    for r in rows("rear"):
        pair = paired.setdefault(r["draw"], {})
        require(r["side"] not in pair, "overlap")
        pair[r["side"]] = r["hostage"]
    groups = Counter(pair["full"] + pair["ref"] for pair in paired.values())
    require(
        len(scores) == 224
        and len(paired) == 128
        and len(after) == 12
        and len(emergency) == 7,
        "incomplete page",
    )
    return {
        "primary": meta["primary"],
        "batches": batches,
        "scores": scores,
        "scope": emergency,
        "continuations": after,
        "rear": groups,
    }


def render():
    src = TEMPLATE.read_text()
    require(src.count("@@DATA@@") == 1, "template")
    return src.replace("@@DATA@@", json.dumps(model(), separators=(",", ":"))).encode()


if __name__ == "__main__":
    if len(sys.argv) == 2:
        Path(sys.argv[1]).write_bytes(render())
    else:
        require(PAGE.read_bytes() == render(), "stale H2 post-collapse comparison")
