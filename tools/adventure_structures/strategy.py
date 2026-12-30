"""A change to the set of policies without changing a single character.

A ready, consenting Freedom cleric can use a legal self cantrip just for
movement. Conservative play reserves the use, both variants have it available.
The character, teammates, floor, budget and all d20s are identical.
"""

from __future__ import annotations

import json
import sys
import time
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from pathlib import Path

import audit_mine as independent
from freedom import IDENT
from mine_input import inputs
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT, checksum

from strength.adventure import mine_rotation as mine
from strength.adventure.impact import Cause, Change, Decision, plan

DATA = ROOT / "docs/work-notes/panel-20261229/truce.json"
MEMBERS = frozenset(
    ("candidate", "three teammates", "replacement", "other possible leads")
)
CHOICES = [
    Decision(
        "watch first",
        "assignment",
        frozenset(("freeStep", "scout")),
        frozenset(("lead", "escort")),
        MEMBERS,
    ),
    Decision(
        "save use",
        "reserve",
        frozenset(("freeStep", "lead")),
        frozenset(("budget",)),
        MEMBERS,
    ),
    Decision(
        "recover",
        "action",
        frozenset(("budget", "escort", "lead")),
        frozenset(("pickup",)),
        MEMBERS,
    ),
    Decision(
        "verify", "resolution", frozenset(("pickup",)), frozenset(("receipt",)), MEMBERS
    ),
]


def active():
    change = Change("dual use of Guidance", Cause.STRATEGY, frozenset({"freeStep"}))
    return plan([change], CHOICES, complete=True)


def joint():
    data = json.loads(DATA.read_bytes())
    require(data["rankEligible"] is False, "scope")
    actors = ("Wizard/Diviner/XPHB", "Wizard/Abjurer/XPHB")
    methods = ("legacy", "declared", "talk", "guardTalk", "guideTalk", "exceptTalk")
    seeds = (870251, 1208749)
    expected = set(
        product((*actors, "Ref"), range(17, 21), ("mixed", "bard"), seeds, methods)
    )
    rows = {}
    for actor, lv, team, seed, arm, policy, metrics in data["rows"]:
        k = actor, lv, team, seed, arm
        require(
            k in expected
            and k not in rows
            and len(metrics) == 6
            and 0 <= metrics[0] <= 1,
            "changed pairing",
        )
        rows[k] = F(metrics[0])
    require(set(rows) == expected, "missing outcome")
    cases = []
    for actor in actors:
        for parts in [seeds, seeds[:1], seeds[1:]]:
            locations = list(product(range(17, 21), ("mixed", "bard"), parts))
            scores = {
                mode: sum(
                    (rows[actor, *key, mode] - rows["Ref", *key, mode]) * 100
                    for key in locations
                )
                / len(locations)
                for mode in methods
            }
            predicted = scores["guardTalk"] + scores["guideTalk"] - scores["legacy"]
            cases.append(
                {
                    "actor": actor,
                    "seeds": parts,
                    "netPP": {k: float(v) for k, v in scores.items()},
                    "additive": float(predicted),
                    "residual": float(scores["talk"] - predicted),
                }
            )
    roles = frozenset(["guard", "guide", "candidate", "replacement"])
    interventions = [
        Change(k, Cause.ERROR, frozenset([k])) for k in ["guardTalk", "guideTalk"]
    ]
    decisions = [
        Decision(
            "who speaks",
            "assignment",
            frozenset(["guardTalk", "guideTalk"]),
            frozenset(["ceasefire"]),
            roles,
        )
    ]
    return {
        "ref": checksum(DATA),
        "paired": len(rows),
        "cases": cases,
        "scope": plan(interventions, decisions, complete=True),
    }


def physical(h):
    return tuple((k.modifier, k.floor) for k in h[:4]), h.speed, h.swift, h.dex


def run(dest):
    groups, _names, _, supports, board = inputs()
    # The scenario starts at the panel with a known cantrip, free hand, V/S,
    # no prior concentration to preserve and no expendable slot. Both policies
    # know these facts. There is no earlier decision point in this window.
    subject = groups[IDENT, "subclass", ""][0][0]._replace(dex=5)
    require(not subject.swift and subject.speed == 30, "body")
    spare = groups[mine.BASE]
    people = (((subject, F(1)),), spare)
    cells = [(i, j, k) for i, j, k in product(range(2), range(12), range(288))]
    require(len(supports) == 288 and len(board) == 12, "domain")
    binding = digest(
        json.dumps(
            [
                people,
                supports,
                [
                    (m, k, d, s.bonus_free, s.spare_action, s.observer_on_table)
                    for m, k, s, d in board
                ],
                "ready, self, V/S, no free spell slots",
            ],
            default=str,
            sort_keys=True,
        )
    )

    def step(key, enabled, account=False):
        side, j, k = key
        _, _, s, feet = board[j]
        eligible = side == 0 and s.bonus_free
        val = [F() for _ in range(10)]
        consume = F()
        assignments = []
        for team, w in mine.weighted((people[side], *supports[k][1])):
            # The card never changes. Supply a per-attempt movement budget to
            # this existing solver. No unlimited use is added to the actor.
            moving = enabled and eligible
            q = (team[0]._replace(swift=True), *team[1:]) if moving else team
            parts = list(mine.roles(q, s))
            for a, b, answer in parts:
                assignments.append((a, b))
                counts = mine.rescue(q[a], (q[b].speed, q[b].swift), answer, feet, s)
                for pos, result in enumerate(counts):
                    val[pos] += w * result / len(parts)
                if account and moving and 0 in (a, b):
                    if a == 0:
                        reserved = mine.rescue(
                            subject, (q[b].speed, q[b].swift), answer, feet, s
                        )
                        consume += w * (counts[1] - reserved[1]) / len(parts)
                    else:
                        reserved = mine.rescue(
                            q[a], (subject.speed, False), answer, feet, s
                        )
                        consume += w * (counts[2] - reserved[2]) / len(parts)
        require(0 <= consume <= 1, "at most one charge")
        return tuple(val), tuple(assignments), consume

    @lru_cache(None)
    def oracle(crew, scene, enabled):
        first, *other = crew
        if enabled:
            first = first[:2] + (True, first[3])
        points = independent.outcomes(
            independent.offer(first, scene),
            independent.helpers(tuple(independent.offer(v, scene) for v in other)),
        )
        return tuple(F(v, independent.SCALE) for v in points)

    def clean(key):
        side, j, k = key
        _m, _test, s, feet = board[j]
        vals = [F() for _ in range(10)]
        for crew, w in mine.weighted((people[side], *supports[k][1])):
            a = oracle(
                tuple(map(physical, crew)),
                (feet, s.bonus_free, s.spare_action, s.observer_on_table),
                side == 0 and s.bonus_free,
            )
            for pos, result in enumerate(a):
                vals[pos] += w * result
        return tuple(vals)

    t = time.perf_counter()
    prior = {key: step(key, False) for key in cells}
    built = time.perf_counter()
    scope = active()
    require(scope["groups"][0]["first"] == "assignment", "late invalidation")
    after = prior.copy()
    affected = {k for k in cells if k[0] == 0 and board[k[1]][2].bonus_free}
    for k in affected:
        after[k] = step(k, True, True)
    solved = time.perf_counter()
    exact = {k: clean(k) for k in cells}
    oracleEnd = time.perf_counter()

    # Optional finer filter. If assignments do not change, and neither the
    # lead (even prone) nor a designated backup needs the extra movement,
    # neither payout nor resources can differ. Pay the lookup cost too.
    @lru_cache(None)
    def unchanged(actor, team, scene, feet):
        a = (actor, *team)
        b = (actor._replace(swift=True), *team)
        roles = tuple(mine.roles(a, scene))
        if roles != tuple(mine.roles(b, scene)):
            return False
        for lead, helper, _ in roles:
            if 0 not in (lead, helper):
                continue
            if (
                mine.previous.floor.move(
                    scene,
                    feet,
                    actor.speed,
                    down=lead == 0 and scene.observer_on_table,
                    swift=False,
                )
                == "miss"
            ):
                return False
        return True

    precise = prior.copy()
    skipped = 0
    for cell in affected:
        _, j, k = cell
        _, _, s, feet = board[j]
        if all(
            unchanged(subject, team, s, feet)
            for team, w in mine.weighted(supports[k][1])
        ):
            skipped += 1
        else:
            precise[cell] = step(cell, True, True)
    checked = time.perf_counter()
    require(precise == after, "narrow filter changed payment or role")
    require(all(after[k][0] == exact[k] for k in cells), "missed eligibility or branch")

    def proof(v):
        return digest([[k, [str(z) for z in v[k][0]]] for k in cells])

    require(
        binding
        == digest(
            json.dumps(
                [
                    people,
                    supports,
                    [
                        (m, k, d, s.bonus_free, s.spare_action, s.observer_on_table)
                        for m, k, s, d in board
                    ],
                    "ready, self, V/S, no free spell slots",
                ],
                default=str,
                sort_keys=True,
            )
        ),
        "card mutated",
    )
    rows = []
    for j, (mode, name, s, feet) in enumerate(board):
        valid = [(0, j, k) for k in range(2, 288)]

        def avg(v, idx, valid=valid):
            return str(sum(v[k][0][idx] for k in valid) / 286)

        rows.append(
            {
                "mode": mode,
                "case": name,
                "feet": feet,
                "bonus": s.bonus_free,
                "changedRoles": sum(prior[k][1] != after[k][1] for k in valid),
                "changedCompletion": sum(
                    prior[k][0][5] != after[k][0][5] for k in valid
                ),
                "expectedCharges": str(sum(after[k][2] for k in valid) / 286),
                "before": avg(prior, 5),
                "after": avg(after, 5),
            }
        )
    runs = []
    for i in range(6):
        for reduced in [False, True] if i % 2 == 0 else [True, False]:
            unchanged.cache_clear()
            tick = time.perf_counter()
            redo = prior.copy()
            calls = 0
            for cell in affected:
                _, j, k = cell
                _, _, s, feet = board[j]
                if reduced and all(
                    unchanged(subject, team, s, feet)
                    for team, w in mine.weighted(supports[k][1])
                ):
                    continue
                calls += 1
                redo[cell] = step(cell, True, True)
            runs.append([i, reduced, time.perf_counter() - tick, calls])
            require(redo == after, "repeat mismatch")
    truce = joint()
    require(
        all(row["additive"] > 0 > row["netPP"]["talk"] for row in truce["cases"]),
        "recheck interaction",
    )
    summary = {
        "rankEligible": False,
        "scope": scope,
        "sourceCard": binding,
        "repeats": runs,
        "oldPolicy": proof(prior),
        "newPolicy": proof(after),
        "total": len(cells),
        "touched": len(affected),
        "reused": len(cells) - len(affected),
        "compared": len(cells) * 10,
        "windows": rows,
        "changedRoles": sum(prior[k][1] != after[k][1] for k in cells),
        "changedTerminal": sum(prior[k][0][5] != after[k][0][5] for k in cells),
        "sameValues": sum(prior[k][0] == after[k][0] for k in affected),
        "sameAndUnspent": sum(prior[k] == after[k] for k in affected),
        "oldSeconds": built - t,
        "deltaSeconds": solved - built,
        "oracleSeconds": oracleEnd - solved,
        "filterSeconds": checked - oracleEnd,
        "skippedByFilter": skipped,
        "truce": truce,
    }
    dest.write_bytes(encode(summary))
    print({k: v for k, v in summary.items() if k not in ("scope", "truce", "windows")})


if __name__ == "__main__":
    run(Path(sys.argv[1]))
