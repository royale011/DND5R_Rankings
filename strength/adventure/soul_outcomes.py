"""Follow the predeclared ritual branches into actual handoff. No new starts are created."""

from collections import Counter
from fractions import Fraction as F

from . import soul_compare as compare
from . import soul_finish as end
from . import soul_ritual as law
from .chain_catalog import require
from .handoff_audit import draw
from .soul_seats import C, W


def check(v, site, team):
    q = v["q"]
    variant = q["group"]
    trace = site[variant]
    t = trace["transfer"]
    require(
        v["atCall"] == trace["actors"]
        and v["when"] == t["when"]
        and v["tableAt"] == t["at"]
        and v["atTable"] == t["extra"]["resources"]
        and not v["rankEligible"]
        and q["detail"] == (end.patrol(q) | {"stock": end.gear.stock(q)}),
        "wrong continuity",
    )
    plan = q["test"]
    assisted = q["recovery"] == "higher"
    require(
        all(type(p) is bool for p in plan)
        and not any(plan[:-1])
        and len(plan) <= q["limit"] <= 4,
        "roll after success",
    )
    eligible = compare.prep(team, trace)
    solution = law.simulate(eligible, law.Rule(cap=4))
    events = v["outcome"]
    actions = v["additional"]
    starts = [x for x in events if x["kind"] == "table-start"]
    ends = [x for x in events if x["kind"] == "table-end"]
    require(
        len(starts) == len(ends) == len(plan) and len(plan) <= len(solution["actions"]),
        "wrong length",
    )
    balances = {actor: list(s) for actor, hp, s in v["atTable"]}
    mass = F(1)
    previous = t["at"]
    for i, (success, x, y) in enumerate(zip(plan, starts, ends, strict=True)):
        expected = solution["actions"][i]
        op = expected["operator"]
        helper, guide = expected["helper"], expected["guide"]
        require(
            op == y["actor"] == x["actor"]
            and x["n"] == y["n"] == i + 1
            and previous <= x["at"] == y["begin"]
            and x["at"] + 1200 == x["ends"] == y["at"]
            and x["before"] == y["before"] == balances[op]
            and balances[op][2] > 0,
            "ritual cost",
        )
        balances[op][2] -= 1
        require(
            x["after"] == y["after"] == balances[op]
            and [y["at"], op, "perform-restoration", "exclusive", C, 3, None]
            in actions,
            "unpaid time",
        )
        help_time = y["help"]["at"]
        require(
            y["help"]["id"] == helper
            and helper != op
            and help_time == y["at"] - 6
            and [help_time, helper, "assist-at-table", "main", op, None, None]
            in actions,
            "unearned advantage",
        )
        require(
            bool(guide) == bool(y["guide"])
            and (
                not guide
                or y["guide"]["id"] == guide == C
                and y["guide"]["at"] == help_time
                and [help_time, C, "guide-at-table", "main", op, None, None] in actions
            ),
            "false guidance",
        )
        require(
            y["mod"] == eligible[op].arc
            and y["success"] == success
            and y["bound"] == (not success)
            and y["d4"] == int(bool(guide))
            and y["faces"] == ([15, 15] if success else [1, 1])
            and success == (max(y["faces"]) + y["mod"] + y["d4"] >= 15)
            and y["hp"] == 1
            and y["hd"] == (0 if success else team[C].hd),
            "bad check",
        )
        mass *= expected["p"] if success else 1 - expected["p"]
        previous = y["at"]
    require(
        v["afterTable"]["bound"] == v["bound"] == (not any(plan))
        and v["afterTable"]["hd"] == (team[C].hd if v["bound"] else 0)
        and all(balances[i] == s for i, h, s in v["afterTable"]["actors"]),
        "restored resources",
    )
    for at, i, op, channel, target, n, item in actions:
        if op.startswith("cast-") and n:
            require(
                at >= previous and n >= 1 and balances[i][n - 1] > 0, "unpaid spell"
            )
            balances[i][n - 1] -= 1
    require(
        all(balances[i] == s for i, h, s in v["balance"])
        and not any(z[1] == C and z[2] == "return-gatehouse" for z in actions),
        "unverified exit",
    )
    need_keys = [r for r in actions if r[2] == "disrupt"]
    attempts = Counter()
    for entry, roll in zip(need_keys, v["rolls"], strict=True):
        at, i, g, mod, floor, faces, adv, total = roll
        attempts[g] += 1
        prefix = ["vault/transfer/v1", q["seed"], q["level"], g, attempts[g], "arcana"]
        covered = [
            r
            for r in actions
            if r[2] == "cast-dispel-magic" and r[4] == g and 0 <= at - r[0] <= 60
        ]
        require(
            entry[:5] == [at, i, "disrupt", "main", g]
            and mod == 9
            and i == W
            and adv == bool(covered)
            and all(r[5] == 3 or assisted for r in covered)
            and faces == [draw([*prefix, j], "little") for j in range(1 + int(adv))]
            and total == max(floor, *faces) + mod,
            "changed gate roll",
        )
    require(
        {r[2] for r in v["rolls"] if r[-1] >= 15} == set(v["halted"])
        and v["passed"] == bool(v["proof"]),
        "unverified disruption",
    )
    if v["passed"]:
        require(
            v["reusable"]
            and v["proof"]["custodian"] == "follow-lead"
            and v["proof"]["key"] == "rebel-key"
            and {
                x[1]
                for x in actions
                if x[2] == "cross-black" and x[4] == "g33" and x[0] <= v["proof"]["at"]
            }
            == {"follow-lead", "follow-partner"}
            and any(
                x[2] == "give" and x[4] == "follow-lead" and x[6] == "rebel-key"
                for x in actions
            ),
            "false handoff",
        )
    require(
        v["alert"]["book"] == 0
        and v["at"] < 14412
        and all(z["at"] >= previous for z in events if z["kind"] == "return-check"),
        "new occasion",
    )
    fallen = {
        (z["at"], z["actor"])
        for z in events
        if z["kind"] in ("fallen", "gate-casualty")
    }
    paid = [z[5] for z in actions if z[2].startswith("cast-") and z[5]]
    return {
        "level": q["level"],
        "seed": q["seed"],
        "branch": variant,
        "gate": "higher" if assisted else "third",
        "attempts": len(plan),
        "released": int(not v["bound"]),
        "weight": mass,
        "duration": v["at"] - v["when"],
        "full": int(len(v["halted"]) == 2 and v["passed"]),
        "delivered": int(v["passed"]),
        "gateAttempts": len(v["rolls"]),
        "failedChecks": sum(r[-1] < 15 for r in v["rolls"]),
        "patientHD": v["afterTable"]["hd"],
        "laterSpells": len(paid),
        "laterRanks": sum(paid),
        "gateBoosts": sum(r[2] == "cast-dispel-magic" for r in actions),
        "highBoosts": sum(r[2] == "cast-dispel-magic" and r[5] > 3 for r in actions),
        "falls": len(fallen),
        "deadAtStop": sum(r["dead"] for r in v["states"]),
        "lowSlots": balances[C][0],
        "fourthSlots": balances[C][3],
        "hp": sum(x["hp"] for x in v["states"]),
    }


def aggregate(rows):
    totals = []
    keys = sorted({(r["level"], r["seed"]) for r in rows})
    require(len(keys) == 4 and len(rows) == 96, "wrong number of calls")
    for gate in ("third", "higher"):
        for mode, branch, cap in (
            ("skip", "aid", 0),
            ("once", "aid", 1),
            ("twice", "aid", 2),
            ("all", "aid", 4),
            ("top", "rest", 1),
            ("aimed", "aimed", 1),
        ):
            values = Counter()
            for l, s in keys:
                n = min(cap, 3 + int(l == 10))
                selected = [
                    r
                    for r in rows
                    if r["level"] == l
                    and r["seed"] == s
                    and r["gate"] == gate
                    and r["branch"] == branch
                    and (
                        r["attempts"] == n if not r["released"] else r["attempts"] <= n
                    )
                ]
                require(
                    len(selected) == n + 1 and sum(x["weight"] for x in selected) == 1,
                    "repeated branch",
                )
                for r in selected:
                    for k in (
                        "attempts",
                        "released",
                        "delivered",
                        "full",
                        "gateAttempts",
                        "failedChecks",
                        "falls",
                        "deadAtStop",
                        "duration",
                        "laterSpells",
                        "laterRanks",
                        "gateBoosts",
                        "highBoosts",
                        "fourthSlots",
                    ):
                        values[k] += r["weight"] * r[k] / len(keys)
            totals.append(dict(gate=gate, policy=mode, starts=len(keys), **values))
    return totals
