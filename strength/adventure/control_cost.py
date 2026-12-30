"""Counterfactual removal from the released table; no change to its weights."""

import json
import sys
from math import fsum, isclose
from pathlib import Path

from strength import bands, build_careers, range_check
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import encode
from strength.function import core
from strength.policy import Policy
from strength.scoring import Scores


def panel():
    keys = {r["书目版本身份"] for r in data(range_check.BASELINE)}
    path = ROOT / "data/strength"
    folder = (
        path / "local" / json.loads((path / "current.json").read_bytes())["release"]
    )
    return Scores(folder, include_keys=keys), build_careers.load(folder)[0]


def weights(axis, drop):
    keep = set(range(4)) - set(drop)
    values = core.CASE_W
    total = fsum(values[i] for i in keep)
    require(0 < total < 1, "must preserve the axis")
    return {
        f"control.{axis}.{i}": v * core.AXIS_W[axis] / (2 * total) if i in keep else 0
        for i, v in enumerate(values)
    }


def changes(banks, original, adjusted):
    new = [b.evaluate(Policy.from_dict({"terms": adjusted})) for b in banks]
    diff = []
    for base, trial in zip(original, new, strict=True):
        require(set(base) == set(trial), "cohort drift")
        for (who, t), a in base.items():
            b = trial[who, t]
            left, right = a.primary, b.primary
            amount = right.continuous - left.continuous
            diff.append(
                (
                    who,
                    t,
                    amount,
                    bands.band(t, left.continuous) != bands.band(t, right.continuous),
                    left.environment != right.environment,
                )
            )
    worst = max(diff, key=lambda r: abs(r[2]))
    return {
        "rows": len(diff),
        "changed": sum(abs(v) > 1e-8 for _, _, v, _, _ in diff),
        "band": sum(int(b) for *_, b, e in diff),
        "environmentRows": sum(int(e) for *_, e in diff),
        "meanAbs": round(fsum(abs(v) for _, _, v, _, _ in diff) / len(diff), 7),
        "maxAbs": round(abs(worst[2]), 7),
        "example": worst[0],
        "tier": worst[1],
        "direction": round(worst[2], 7),
        "rankEligible": False,
    }


def measure():
    banks = panel()
    original = [b.evaluate() for b in banks]
    require([len(t) for t in original] == [2308, 40], "public cohorts")
    old = {
        (r["书目版本身份"], int(r["Tier"])): r
        for r in data(range_check.BASELINE)
        if r["主副版本"] == "采用"
    }
    for k, row in original[0].items():
        require(
            row.primary.continuous == float(old[k]["未舍入综合分"])
            and bands.band(k[1], row.primary.continuous) == old[k]["综合档位"],
            "grade parity",
        )
    groups = {}
    # Compare at both party positions in both environments. A similar mean
    # across characters cannot establish equivalent level contributions.
    for bank in banks:
        for layout in bank.layouts.values():
            w = {k: v for k, g, v in layout if g == "control"}
            require(len(w) == 70 and isclose(sum(w.values()), 0.18), "auxiliary terms")
            if not groups:
                groups = w
            require(w == groups, "different weight by tier or shelf")
    results = []
    for i, axis in enumerate(core.AXES):
        for q in range(4):
            term = f"control.{i}.{q}"
            delta = weights(i, [q])
            require(
                isclose(groups[term], core.AXIS_W[i] * core.CASE_W[q] / 2)
                and isclose(sum(delta.values()), core.AXIS_W[i] / 2),
                "bad redistribution",
            )
            results.append(
                {
                    "term": term,
                    "axis": axis,
                    "weightPct": round(groups[term] * 100, 6),
                    **changes(banks, original, delta),
                }
            )
    summary = []
    for name, mask in (("last", [3]), ("last-two", [2, 3])):
        overrides = {k: v for i in range(11) for k, v in weights(i, mask).items()}
        summary.append(
            {
                "test": name,
                "removed": len(mask) * 11,
                **changes(banks, original, overrides),
            }
        )
    return results, summary, groups


if __name__ == "__main__":
    out = Path(sys.argv[1])
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external directory",
    )
    out.mkdir(parents=True)
    results, summary, groups = measure()
    print(save(out, "control", results))
    print(save(out, "control-sets", summary))
    (out / "weights.json").write_bytes(encode(groups))
    print(summary)
