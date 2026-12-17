"""Check only information known on entry, then follow both actual stones to the end."""

from itertools import pairwise

from . import dens_grid as board
from . import grid_policy as grid
from . import recognition_guard as guard
from . import treasury_account as site
from .field_profiles import require
from .perch_audit import NODES, POS, A, B, D, G, H, W
from .wing_audit import spell

PAIR = [B, G]
HERE = [160, 90, 0]
PILE = [150, 110, 0]
EDGE = [100, 50, 40]
HOME = [[A, "vane", None], [D, "vane", None]]
DOOR = "cast:Dimension Door"


def hole(m, jump, src, dst):
    grid.consistent(
        jump["origin"] == src
        and jump["destination"] == dst
        and jump["offset"] == board.delta(src, dst)
        and jump["feet"] == board.span(m, src, dst) <= 500,
        "unmeasured door",
    )
    require(jump["ids"] == PAIR and jump["outcome"] == "arrival", "passenger lost")


def entry(m, seat, p, appearance):
    n = p["next"]
    l = p["last"]
    ref = seat == "Ref"
    at = n["at" if ref else "end"]
    (jump,) = n["doors" if ref else "jumps"]
    hole(m, jump, jump["origin"], HERE)
    ops = n["actions"]
    sample = l["reach"]["specimen"]
    caster, token, facts = next(x for x in l["crew"] if x[0] == B)
    actual = next(x for x in ops if x[2] == "compare-sapphire")
    use = n["spells" if ref else "charges"][-1]
    require(
        n["stage"] == "arrived"
        and not p["faults"]
        and not p["rankEligible"]
        and not l["rankEligible"]
        and p["initial"]["roster"] == [seat, "Guard", "Bard", "Guide"]
        and actual[:2] == ([sample["action"], B] if ref else [B, sample["action"]])
        and sample
        == dict(
            actor=caster,
            who=H,
            item=A,
            at=actual[4],
            action=sample["action"],
            **{"from": token},
        )
        and actual[3] == "main"
        and actual[4] < at
        and "blue sapphire eyes" in facts
        and ops[-1][:2] == use[:2]
        and ops[-1][2:6] == [DOOR, "main", at, at]
        and use[2:4] == [at, True]
        and use[5] == spell(use[4], 4),
        "borrowed sample, prior or slot",
    )
    veil = n.get("veil") or (n.get("renewal") or {}).get("active") or p["log"]["veil"]
    require(
        veil["at"] <= at < veil["until"]
        and veil["to"] == G
        and veil["spell"] == "Invisibility",
        "expired cloak",
    )
    moves = l["completed"]
    observe = l["reach"]["discovery"]
    grid.consistent(board.span(m, HERE, PILE) == observe["feet"] <= 30, "out of reach")
    require(
        moves[0][0] == G
        and moves[0][2:7] == ["offer-passage", "exclusive", at, at + 6, B]
        and observe["actor"] == B
        and observe["finding"] == "loose"
        and observe["at"] == at + 6,
        "recognition before consent or access",
    )
    obvious = appearance == "obvious"
    proof = observe.get("proof")
    if proof or obvious:
        require(
            proof
            == {
                "sample": True,
                "description": True,
                "accessible": True,
                "sight": True,
                "hidden": False,
                "obvious": obvious,
                "located": False,
                "decision": "recognize" if obvious else "compare",
            },
            "unavailable evidence",
        )
    checked = [e for e in moves if e[2] == "inspect-hoard"]
    require(
        checked == ([] if obvious else [moves[1]])
        and (
            obvious
            or moves[1][:6]
            == [B, observe["id"], "inspect-hoard", "main", at + 6, at + 6]
        ),
        "free or double appraisal",
    )
    paid = int(not obvious)
    remaining = moves[1 + paid :]
    t = at + 6 + 6 * paid
    require(remaining[0][4] == t < veil["until"], "wrong opportunity")
    return t, remaining, veil["until"], use[5]


def quiet(m, seat, p, t, ops, until, slots):
    l = p["last"]
    require(
        not l["reach"]["alert"] and not l["alarm"] and l["places"][-2:] == HOME,
        "unresolved alert",
    )
    expected = [NODES[2], NODES[4], NODES[6], D, NODES[4], NODES[2], NODES[0]]
    require(
        [e[6] for e in ops[:7]] == expected
        and all(
            e[0] == G
            and e[4] == e[5] == t + 6 * (i > 3)
            and e[2:4] == (["take", "free"] if i == 3 else ["move", "movement"])
            for i, e in enumerate(ops[:7])
        )
        and ops[3][-1] == [[D, None, G, NODES[-1]]]
        and t + 6 < until,
        "fictitious pickup",
    )
    require(
        [a[1] for a in l["strides"]] == [op[1] for op in ops[:7] if op[2] == "move"],
        "unrecorded step",
    )
    for i, points in enumerate((site.WALK, site.WALK[::-1])):
        cost = carry = 0
        for a, b in pairwise(points):
            ft, carry = board.price(m, a, b, carry)
            cost += ft
        grid.consistent(
            cost == sum(x[3] for x in l["strides"] if x[0] == t + 6 * i) <= 30,
            "movement overspent",
        )
    for at, who, node, _, seen, creatures in l["observed"]:
        if at < t or who != G:
            continue
        enemy = creatures[0]
        grid.consistent(
            enemy[2] == site.range_to(m, EDGE, POS[node]), "wrong foot distance"
        )
        require(not seen and not any(a[4] for a in creatures), "observer ignored")
    back = ops[7]
    (charge,) = l["debit"]
    (jump,) = l["returnTrip"]
    hole(m, jump, HERE, [375, 470, 0])
    require(
        back[0] == B
        and back[2:8] == [DOOR, "main", t + 6, t + 6, "cove", G]
        and charge == [B, back[1], True, slots, spell(slots, 5 if seat == "Ref" else 4)]
        and l["spells"][2][1] == charge[-1],
        "unpaid return",
    )
    start = t + 12
    require(
        {e[0] for e in ops[8:12]} == {W, H, B, G}
        and start < p["night"]
        and all(
            e[2:7] == ["journey", "exclusive", start, start + 8400, "square"]
            for e in ops[8:12]
        )
        and [
            (e[0], e[6], e[-1])
            for e in ops
            if e[2] == "install" and e[4] >= start + 8400
        ]
        == [(H, A, [[A, H, None, "vane"]]), (G, D, [[D, G, None, "vane"]])],
        "missing road or installation",
    )


def check(k, q, r):
    m, _, seat, _, seed, route, appearance = k
    require(
        q["policy"]["retrieval"] == route
        and q["policy"].get("appearance", "compare") == appearance
        and q["world"]["situation"].get("appearance", "compare") == appearance,
        "different orders",
    )
    v = r["visit"]
    first = v.get("first", v)
    p = first["prior"]
    l = p["last"]
    require(
        p["seed"] == seed == q["world"]["seed"]
        and q["world"]["situation"]["ledge"] == EDGE,
        "unmatched setup",
    )
    t, ops, until, slots = entry(m, seat, p, appearance)
    cue = l["reach"]["alert"]
    if route == "hand":
        require(
            l["stage"] == "hand-contact"
            and l["trained"]
            and l["reach"]["hand"]["signals"][0]["sight"]
            and cue["trigger"] == "spell"
            and ops[0][0] == B
            and ops[0][2:4] == ["cast:Mage Hand", "main"]
            and ops[0][-1] == [[D, None, "sapphire-hand", "B13-hoard"]],
            "wrong spell",
        )
    else:
        require(
            not l["reach"]["hand"] and l["reach"]["discovery"].get("proof"),
            "route changed",
        )
        distances = [site.range_to(m, EDGE, pt) for pt in site.WALK[1:]]
        if min(distances) > 60:
            grid.consistent(
                min(distances) > 5 * site.dice(seed, "hoard"), "footfall audible"
            )
            require(
                l["stage"] == "installed" and not first["after"], "ambiguous return"
            )
            quiet(m, seat, p, t, ops, until, slots)
        else:
            sight = next(
                row for row in l["observed"] if row[0] == t and row[1] == G and row[4]
            )
            grid.consistent(
                sight[3] == site.WALK[1]
                and sight[5][0][2] == distances[0] == 60
                and l["strides"] == [[t, ops[0][1], NODES[1], 5, 0]],
                "changed first contact",
            )
            require(
                sight[5][0][3] in (["blindsight"], ["blindsight", "hearing"])
                and sight[5][0][4]
                and l["stage"] == "guide-contact"
                and cue["trigger"] == "guide"
                and l["places"][-1] == [D, "B13-hoard", None]
                and len(ops) == 1
                and ops[0][2] == "move",
                "free step after detection",
            )
    if cue:
        require(l["at"] == t == cue["at"] and first["after"], "turn lost after alarm")
        guard.resolve(m, seat, q, v)
        outcome = v["after"]
        end = outcome["end"]
        people = end["people"]
        gone = sum(x[3] for x in people)
        low = sum(not x[2] for x in people)
        bard = people[2][8]
        stage = outcome["stage"]
        require((stage == "installed") == (end["gems"] == HOME), "wrong delivery")
        elapsed = end["at"]
    else:
        gone = low = 0
        bard = l["spells"][2][1]
        stage = "installed"
        elapsed = l["at"]
    return {
        "firstAction": t,
        "finish": elapsed,
        "contact": int(bool(cue)),
        "stage": stage,
        "installed": int(stage == "installed"),
        "dead": gone,
        "down": low,
        "fourth": bard[3],
        "fifth": bard[4],
    }
