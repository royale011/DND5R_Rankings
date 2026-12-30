"""Present joint plans by opening batch. Never choose a plan by achieved score."""

import csv
import io
from collections import defaultdict
from fractions import Fraction as F

from . import signs_trials as trial
from .decision_trials import table
from .field_profiles import require
from .passage_score import PARTS


def worth(mask):
    require(len(mask) == 3 and set(mask) <= {"Y", "-"}, "unreadable objectives")
    return sum(
        PARTS[k]
        for k, m in zip(("workshop", "retreat", "mage"), mask, strict=True)
        if m == "Y"
    )


def contrasts(files):
    data = defaultdict(dict)
    for tag in ("study", "lead", "identity"):
        for r in csv.DictReader(
            io.StringIO(files[tag + "-pairs.csv"].decode("utf-8-sig"))
        ):
            seed = int(r["seed"])
            panels = [
                i + 1 for i, base in enumerate(trial.FRESH) if base <= seed < base + 64
            ]
            require(len(panels) == 1, "unpaired opening")
            key = (tag, r["cost"], r["class"], r["kit"], panels[0])
            team, ref = map(worth, [r["goals"], r["refGoals"]])
            require(
                seed not in data[key] and team - ref == F(r["task"]),
                "incorrect marginal result",
            )
            data[key][seed] = (
                team,
                ref,
                r["team"].count("D"),
                r["replacement"].count("D"),
            )
    out = [
        [
            "trial",
            "info",
            "class",
            "plan",
            "panel",
            "n",
            "team",
            "replacement",
            "net",
            "teamDeaths",
            "replacementDeaths",
            "teamChange",
            "replacementChange",
            "netChange",
            "teamBetter",
            "teamWorse",
            "netUpWhileTeamDown",
        ]
    ]
    for (tag, condition, who, plan, i), cases in sorted(data.items()):
        benchmark = data[tag, condition, who, "hunch", i]
        require(
            len(cases) == 64 and cases.keys() == benchmark.keys(), "missing benchmark"
        )

        def summary(batch):
            team, ref, a, b = map(sum, zip(*batch.values(), strict=True))
            return [team / 64, ref / 64, (team - ref) / 64, a, b]

        result, original = summary(cases), summary(benchmark)
        gain = loss = contrary = 0
        for seed, (team, ref, *_) in cases.items():
            a, b = benchmark[seed][:2]
            gain += team > a
            loss += team < a
            contrary += team < a and team - ref > a - b
        diff = [v - u for v, u in zip(result[:3], original[:3], strict=True)]
        out.append(
            [
                tag,
                condition,
                who,
                plan,
                i,
                len(cases),
                *map(float, result[:3]),
                *result[3:],
                *map(float, diff),
                gain,
                loss,
                contrary,
            ]
        )
    return table(out)
