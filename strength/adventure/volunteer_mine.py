"""Who can use the time after a perception check at Goldwarren? Exact, conditional controls."""

import csv
from collections import Counter
from dataclasses import replace
from fractions import Fraction as F
from functools import lru_cache

from strength.adventure import goldwarren_floor as floor
from strength.adventure import goldwarren_routes as route
from strength.adventure import inquiry_report as old
from strength.adventure import social_actions
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT
from strength.adventure.margin_review import classify

TESTS = (
    ("near", "near", route.PANEL),
    ("reach", "reach", route.PANEL),
    ("rubble", "rubble", route.PANEL),
    ("observerFalls", "reach", replace(route.PANEL, observer_on_table=True)),
    ("spentBonus", "reach", replace(route.PANEL, bonus_free=False)),
    ("dash", "reach", replace(route.PANEL, spare_action=True)),
)
SCOPE = ("listed", "reverse", "mobile", "shared")
PRIOR = ROOT / "docs/work-notes/inquiry-20261218/mine.csv"


def peers(team, skills):
    # Same expected result and minimum as the earlier audition. All character
    # sheets in this check have ordinary dice before the scene is announced.
    candidates = []
    for i, person in enumerate(team):
        for name in skills:
            s = person[name]
            require(not s.advantage, "review always-on advantage")
            candidates.append(
                (
                    (
                        sum(max(d, s.floor) + s.modifier for d in range(1, 21)),
                        s.floor + s.modifier,
                    ),
                    i,
                    name,
                )
            )
    best = max(z[0] for z in candidates)
    tie = [(i, k) for v, i, k in candidates if v == best]
    require(tie[0] == social_actions.assign(team, skills), "different leader")
    require(
        len({(team[i][k].modifier, team[i][k].floor) for i, k in tie}) == 1,
        "different check distributions",
    )
    return tie


def select(seats, style, scene):
    require(style in SCOPE, "unknown choice")
    pool = tuple(i for i, _ in peers(tuple(s.actor for s in seats), ("Perception",)))
    if style in ("listed", "reverse"):
        return (pool[0 if style == "listed" else -1],)
    if style == "shared":
        return pool

    # No DC, future fall, distance to a dropped item, or future die.
    # Prefer the person who can move more without giving up an action.
    def mobility(i):
        s = seats[i]
        speed = s.speed * (1 + int(scene.bonus_free and s.swift))
        return speed, s.speed, s.dex_save if scene.observer_on_table else 0

    top = max(map(mobility, pool))
    return tuple(i for i in pool if mobility(i) == top)


def get_copy(seats, i, scene, feet):
    front = (seats[i], *seats[:i], *seats[i + 1 :])
    result = floor.acquisition(front, scene, feet)
    # Independent dice count on the same clear, bright, one-turn window.
    person = seats[i]
    eye = person.actor["Perception"]
    noticed = F(sum(max(eye.floor, d) + eye.modifier >= 12 for d in range(1, 21)), 20)
    budget = person.speed * (
        1 + int(scene.spare_action) + int(person.swift and scene.bonus_free)
    )
    reaches = sum(
        feet
        + (
            person.speed // 2
            if scene.observer_on_table and d + person.dex_save < 16
            else 0
        )
        <= budget
        for d in range(1, 21)
    )
    require(
        result["noticed"] == F(7, 10) * noticed
        and result["kept"] == result["noticed"] * F(reaches, 20),
        "different physical opportunity",
    )
    return result["kept"]


@lru_cache(None)
def examine(seats, scene, feet):
    team = tuple(p.actor for p in seats)
    options = select(seats, "shared", scene)
    values = {i: get_copy(seats, i, scene, feet) for i in options}
    require(
        values[options[0]] == floor.acquisition(seats, scene, feet)["kept"], "old hand"
    )

    # The original order is kept for the hearing. A lookout is not assigned
    # to every subsequent activity.
    def hear(meeting, p):
        return route.conclude(team, meeting, route.NEUTRAL, "friendly", F(0), p)

    results = {"tie": F(len(options) > 1), "diverge": F(len(set(values.values())) > 1)}
    for name in SCOPE:
        pool = select(seats, name, scene)
        p = sum(values[j] for j in pool) / len(pool)
        private = hear(route.PRIVATE, p)
        open_ = hear(route.OPEN, p)
        results.update(
            {
                name + "Pick": p,
                name + "Paper": private["detained"],
                name + "Verified": open_["detained"],
                name + "Wait": open_["delay"],
            }
        )
        require(
            open_["detained"] == results["listedVerified"]
            and open_["delay"] == 34 * (open_["detained"] - private["detained"]),
            "effect on proof",
        )
    return results


def rows(src):
    groups = old.join(src / "hands", src / "body", old.sources()["bodies"])
    paths, decision = old.routes()
    with PRIOR.open(encoding="utf-8-sig") as stream:
        prior = {
            (x["identity"], x["variant"], x["anchor"]): x
            for x in csv.DictReader(stream)
        }
    audit = Counter()
    output = []
    for mode in paths:
        if mode in decision["quarantined"]:
            continue
        by = {}
        for (identity, role, variant, level), persons in sorted(groups.items()):
            if level != 7:
                continue
            for anchor in old.SUPPORT:
                rest = groups[
                    anchor, "base" if anchor == "Bard" else "replacement", "", 7
                ]
                totals = {k: Counter() for k, *_ in TESTS}
                for seat, w in persons.items():
                    for buddy, v in rest.items():
                        seats = (seat, *old.other_seats(7), buddy)
                        if mode == decision["primary"]:
                            pool = select(seats, "shared", route.PANEL)
                            audit["cases"] += 1
                            audit["tied"] += len(pool) > 1
                            audit["saving"] += (
                                len({seats[i].dex_save for i in pool}) > 1
                            )
                            audit["moving"] += (
                                len({(seats[i].speed, seats[i].swift) for i in pool})
                                > 1
                            )
                            for keys in (
                                ("Persuasion",),
                                social_actions.PRESS,
                                ("Investigation",),
                                ("Sleight",),
                                ("Arcana", "Religion"),
                            ):
                                audit["speechChecks"] += 1
                                audit["speechTies"] += (
                                    len(peers(tuple(p.actor for p in seats), keys)) > 1
                                )
                        for k, location, scene in TESTS:
                            current = examine(
                                seats, scene, paths[mode][location]["travel"]
                            )
                            for field, y in current.items():
                                totals[k][field] += w * v * y
                if mode == decision["primary"]:
                    x = prior.pop((identity, variant, anchor))
                    require(x["role"] == role, "role")
                    for k, *_ in TESTS:
                        require(
                            old.percent(totals[k]["listedPaper"])
                            == x["paper" if k == "near" else k],
                            "missed old result",
                        )
                    require(
                        old.percent(totals["near"]["listedVerified"]) == x["supported"]
                        and old.percent(totals["near"]["listedPick"]) == x["heldCopy"],
                        "different hearing",
                    )
                by[identity, role, variant, anchor] = totals
        for (identity, role, variant, anchor), totals in by.items():
            for key, location, scene in TESTS:
                y = totals[key]
                ref = by["Ref", "replacement", "", anchor][key]
                row = {
                    "identity": identity,
                    "role": role,
                    "variant": variant,
                    "anchor": anchor,
                    "mode": mode,
                    "case": key,
                    "feet": paths[mode][location]["travel"],
                }
                for field, v in y.items():
                    row[field] = old.percent(v / 100 if field.endswith("Wait") else v)
                for style in SCOPE:
                    delta = y[style + "Paper"] - ref[style + "Paper"]
                    before = y["listedPaper"] - ref["listedPaper"]
                    change = y[style + "Paper"] - y["listedPaper"]
                    row[style + "Net"] = old.percent(delta)
                    row[style + "Effect"] = old.percent(delta - before)
                    row[style + "Direction"] = classify(
                        (change, change), (change + before - delta,) * 2
                    )
                output.append(row)
    require(not prior and audit["cases"] == 2691, "opening coverage")
    return output, dict(audit), decision
