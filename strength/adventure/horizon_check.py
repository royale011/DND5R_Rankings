"""Independent conservation, guard, clock and rule checks for the 2E budget study."""

from collections import Counter

from . import grid_audit, grid_policy, roving, soul_scope
from . import rejoin_check as prior
from . import rejoin_stats as stats
from .chain_catalog import require

C = "cleric"
NAMES = ("wizard", C, "warlock", "rogue")


def geometry(mode, k, v):
    soul_scope.inspect(v, mode)
    for e in v.get("banish", []):
        if e["kind"] != "exile-attempt":
            continue
        feet = grid_audit.span(grid_audit.diff(e["a"], e["b"]), mode)
        grid_policy.consistent(
            feet == e["distance"] and 0 <= feet <= 30, "Banishment range"
        )
        require(
            e["source"] == "area35"
            and e["start"] in ("area35", "near35", "white35-rim"),
            "unproved point",
        )


def stock(v):
    debits = Counter()
    for when, id_, spell, rank, route, _ in v["spells"]:
        if route == "slot":
            debits[id_, rank] += 1
        else:
            require(route == "cantrip" and not rank, "untracked slot")
    for (id_, hp, slots), (who, hd, start, con, speed), body in zip(
        v["actors"], v["stock"], v["final"], strict=True
    ):
        require(
            who == id_ == body["id"]
            and id_ in NAMES
            and hp == body["hp"]
            and hd == v["q"]["level"]
            and speed == 30
            and con == 2,
            "identity",
        )
        require(
            all(
                a - debits[id_, i] == b >= 0
                for i, (a, b) in enumerate(zip(start, slots, strict=True), 1)
            ),
            "resource changed",
        )
    require(
        len({(t, i) for t, i, n, _, r, _ in v["spells"] if r == "slot"})
        == sum(debits.values()),
        "same turn",
    )
    q = v["q"]
    if q["ward"]:
        spell, rank = "cast-death-ward", 4
    elif q["boost"]:
        spell, rank = "cast-aid", q["boost"]
    elif v.get("banish"):
        spell, rank = "cast-banishment", 4
    else:
        spell, rank = None, None
    require(len(v["watch"]) == int(spell is not None), "unmatched protection")
    if spell:
        (cast,) = v["watch"]
        t, hero, op, channel, n, grant, target = cast
        require(
            hero == C
            and channel == "main"
            and n == rank
            and op == spell
            and "prepared" in grant
            and spell[5:].replace("-", " ").title() in grant
            and [t, C, op, n, "slot", target] in v["spells"],
            "false receipt",
        )
        if op != "cast-banishment":
            require(t == 6, "wrong start")


def protect(target, paid, hits, uses, salvos):
    """One prevented knockout, even within a multiattack. Do not pool damage."""
    expected = None
    last = 0
    for t, i, by, hp, amount, end, kept, dead in hits:
        require(t >= last and amount >= 0 and hp >= 0, "damage order")
        last = t
        trigger = bool(
            target == i
            and paid
            and not expected
            and paid["since"] <= t < paid["until"]
            and 0 < hp <= amount
        )
        require(
            kept == trigger
            and end == (1 if trigger else max(hp - amount, 0))
            and not (kept and dead),
            "wrong replacement",
        )
        if trigger:
            expected = (t, i, by, hp, amount)
    require(len(uses) == int(bool(expected)), "incorrect number of triggers")
    if expected:
        (r,) = uses
        require(
            (r["at"], r["target"], r.get("from"), r["before"], r["amount"]) == expected
            and r["after"] == 1
            and r["expires"] == paid["until"],
            "wrong protected actor",
        )
    for t, actor, parts in salvos:
        for j, (i, hp, n, new, crit) in enumerate(parts):
            if j:
                require(
                    (parts[j - 1][0] == i) == bool(parts[j - 1][3]),
                    "incorrect transfer of attacks",
                )
            saved = expected == (t, i, actor, hp, n) and new == 1
            require(
                hp > 0 and (saved or new == max(0, hp - n)), "undocumented survival"
            )
    return expected


def exile(v):
    q = v["q"]
    events = v.get("banish", [])
    if not events:
        return
    a = events[0]
    require(
        a["kind"] == "exile-attempt"
        and a["by"] == C
        and a["until"] == a["at"] + 60
        and a["sealed"] == (q["exile"] == "blocked")
        and v["watch"][0][0] == a["at"]
        and v["watch"][0][-1] == "troll35",
        "wrong dismissal",
    )
    test = a["check"]
    if a["sealed"]:
        require(not test and not a["away"] and len(events) == 1, "blocked travel")
        return
    require(
        test["id"] == "troll35"
        and test["stat"] == "cha"
        and len(test["faces"]) == 1
        and test["modifier"] == -2
        and a["dc"] == test["dc"]
        and 1 <= test["faces"][0] <= 20
        and (test["faces"][0] - 2 >= test["dc"]) == test["passed"] != a["away"],
        "unpaid Charisma save",
    )
    if not a["away"]:
        require(len(events) == 1, "absence on save")
        return
    end = events[-1]
    returns = end["kind"] == "exile-return"
    require(
        sum(k["kind"] == "exile-return" for k in events) == int(returns),
        "repeated return",
    )
    broken = None
    for z in events[1 : len(events) - int(returns)]:
        require(z["kind"] == "exile-check" and broken is None, "lost focus")
        (roll,) = z["checks"]
        dc = min(30, max(10, z["amount"] // 2))
        require(
            roll["dc"] == dc
            and roll["mod"] == 2
            and 1 <= roll["die"] <= 20
            and (roll["die"] + 2 >= dc and z["hp"] > 0) == z["held"],
            "wrong concentration",
        )
        if not z["held"]:
            broken = z["at"]
    if returns:
        require(
            end["point"] == a["start"]
            and end["at"] == (broken if broken is not None else a["until"])
            and end["why"] == ("broken" if broken is not None else "duration")
            and end["hp"] >= a["hp"],
            "bad return",
        )
    else:
        require(
            not broken
            and v["at"] < a["until"]
            and v["last"]["at"] == "temporary-demiplane"
            and not v["passed"],
            "missing giant",
        )
    stop = end["at"] if returns else v["at"] + 1
    require(
        not any(a["at"] < t < stop for t, id_, _, _ in v["salvos"] if id_ == "troll35"),
        "attack from demiplane",
    )
    require(
        not any(a["at"] < e["at"] < stop for e in v["trail"]), "witness from demiplane"
    )
    require(
        not any(
            a["at"] < t < stop and who == C and spell == "cast-spirit-guardians"
            for t, who, spell, *_ in v["spells"]
        ),
        "dual focus",
    )


def arrival(v):
    first = roving.first(v)
    require(
        set(v["halted"]) == {z[2] for z in v["rolls"] if z[-1] >= 15}
        and bool(v["proof"]) == v["passed"],
        "wrong gate result",
    )
    if first:
        b = v["boundary"][0]
        require(
            b["at"] == first[0]
            and b["rolled"]
            and not b["covering"]
            and b["called"] == bool(v["q"]["detail"]["people"]),
            "wrong reentry",
        )
        require(
            [r["id"] for r in v["visitors"]]
            == [z["id"] for z in v["q"]["detail"]["people"]],
            "different column",
        )
        occupants = {
            r[1]: r[0]
            for r in v["receipts"]
            if r[2] == "entry-circle" or r[2] == "cross-black" and r[5] == "g31"
        }
        for t, g, serial, steps in v["salvos"]:
            if g.startswith("roaming-"):
                require(
                    t >= first[0] + 6
                    and all(occupants.get(i, t) < t for i, *_ in steps),
                    "attack across portal",
                )
    else:
        require(not v["boundary"] and not v["passed"], "unearned contact")
    if v["passed"]:
        require(
            v["reusable"]
            and v["proof"]["key"] == v["key"]["id"] == "rebel-key"
            and v["key"]["holder"] == v["proof"]["custodian"] == "follow-lead"
            and {
                r[1]
                for r in v["receipts"]
                if r[2] == "cross-black" and r[5] == "g33" and r[0] <= v["proof"]["at"]
            }
            == {"follow-lead", "follow-partner"},
            "missing scouts",
        )


def opening(v):
    q = v["q"]
    require(
        v["rankEligible"] is False and not v["problem"] and v["at"] < 28800,
        "unbound endpoint",
    )
    prior.verify_early(v)
    prior.verify_support(v)
    prior.check_care(v)
    if not v["wards"][1:]:
        prior.gates(v)
    stock(v)
    arrival(v)
    exile(v)
    cast = v["wards"][:1]
    require(bool(cast) == bool(q["ward"]), "unknown target")
    if cast:
        e = cast[0]
        require(
            e["target"] == q["ward"] == v["watch"][0][6]
            and e["by"] == C
            and e["at"] == e["since"] == 6
            and e["until"] == 28806
            and e["slots"][3] == 2,
            "wrong protection",
        )
    protect(
        q["ward"],
        cast[0] if cast else None,
        v["wardHits"],
        v["wards"][1:],
        [(t, g, a) for t, g, _, a in v["salvos"]],
    )
    require(
        stats.record(v)["slots"] == sum(x[4] == "slot" for x in v["spells"]), "no slot"
    )
