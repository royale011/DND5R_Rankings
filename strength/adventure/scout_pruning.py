"""Prune choices, not teams. No changed tactic or test is introduced here."""

import sys
from collections import defaultdict
from fractions import Fraction as F
from functools import cache
from math import prod
from pathlib import Path

from strength.adventure import skill_parent
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest

scout = skill_parent.scout


def table(panels):
    # Joint outcomes for a given trio stay a distribution. Do not put
    # three different characters' best modifiers onto a fictitious scout.
    by = defaultdict(list)
    for partners, mass in panels:
        best = max(map(scout.aptitude, partners))
        winners = [p for p in partners if scout.aptitude(p) == best]
        by[best, len(winners)].append(
            (mass, sum(prod(scout.tests(p)) for p in winners))
        )
    require(sum(w for rows in by.values() for w, _ in rows) == 1, "missing trio")
    return tuple(
        (a, n, sum(w for w, _ in v), sum(w * p for w, p in v))
        for (a, n), v in sorted(by.items())
    )


def weights(rows, own):
    # For this program, ties are split between all eligible actors. No
    # branch is allowed to pick the winner by looking at the hidden DC.
    fixed = F()
    hero = F()
    for score, n, mass, p in rows:
        if score > own:
            fixed += p / n
        elif score == own:
            fixed += p / (n + 1)
            hero += mass / (n + 1)
        else:
            hero += mass
    require(0 <= fixed <= 1 - hero <= 1, "not a mixture")
    return fixed, hero


def score(rows, form):
    a, b = weights(rows, scout.aptitude(form))
    return a if b == 0 else a + b * prod(scout.tests(form))


def measure(folder, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "new external directory",
    )
    out.mkdir()
    roster, _, _ = scout.project(folder)
    game = skill_parent.Checks(roster)
    start = game.sequence
    raw = [table(game.panels[t]) for t in start]

    @cache
    def shares(i, value):
        return weights(raw[i], value)

    @cache
    def action(i, form):
        a, b = shares(i, scout.aptitude(form))
        return a if not b else a + b * prod(scout.tests(form))

    @cache
    def play(i, dist):
        return sum(w * action(i, p) for p, w in dist)

    @cache
    def compare(subject, base):
        max_ability = max(scout.aptitude(p) for p, w in (*base, *subject))
        result = []
        same_menu = subject == base
        independent = 0
        for i in range(len(start)):
            if same_menu:
                result.append(play(i, base))
            elif shares(i, max_ability)[1] == 0:
                # Even the strongest version of this seat cannot tie for
                # the lead under *any* of the teammates' paid choices.
                independent += 1
                result.append(play(i, base))
            else:
                result.append(play(i, subject))
        return result, independent

    rows = []
    for who in sorted(skill_parent.review_budget.decks()):
        child = roster[who, ""]
        parent = roster[who.split("/")[0], ""]
        result, n = compare(child, parent)
        rows.append(
            {
                "identity": who,
                "sameMenu": child == parent,
                "dominated": n,
                "remaining": 0 if child == parent else 286 - n,
                "series": digest([str(x) for x in result]),
                "rankEligible": False,
            }
        )
    print(save(out, "delegation", rows))
    print(
        sum(r["dominated"] for r in rows), sum(r["remaining"] for r in rows), flush=True
    )


if __name__ == "__main__":
    measure(*map(Path, sys.argv[1:]))
