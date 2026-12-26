"""Standalone decision diagnostic. Uses only matched 4D observations."""

import argparse
import csv
import io
import json
from collections import defaultdict
from fractions import Fraction as F
from pathlib import Path

from .adventure import coord_report, coord_trials
from .adventure.field_profiles import require
from .adventure.live_pilot import sha, write
from .adventure.margin_review import mask

HERE = Path(__file__).resolve().parent
PAGE = HERE.parent / "docs/weight-preview/changes.html"
TEMPLATE = HERE / "weight-preview/changes.html"


def dataset(root=coord_report.PUBLIC):
    info = json.loads((root / "summary.json").read_bytes())
    require(info["rankEligible"] is False and info["starts"] == 128, "not a local test")

    def read(name):
        raw = (root / name).read_bytes()
        require(sha(raw) == info["files"][name], "changed source")
        return csv.DictReader(io.StringIO(raw.decode("utf-8-sig")))

    batches = defaultdict(dict)

    def put(key, seed, goals, state):
        require(len(state) == 4 and not set(state) - set("ADH"), "incomplete lives")
        values = [int(g == "Y") for g in goals] + [state.count("D")]
        require(batches[key].setdefault(seed, values) == values, "disagreeing control")

    main = set()
    for r in read("pairs.csv"):
        if r["information"] != "51b":
            continue
        who = r["class"]
        opening = r["opening"]
        mode = r["action"]
        seed = int(r["seed"])
        panel = int(r["panel"])
        require(
            panel in (1, 2) and 0 <= seed - coord_trials.STARTS[panel - 1] < 64,
            "wrong cohort",
        )
        line = (who, opening, mode, panel)
        require((line, seed) not in main and who != "Ref", "duplicate")
        main.add((line, seed))
        require(
            F(r["task"]) * 2 == mask(r["goals"])[0] - mask(r["refGoals"])[0],
            "shifted result",
        )
        put(line, seed, r["goals"], r["team"])
        put(("Ref", *line[1:]), seed, r["refGoals"], r["replacement"])
    out = {}
    seen = set()
    for r in read("teams.csv"):
        if r["information"] != "51b":
            continue
        base = r["class"], r["opening"], r["action"]
        panels = []
        require(base not in seen, "duplicate group")
        seen.add(base)
        for index in (1, 2):
            part = batches.pop((*base, index))
            require(len(part) == 64, "missing opening")
            panels.append(list(map(sum, zip(*part.values(), strict=True))))
        counts = list(map(sum, zip(*panels, strict=True)))
        require(
            counts == [int(r[k]) for k in ("pillar", "through", "contained", "dead")],
            "different totals",
        )
        score = F(85 * (counts[0] + counts[1]) + 30 * counts[2], 256)
        require(
            abs(score - F(r["taskLow"])) <= F(1, 2000000)
            and r["taskLow"] == r["taskHigh"],
            "wrong score",
        )
        out["/".join(base)] = {
            "panels": panels,
            "link": int(r["wizard9"]),
            "use": int(r["intervention"]),
            "answer": int(r["contact"]),
        }
    require(
        not batches and len(out) == 6 * 3 * 7 and len(main) == 5 * 3 * 7 * 128,
        "incomplete comparison",
    )
    return out


def page(template=TEMPLATE):
    text = template.read_text(encoding="utf-8")
    require(text.count("@@TRIALS@@") == 1, "wrong page")
    return text.replace(
        "@@TRIALS@@",
        json.dumps(dataset(), sort_keys=True, separators=(",", ":")).replace(
            "<", r"\u003c"
        ),
    ).encode()


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    cli.add_argument("--out", type=Path)
    a = cli.parse_args()
    if a.out:
        require(
            not a.out.resolve().is_relative_to(HERE.parent),
            "choose new external output",
        )
        write(a.out, page())
    else:
        require(page() == PAGE.read_bytes(), "outdated comparison page")
