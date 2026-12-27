"""Compare same-tier measurements in the signed predecessor, retaining like-for-like parents."""

import json
import sys
from itertools import combinations
from pathlib import Path
from statistics import correlation, mean

from strength.adventure import control_cost, review_budget
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.policy import Policy
from strength.storage import ROOT


def compare(left, right):
    require(len(left) == len(right) > 1, "not paired")
    gap = [x - y for x, y in zip(left, right, strict=True)]
    r = (
        correlation(left, right)
        if max(left) > min(left) and max(right) > min(right)
        else None
    )
    return {
        "r": round(r, 5) if r is not None else None,
        "meanGap": round(mean(abs(t) for t in gap), 6),
        "opposite": sum(
            min(a, b) < -1 and max(a, b) > 1 for a, b in zip(left, right, strict=True)
        ),
        "over5": sum(abs(t) > 5 for t in gap),
    }


def measure():
    bank, _ = control_cost.panel()
    labels = [
        str(x["tier"]) + x["id"]
        for x in json.loads(
            (ROOT / "docs/work-notes/tier-adventure-days/cards.json").read_bytes()
        )["cards"]
    ]
    require(
        labels == [str(t) + k for t in range(1, 5) for k in "ABCDE"], "moved scenario"
    )
    names = sorted(review_budget.decks())
    policy = Policy()
    pairs = []
    for stage in range(1, 5):
        amounts = {
            k: bank.task_contributions(k, stage, "standard", policy)
            for k in (*names, *review_budget.CLASSES)
        }
        coords = [f"day.{i}" for i in range(5 * (stage - 1), 5 * stage)]
        require(
            all(
                {t for t in v if t.startswith("day.")} == set(coords)
                for v in amounts.values()
            ),
            "different subjects",
        )
        weights = {
            n: w
            for layout in bank.layouts.values()
            for n, g, w in layout
            if g == "days"
        }

        def raw(who, coordinate, amounts=amounts, weights=weights):
            return amounts[who][coordinate] / weights[coordinate]

        for a, b in combinations(coords, 2):

            def read(term):
                x = [raw(n, term) for n in names]
                return x, [
                    v - raw(n.split("/")[0], term)
                    for n, v in zip(names, x, strict=True)
                ]

            left, l = read(a)
            right, r = read(b)
            pairs.append(
                {
                    "tier": stage,
                    "left": labels[int(a.split(".")[1])],
                    "right": labels[int(b.split(".")[1])],
                    "n": len(names),
                    **{"party_" + k: v for k, v in compare(left, right).items()},
                    **{"parent_" + k: v for k, v in compare(l, r).items()},
                    "rankEligible": False,
                }
            )
    return pairs


if __name__ == "__main__":
    out = Path(sys.argv[1])
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(),
        "new external directory",
    )
    out.mkdir()
    print(save(out, "legacy", measure()))
