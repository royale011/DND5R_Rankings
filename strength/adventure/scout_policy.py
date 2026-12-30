"""Before any roll, vary which skill the party prioritizes in a single scout."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from functools import cache
from math import prod
from pathlib import Path

from strength.adventure import benefit_review
from strength.adventure import scout_groups as first
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

PUBLIC = ROOT / "docs/work-notes/scout-policy-20261227"
MODES = ("combined", "perception", "balanced")


def rank(profile, mode):
    require(mode in MODES, "unknown plan")
    each = [modifier * 4 + 9 * int(trained) for modifier, trained in profile]
    return (
        each[1] if mode == "perception" else min(each) if mode == "balanced" else 0,
        sum(each),
    )


@cache
def assess(group, mode):
    largest = max(rank(x, mode) for x in group)
    appointed = [x for x in group if rank(x, mode) == largest]
    return sum(prod(first.tests(k)) for k in appointed) / len(appointed)


def reports(root):
    roster, _, _ = first.project(root)
    trios = first.companions(roster)
    arms = [(k, v) for k, opts in trios.items() for v in opts]
    require(len(trios) == 286 and arms, "all trios")
    reserve = roster["Ref", ""]
    known = {
        (q["identity"], q["variant"]): q for q in data(first.PUBLIC / "roles.csv.gz")
    }

    @cache
    def outcome(profile, mode):
        return (
            sum(
                share * assess(tuple(sorted((*team, profile))), mode)
                for _, (team, share) in arms
            )
            / 286
        )

    def whole(entry, mode):
        return sum(mass * outcome(profile, mode) for profile, mass in entry)

    baselines = {k: whole(reserve, k) for k in MODES}
    rows = []
    base = MODES[0]
    for key, menu in sorted(roster.items()):
        if key == ("Ref", ""):
            continue
        values = {mode: whole(menu, mode) for mode in MODES}
        prior = known.pop(key)
        require(
            values[base] == F(prior["party"])
            and baselines[base] == F(prior["control"]),
            "unpaired original",
        )
        for mode in MODES[1:]:
            change = benefit_review.flow(
                "11/scout/" + mode,
                key[0],
                key[1],
                "one-scout",
                "first-attempt",
                "Ref",
                [values[base], values[mode], baselines[base], baselines[mode]],
                lambda v: (v, v),
            )
            before = values[base] - baselines[base]
            after = values[mode] - baselines[mode]
            rows.append(
                {
                    **change,
                    "mode": mode,
                    "prior": before,
                    "net": after,
                    "opposite": before * after < 0,
                }
            )
    require(not known and len(rows) == 1094, "missing profile")
    history = data(first.cards.PUBLIC.parent / "gate-versions-20261227/history.csv")
    summary = []
    for mode in MODES[1:]:
        part = [x for x in rows if x["mode"] == mode]
        counter = Counter(x["known"] for x in part)
        history.append(
            {
                "scope": part[0]["scope"],
                "n": len(part),
                **{t: counter[t] for t in benefit_review.LABELS},
            }
        )
        summary.append(
            {
                "mode": mode,
                "n": len(part),
                "control": baselines[mode],
                "earlier": baselines[base],
                "negative": sum(x["net"] < 0 for x in part),
                "reversal": sum(x["opposite"] for x in part),
                "largest": max(abs(x["netChange"]) for x in part),
                "rankEligible": False,
            }
        )
    return {"positions": rows, "methods": summary, "history": history}


def build(root=None, out=None):
    first.build()
    gate = first.cards.PUBLIC.parent / "gate-versions-20261227/history.csv"
    meta = {
        "program": sha(Path(__file__).read_bytes()),
        "source": sha((first.PUBLIC / "evidence.json").read_bytes()),
        "earlier": sha(gate.read_bytes()),
        "rankEligible": False,
    }
    if root is None:
        saved = json.loads((PUBLIC / "evidence.json").read_bytes())
        entries = saved.pop("tables")
        require(saved == meta, "different scout")
        for (n, size, h), (name, total) in zip(
            entries,
            (("positions.csv.gz", 1094), ("methods.csv", 2), ("history.csv", 2261)),
            strict=True,
        ):
            require(
                n == name
                and size == len(data(PUBLIC / n)) == total
                and sha((PUBLIC / n).read_bytes()) == h,
                "missing control",
            )
        return
    require(
        out
        and not out.exists()
        and all(not t.resolve().is_relative_to(ROOT.resolve()) for t in (root, out)),
        "fresh output",
    )
    groups = reports(root)
    out.mkdir()
    meta["tables"] = [
        save(out, k, rows, compress=k == "positions") for k, rows in groups.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta))
    print(groups["methods"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
