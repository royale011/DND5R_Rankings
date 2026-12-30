"""Read-only parity check against the released per-environment table. Never changes active scores."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from strength import bands, holdout_report, percentiles, road_overview
from strength import range_table as tables
from strength import score_ranges as ranges
from strength.adventure import matched_days as day_ranges
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import encode
from strength.contracts import ENVIRONMENTS, tier

BASELINE = road_overview.NAMES / "全部阶段与环境.csv"


def compare():
    curves = holdout_report.curves()
    legacy = defaultdict(dict)
    observed = data(BASELINE)
    for row in observed:
        env = {"标准": "standard", "设定加权": "setting"}[row["环境"]]
        key = row["书目版本身份"]
        t = int(row["Tier"])
        require((env, t) not in legacy[key], "duplicate version or environment")
        legacy[key][env, t] = row
        endpoint = ranges.project(
            ranges.Span.point(float(row["两队净增pp"])), curves[t]
        )
        require(
            endpoint.low == endpoint.high
            and float(endpoint.low) == float(row["未舍入综合分"]),
            "different calibration",
        )
        candidate = ranges.describe(t, {env: endpoint}).public()
        require(
            all(candidate[k] == row[k] for k in candidate),
            "changed fixed scores or reference",
        )
    buckets = defaultdict(dict)
    matches = Counter()
    for key, source in legacy.items():
        cap = sum(
            int(r["阶段实测等级数"]) for (e, t), r in source.items() if e == "standard"
        )
        sample = {
            e: {
                t: ranges.Span.point(float(v["两队净增pp"]))
                for (env, t), v in source.items()
                if env == e
            }
            for e in ENVIRONMENTS
        }
        result = ranges.career(cap, sample, curves)
        for t, score in result.items():
            [q] = [
                source[e, t] for e in ENVIRONMENTS if source[e, t]["主副版本"] == "采用"
            ]
            require(
                score.environment is not None
                and all(q[k] == v for k, v in score.public().items()),
                "mixed career",
            )
            buckets[t, q["类型"], q["书目"]][key] = score
            matches[t] += 1
    for cohort in buckets.values():
        for out in tables.rows(cohort):
            k = out["身份"]
            require(
                not out["并列待定人数"] and out["综合档位"] == cohort[k].grade,
                "changed point output",
            )
    # The 143-identity live reference can change with a new batch. For
    # scalar input, intervals must agree with that reference, not a proxy.
    for t in range(1, 5):
        cohort = buckets[t, "subclass", "same"]
        official = {k: cohort[k].score for k, _ in tables.members()}
        plain = percentiles.Reference.make(
            {k: float(s.low) for k, s in official.items()},
            dict(tables.members()),
            highest_is_100=True,
        )
        for who, r in cohort.items():
            p, band = tables.relative(who, t, r.score, official)
            value = float(r.score.low)
            require(
                p.low == p.high
                and abs(float(p.low) - plain.percentile(value)) <= 1e-12
                and bands.band_at(t, value, plain.percentile(value)) == band,
                "incompatible same-batch reference",
            )
    require(
        len(legacy) == 588
        and len(observed) == 4616
        and matches == {1: 588, 2: 588, 3: 566, 4: 566},
        "source changed",
    )
    return {
        "shelves": len(legacy),
        "environments": len(observed),
        "selected": sum(matches.values()),
        "tiers": dict(matches),
    }


def scope():
    plans = day_ranges.verify_schedule(20)
    prior = data(ROOT / "docs/work-notes/review-scope-20261225/bank.csv")
    require(
        dict(plans) == {(int(r["level"]), r["key"]): F(r["assigned"]) for r in prior},
        "stale task bank",
    )
    for cap in (1, 4, 5, 7, 10, 13, 16, 20):
        weights = Counter()
        for (level, _), value in day_ranges.verify_schedule(cap):
            weights[tier(level)] += value
        require(
            weights == Counter(dict.fromkeys(ranges.eligible_levels(cap), 1)),
            "lost published level",
        )
    return {
        "days": len(plans),
        "coordinates": sum(int(r["total"]) for r in prior),
        "rankEligible": False,
    }


if __name__ == "__main__":
    print(encode({"prior": compare(), "target": scope()}).decode())
