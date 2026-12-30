"""Conditional 4th-level deck relay. No inferred earlier path, chest mass or final payment."""

import csv
import json
import subprocess
import sys
from collections import Counter
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from math import prod
from pathlib import Path

from strength.adventure import (
    burden_sheets,
    chain_catalog,
    field_edition,
    party_edition,
)
from strength.adventure.field_profiles import require
from strength.adventure.live_pilot import encode, sha
from strength.adventure.validation import digest
from strength.storage import ROOT

HERE = Path(__file__).parent
PICKS = ("Cleric/Light Domain/XPHB:4:0:0:0:0", "Warlock/Fiend Patron/XPHB:4:0:0:0:0")
TIMINGS = ("before", "between", "after")
RULES = ("joint", "help", "both-lift")
FIXED = ("guard", "guide", "guard-first", "guide-first")


def evidence():
    refs = json.loads((HERE / "salvage_sources.json").read_bytes())
    source = {}
    for name, (file, ptr, h) in refs.items():
        v = chain_catalog.read(file, ptr)
        require(digest(v) == h, "unreviewed chapter change " + name)
        source[name] = v
    require("4th-level" in source["level"] and source["hold"]["name"].startswith("12."), "wrong task")
    require(source["mass"]["entries"][4]["rows"][0] == ["18 or higher", "−10 ft."], "different handling")
    require(all("Scorching Ray" in str(source[k]) for k in ["cleric", "fiend"]), "missing auto preparation")
    require(
        source["ray"]["components"] == {"v": True, "s": True} and source["ray"]["level"] == 2,
        "different cast",
    )
    require(
        source["rounds"]["entries"][7]["name"] == "Round 14"
        and source["rounds"]["entries"][8]["name"] == "Rounds 15 through 19",
        "different roll-over",
    )
    return refs


def qualify(folder):
    case = party_edition.build(folder, list(PICKS), subclass_registry=True)
    field_edition.verify(case)
    packet = json.loads((case / "packet.json").read_bytes())
    for pick in PICKS:
        d = packet["selections"][pick]
        rules = [
            r
            for r in d["rules"].values()
            if r.get("printRef", {}).get("pointer") == "/spell/295"
            and r["printRef"]["name"] == "Scorching Ray"
        ]
        require(
            len(rules) == 1
            and rules[0]["basis"] == "subclass-always"
            and "Scorching Ray" in d["profile"]["known"],
            "unearned coverage",
        )

    def test(order):
        return json.loads(
            subprocess.check_output(
                ["node", "--v8-pool-size=1", str(HERE / "salvage_watch.mjs"), str(case)],
                input=encode(
                    dict(
                        picks=order,
                        hash=sha((ROOT / "5etools-src/data/spells/spells-xphb.json").read_bytes()),
                    )
                ),
                timeout=90,
            )
        )

    child = test(PICKS)
    alt = test(PICKS[::-1])
    require(
        alt["carriers"] == child["carriers"]
        and sorted(child["trials"], key=digest) == sorted(alt["trials"], key=digest),
        "ordering leak",
    )
    for r in child["trials"]:
        require(
            r["dex"] == 2
            and r["hp"] == 31
            and r["paid"] == (0 if r["blocked"] else r["slots"])
            and r["remaining"] == r["slots"] - r["paid"],
            "unverified coverage",
        )
    field_edition.verify(case)
    return dict(**child, edition=case.name)


def chance(mod, dc):
    return F(sum(n + mod >= dc for n in range(1, 21)), 20)


@lru_cache(None)
def rolls(n):
    counts = Counter({0: 1})
    for _ in range(n):
        nxt = Counter()
        for subtotal, ways in counts.items():
            for die in range(1, 7):
                nxt[subtotal + die] += ways
        counts = nxt
    return {k: F(v, 6**n) for k, v in counts.items()}


def respite(total):
    require(type(total) is int and total >= 0, "bad damage")
    return total >= 20


def trigger():
    return sum(p for n, p in rolls(6).items() if respite(n))


def boat(call):
    require(call is None or (type(call) is int and 1 <= call <= 14), "signal not during approach")
    return 10 + min(4, call or 4)


def stride(strength, speed=30):
    require(type(strength) is int and strength > 0 and type(speed) is int and speed > 0, "invalid carrier")
    penalty = 10 if strength >= 18 else 20 if strength >= 12 else 30 if strength >= 8 else speed
    # This task uses a straight line, 5-foot spaces and the printed difficult floor.
    return max(0, speed - penalty) // 10 * 5


@lru_cache(None)
def standing(hp, dex, checks, rolled):
    require(
        type(hp) is int and hp > 0 and type(checks) is int and checks >= 0 and type(rolled) is bool,
        "invalid exposure",
    )
    p = chance(dex, 10)
    active = {0: F(1)}
    for _ in range(checks):
        nxt = Counter()
        for lost, mass in active.items():
            nxt[lost] += mass * p
            for damage, freq in (rolls(2) if rolled else {7: F(1)}).items():
                if lost + damage < hp:
                    nxt[lost + damage] += mass * (1 - p) * freq
        active = nxt
    return sum(active.values(), F(0))


def deadline(start, signal, distance, steps, duo, late):
    """Earliest paid handoff for each first successful pickup. None means a wet continuation."""
    require(
        type(start) is int
        and 6 <= start <= 14
        and type(distance) is int
        and distance >= 0
        and distance % 5 == 0
        and type(steps) is int
        and steps >= 0,
        "require a starboard relay",
    )
    arrival = boat(signal)
    for t in range(start + 1, 15):
        total = t - start + 1
        # The lead assists every turn. The other carrier must spend the
        # pickup action on the first turn and a distinct handoff at the end.
        # A lone carrier can Dash on the intervening turns.
        moves = total - int(late) if duo else total * 2 - 2
        if t >= arrival and distance <= moves * steps:
            return t
    return None


@lru_cache(None)
def masks(start, from_round, limit, hurt, rolled):
    """Return ordered paid turns and the actual next-turn protections.

    Integrate over the supporter's own survival. Failure to survive stops
    casting. This character never carries the box or rolls another action.
    """
    require(type(limit) is int and 0 <= limit <= 3 and 6 <= from_round <= start <= 14, "wrong support window")
    hp = 12 if hurt else 31
    hit = trigger()

    def branch(turn, paid, ward, exposures, weight):
        if turn > 14 or len(paid) >= limit:
            yield paid, ward, weight
            return
        count = exposures + int(turn - 1 not in ward)
        prior = standing(hp, 2, exposures, rolled)
        survive = standing(hp, 2, count, rolled) / prior
        if survive < 1:
            yield paid, ward, weight * (1 - survive)
        if survive:
            yield from branch(turn + 1, paid + (turn,), ward + (turn,), count, weight * survive * hit)
            yield from branch(turn + 1, paid + (turn,), ward, count, weight * survive * (1 - hit))

    # Before the first cast there is no protected start, even if the caster
    # arrived earlier. The first branch bears all accrued saves.
    if not limit:
        return [((), (), F(1))]
    prior = standing(hp, 2, start - from_round, rolled)
    states = [((), (), 1 - prior)] if prior != 1 else []
    states.extend(branch(start, (), (), start - from_round, prior))
    require(sum(w for _, _, w in states) == 1, "lost support history")
    return states


def outcomes(when, people, hp, previous, rolled, start, from_round, limit):
    """Partition interrupted carries, actual handoffs and capsizes."""
    success = wet = cost = F(0)
    for paid, ward, mass in masks(start, from_round, limit, hp[0] == 12, rolled):

        def up(to, part=None, ward=ward):
            result = F(1)
            for i, c in enumerate(people):
                last = to - int(part is not None and i >= part)
                protected = sum(t + int(i < previous) <= last for t in ward)
                result *= standing(hp[i], c["dex"], last - from_round + 1 - protected, rolled)
            return result

        for turn, p in [*when.items(), (15, 1 - sum(when.values()))]:
            w = p * mass
            if turn == 15:
                wet += w * up(14)
            else:
                success += w * up(turn)
            for t in paid:
                if t < turn or (t == turn and previous < len(people)):
                    cost += w * up(t, previous)
    require(0 <= success + wet <= 1 and 0 <= cost <= limit, "inconsistent relay")
    return success, wet, 1 - success - wet, cost


def clocks(crew):
    out = []
    for plan, start, call, hurt, when, limit in product(
        ("guard", "guide-first", "guard-first"), range(10, 14), (None, 1), (True, False), TIMINGS, range(4)
    ):
        if plan == "guard" and when == "between":
            continue
        for entry in ("arrive", "waiting"):
            from_round = 10 if entry == "waiting" else start
            value = relay(
                crew,
                plan,
                start=start,
                call=call,
                hurt=hurt,
                timing=when,
                resources=limit,
                exposed=from_round,
            )
            out.append(
                dict(
                    plan=plan,
                    start=start,
                    call=call,
                    hurt=hurt,
                    order=when,
                    slots=limit,
                    entry=entry,
                    fromRound=from_round,
                    handoff=float(value["withCast"]),
                    wet=float(value["wetWithCast"]),
                    interrupted=float(value["interruptedWithCast"]),
                    spent=float(value["expectedSlots"]),
                )
            )
    return out


def relay(
    crew,
    strategy,
    *,
    start=11,
    distance=20,
    call=None,
    hurt=True,
    rolled=True,
    rule="joint",
    timing="before",
    resources=1,
    exposed=None,
):
    require(
        strategy in FIXED and timing in TIMINGS and rule in RULES and type(hurt) is bool, "bad assignment"
    )
    names = strategy.removesuffix("-first").split("-")
    if strategy.endswith("-first"):
        names.append("guide" if names[0] == "guard" else "guard")
    require(len(set(names)) == len(names), "same character twice")
    people = [crew[k] for k in names]
    n = len(people)
    require(n == 2 or rule == "joint", "one carrier needs no joint rule")
    total = sum(p["strength"] for p in people)
    pace = stride(total, min(p["speed"] for p in people))
    success = chance(people[-1]["ath"], 12)
    if rule == "help" and people[0]["trained"]:
        success = 1 - (1 - success) ** 2
    if rule == "both-lift":
        success *= chance(people[0]["ath"], 12)
    # Simultaneous possession is conditional. If either carrier drops or
    # loses their action, the rescue of the object needs a separate replay.
    when = Counter()
    for t in range(start, 15):
        hand = deadline(t, call, distance, pace, n == 2, rule == "both-lift")
        if hand:
            when[hand] += (1 - success) ** (t - start) * success
    untimely = 1 - sum(when.values())
    hp = [12 if hurt else c["hp"] for c in people]
    exposed = start if exposed is None else exposed
    require(type(exposed) is int and 6 <= exposed <= start, "unjustified exposure")
    first_checks = start - exposed + 1
    caster = standing(12 if hurt else 31, 2, first_checks, rolled)
    skip = trigger()
    previous = {"before": 0, "between": 1, "after": n}[timing]

    def divide(covered):
        delivered = F(0)
        wet = F(0)
        # Count the carrier's start-of-turn save, including the delivery
        # turn, unless their next start is protected by a paid success.
        for turn, p in [*when.items(), (15, untimely)]:
            last = min(turn, 14)
            prob = p
            for i, c in enumerate(people):
                protected = start + int(i < previous)
                hits = last - exposed + 1 - int(covered and protected <= last)
                prob *= standing(hp[i], c["dex"], hits, rolled)
            if turn == 15:
                wet += prob
            else:
                delivered += prob
        return delivered, wet, 1 - delivered - wet

    ordinary = divide(False)
    effective = divide(True)
    ray = tuple(a + caster * skip * (b - a) for a, b in zip(ordinary, effective))
    # In this relay the box begins on the deck. Nobody can pass it on in
    # the opening turn. An interrupted group pays no subsequent cover cost.
    used = caster * prod(
        standing(hp[i], c["dex"], first_checks - int(i >= previous), rolled) for i, c in enumerate(people)
    )
    multi = outcomes(when, people, hp, previous, rolled, start, exposed, resources)
    if resources == 1:
        require((*ray, used) == multi, "independent first-turn calculation disagrees")
    if resources == 0:
        require((*ordinary, 0) == multi, "unsupported free protection")
    ray, used = multi[:3], multi[3]
    require(all(sum(q) == 1 and min(q) >= 0 for q in [ordinary, effective, ray]), "lost branch")
    require(ray[0] >= ordinary[0] and (resources > 1 or ray[0] <= effective[0]), "invalid coverage")
    return dict(
        strength=total,
        feet=pace,
        pick=success,
        boat=boat(call),
        unopposed=sum(when.values(), F(0)),
        handed=ordinary[0],
        overboard=ordinary[1],
        interrupted=ordinary[2],
        protected=effective[0],
        withCast=ray[0],
        wetWithCast=ray[1],
        interruptedWithCast=ray[2],
        gain=ray[0] - ordinary[0],
        expectedSlots=used,
    )


def study(work):
    require(not work.resolve().is_relative_to(ROOT), "external destination only")
    work.mkdir()
    sources = evidence()
    binding = qualify(work)
    people = {
        r["role"].lower(): dict(**r, strength=burden_sheets.attributes(r["role"], 4)[0])
        for r in binding["carriers"]
    }
    rows = []
    for plan, start, distance, call, hurt, rolled in product(
        FIXED, [10, 11, 12, 13], [10, 20, 30], [None, 1], [True, False], [True, False]
    ):
        for rule in RULES if plan.endswith("-first") else ["joint"]:
            for timing in TIMINGS if plan.endswith("-first") else ("before", "after"):
                terms = relay(
                    people,
                    plan,
                    start=start,
                    distance=distance,
                    call=call,
                    hurt=hurt,
                    rolled=rolled,
                    rule=rule,
                    timing=timing,
                )
                rows.append(
                    dict(
                        plan=plan,
                        start=start,
                        distance=distance,
                        call=call,
                        hurt=hurt,
                        rolled=rolled,
                        rule=rule,
                        timing=timing,
                        **{k: float(v) if type(v) is F else v for k, v in terms.items()},
                    )
                )
    table = work / "relay.csv"
    with table.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0], lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    views = clocks(people)
    comparison = work / "clocks.csv"
    with comparison.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(views[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(views)
    meta = dict(
        rankEligible=False,
        scope="starboard relay only",
        cards=binding,
        people=people,
        trigger=str(trigger()),
        sources=sources,
        program={
            name: sha((HERE / name).read_bytes())
            for name in [
                "salvage_watch.mjs",
                "salvage_watch.py",
                "salvage_sources.json",
                "companion_skills.mjs",
                "burden_sheets.py",
            ]
        },
        table=sha(table.read_bytes()),
        clocks=sha(comparison.read_bytes()),
        observations=len(views),
        count=len(rows),
    )
    (work / "audit.json").write_text(json.dumps(meta, sort_keys=True, indent=2, ensure_ascii=False) + "\n")
    print(len(rows), float(trigger()))


if __name__ == "__main__":
    study(Path(sys.argv[1]).resolve())
