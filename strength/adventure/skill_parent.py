"""Only the published first-attempt policy over the three signed skill inputs.
This runner accepts no help, optional spells, retries or actual campaign state.
"""

import sys
from collections import Counter
from fractions import Fraction as F
from math import prod
from pathlib import Path

from strength.adventure import review_budget
from strength.adventure import scout_groups as scout
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest


class Checks:
    """One table per world, party distribution, assignment rule and encounter.
    Record costs outside this table. Skill equality says nothing about the
    spell list or credentials of a playable character.
    """

    def __init__(self, roster):
        self.panels = scout.companions(roster)
        self.sequence = scout.watch_cycle.sequence(scout.watch_cycle.BATCHES[0])
        self.reference = {}

    def evaluate(self, form):
        require(
            len(form) == 3
            and all(type(n) is int and type(floor) is bool for n, floor in form),
            "unbound skill",
        )
        return tuple(
            sum(
                w * scout.team(tuple(sorted((*partners, form))))
                for partners, w in self.panels[group]
            )
            for group in self.sequence
        )

    def add(self, parent, distribution):
        require(parent not in self.reference, "parent already installed")
        self.reference[parent] = {p: self.evaluate(p) for p, w in distribution}
        return self.apply(parent, distribution)

    def apply(self, parent, distribution):
        require(
            sum(w for _, w in distribution) == 1
            and all(type(w) is F and w > 0 for _, w in distribution)
            and len(distribution) == len(dict(distribution)),
            "invalid weights",
        )
        reused = F()
        lookup = self.reference[parent]
        parts = []
        for form, weight in distribution:
            if form in lookup:
                rows = lookup[form]
                reused += weight
            else:
                rows = self.evaluate(form)
            parts.append((weight, rows))
        # The parent's own distribution must never determine the child's
        # weighted mean. No additional weight for a wider menu.
        if len(parts) == 1:
            return parts[0][1], reused
        return tuple(sum(w * v[i] for w, v in parts) for i in range(286)), reused


def measure(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external run",
    )
    out.mkdir()
    roster, _, _ = scout.project(root)
    fixed = {
        q["identity"]: q
        for q in data(scout.PUBLIC / "roles.csv.gz")
        if q["role"] != "build"
    }
    checks = Checks(roster)
    reserve, _ = checks.add("Ref", roster["Ref", ""])
    for c in review_budget.CLASSES:
        checks.add(c, roster[c, ""])
    results = []
    for key in sorted(review_budget.decks()):
        cls = key.split("/")[0]
        team = roster[key, ""]
        crew, share = checks.apply(cls, team)
        delta = sum(crew, F()) / 286
        t = fixed[key]
        solo = sum(w * prod(scout.tests(form)) for form, w in team)
        require(
            delta == F(t["party"])
            and F(t["alone"]) == solo
            and sum(reserve, F()) / 286 == F(t["control"]),
            "changed team or individual",
        )
        for stop in scout.ROSTERS:
            require(
                sum(
                    (a - b for a, b in zip(crew[:stop], reserve[:stop], strict=True)),
                    F(),
                )
                / stop
                == F(t["net" + str(stop)]),
                "changed marginal",
            )
        results.append(
            {
                "identity": key,
                "parent": cls,
                "sameDistribution": roster[cls, ""] == team,
                "inherited": share,
                "forms": len(team),
                "reused": sum(p in checks.reference[cls] for p, w in team),
                "sameAnswer": t["party"] == fixed[cls]["party"],
                "series": digest([str(x) for x in crew]),
                "rankEligible": False,
            }
        )
    print(save(out, "skills", results))
    print(
        Counter(
            (
                "full"
                if x["inherited"] == 1
                else "partial"
                if x["inherited"]
                else "none",
                x["sameDistribution"],
            )
            for x in results
        )
    )


if __name__ == "__main__":
    measure(*map(Path, sys.argv[1:]))
