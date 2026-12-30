"""Reconstruct the table decision from earlier turns, never from the ending."""

from collections import defaultdict

from . import draw_report as draws
from . import frontier_crown_report as crown
from . import frontier_follow_report as follow
from . import grid_policy as grid
from .field_profiles import require

W, C = "Wizard", "Cleric"
FOES = ("lich-west", "lich-east")


def decision(style, signals):
    s = signals
    if not s["distress"] or s["window"] == "clear":
        return "reserve"
    if s["window"] == "first" or (
        s["window"] == "unknown" and not s["failed"] and s["fallen"] < 2
    ):
        return "volunteer"
    danger = s["fallen"] >= 2 or s["injured"] and (s["strikes"] > 0 or s["warning"])
    if style == "cautious" and max(s["fallen"], s["strikes"]) < 2:
        return "reserve"
    if style == "bold" or danger:
        return "commit"
    return "reserve"


def camp(q, r):
    d = r["camp"]
    order = q["request"]
    party = r["begin"]["team"]
    before = {k: v.copy() for k, v in d["opening"]}
    require(list(before) == list(crown.PARTY) and before[W][8] == 1, "wrong preflight")
    element = (
        order["intel"]
        if order["verified"] and order["grave"] and order["night"] and order["accept"]
        else "none"
    )
    watch = order["ward"] and not q["control"]
    require(
        d["element"] == element
        and d["entry"] == 28806 * int(order["night"]) + 6 * int(order["ward"])
        and d["entry"] <= r["now"] <= d["entry"] + 144,
        "different clock",
    )
    expected = (
        [[p[0], 28806, "long-rest", True] for p in party] if order["night"] else []
    )
    require(d["recovery"] == expected, "missing rest")
    proofs = []
    rolls = [
        v
        for k, v in r["words"]
        if k == ["encounter", 0, "camp", 1, "other", "permanent-resistance", W, 0]
    ]
    if element != "none":
        require(
            len(rolls) == 1 and "Wish" in r["begin"]["prepared"][0],
            "no resistance grant",
        )
        x, y, z = rolls[0]
        roll = 1 + 100 * z // 2**32
        require(
            d["stress"]
            == {
                "at": 6,
                "strength": 3,
                "roll": roll,
                "lost": roll <= 33,
                "days": [1 + 4 * x // 2**32, 1 + 4 * y // 2**32],
            },
            "wrong risk",
        )
        proofs.append(
            {
                "id": W,
                "spell": "Wish",
                "rank": 9,
                "start": 0,
                "end": 6,
                "before": 1,
                "after": 0,
                "recipients": list(crown.PARTY),
            }
        )
        if d["stress"]["lost"]:
            require(
                not r["wishPayments"]
                and not any(
                    e["kind"] in ("wish-attempt", "rescue-decision")
                    for e in r["events"]
                ),
                "long rest restored a lost ability",
            )
    else:
        require(not rolls and d["stress"] is None, "unjustified strain")
    if watch:
        require(
            "Death Ward" in r["begin"]["prepared"][1] and before[C][3] > 0,
            "unavailable ward",
        )
        proofs.append(
            {
                "id": C,
                "spell": "Death Ward",
                "rank": 4,
                "start": 28806,
                "end": 28812,
                "before": before[C][3],
                "after": before[C][3] - 1,
                "recipients": [W],
            }
        )
        before[C][3] -= 1
    require(
        proofs == d["casts"] and all(before[p[0]] == p[7] for p in party),
        "wrong debit after camp",
    )
    spent = [e for e in r["events"] if e["kind"] == "ward-spent"]
    require(bool(d["ward"]) == watch and len(spent) <= int(watch), "duplicate ward")
    if watch:
        v = d["ward"]
        require(
            v["applied"] == d["entry"]
            and v["expires"] == d["entry"] + 28800
            and bool(spent) == bool(v["used"]),
            "missing ward use",
        )
        if spent:
            e = spent[0]
            require(
                e["id"] == W
                and e["loss"] >= e["hp"] > 0
                and e["left"] == 1
                and v["used"] == {"hp": e["hp"], "loss": e["loss"]}
                and v["applied"] <= e["at"] < v["expires"],
                "invalid lethal hit",
            )
    for e in r["events"]:
        if e["kind"] == "resistance":
            require(
                e["type"] == element
                and element != "none"
                and e["target"] in crown.PARTY
                and e["amount"] > 0
                and e["actual"] == e["amount"] // 2,
                "unearned resistance",
            )


def check_policy(q, r):
    options = q["request"]
    order = [row[2] for row in r["frames"][:7]]
    promise = (
        "Mass Heal" in r["begin"]["prepared"][1] and r["begin"]["team"][1][7][8] > 0
    )
    require(promise != q["control"], "unexpected volunteer")
    times = defaultdict(list)
    for e in r["events"]:
        times[e["round"], e["owner"]].append(e)
    tried = seen = forced = False
    hits = 0
    budget = set()
    valid_wishes = 0
    for j, f in enumerate(r["frames"]):
        at, turn, who = f[:3]
        require(
            at == r["camp"]["entry"] + (turn - 1) * 6 + (j % 7) * 6 // 7,
            "lost initiative step",
        )
        prior = (
            r["frames"][j - 1]
            if j
            else [
                0,
                0,
                None,
                [v[2:7] for v in r["begin"]["team"]],
                False,
                111,
                [315, 315],
            ]
        )
        rows = times.pop((turn, who), [])
        for e in rows:
            require(e["at"] == at, "wrong timestamp")
            kind = e["kind"]
            if (
                kind == "dragon-damage"
                and e["amount"] > e["tempSpent"]
                and e["hp"] > 0
                and prior[3][0][0] > 0
            ):
                hits += 1
            elif kind == "pledge-seen":
                require(
                    promise
                    and who == C
                    and e["id"] == W
                    and prior[3][0][0] > 0
                    and any(
                        z["kind"] == "main" and z["what"] == "Mass Heal" for z in rows
                    ),
                    "unseen pledge",
                )
                grid.consistent(e["feet"] <= 60, "out of sight")
                seen = True
            elif kind == "sentence":
                require(
                    options["execution"]
                    and who in FOES
                    and who not in budget
                    and not prior[4]
                    and prior[5] > 0
                    and turn > 1,
                    "unfunded order",
                )
                budget.add(who)
                grid.consistent(e["distance"] <= 60, "remote spell")
                if not e["interrupted"]:
                    require(
                        e["before"] == prior[5]
                        and (
                            e["after"] == 0
                            if e["before"] <= 100
                            else 0 <= e["after"] < e["before"]
                        ),
                        "wrong Power Word Kill result",
                    )
            elif kind == "rescue-decision":
                require(
                    who == W
                    and not prior[4]
                    and prior[5] > 0
                    and len(e["before"]) == 64,
                    "invalid anchor",
                )
                grid.consistent(e["feet"] <= 60, "out of sight rescue")
                fighters = [k for k, hp in zip(FOES, prior[6], strict=True) if hp > 0]
                require(e["visibleFoes"] == fighters, "lost witness")
                active = bool(promise and prior[3][1][0] > 0)
                require(e["helper"] == active, "unobserved helper")
                after = order[order.index(W) + 1 :] + order[: order.index(W)]
                timing = (
                    "clear"
                    if not fighters
                    else (
                        "absent"
                        if not active
                        else (
                            "unknown"
                            if not options["publicOrder"]
                            else (
                                "first"
                                if all(
                                    after.index(C) < after.index(m) for m in fighters
                                )
                                else "later"
                            )
                        )
                    )
                )
                signs = {
                    "distress": True,
                    "injured": prior[5] <= 111,
                    "strikes": min(3, hits),
                    "fallen": sum(m[0] == 0 for m in prior[3][1:]),
                    "warning": options["alarm"],
                    "promise": promise,
                    "failed": seen,
                    "window": timing,
                }
                require(
                    signs == e["signs"],
                    "knowledge mismatch " + str([signs, e["signs"]]),
                )
                rule = options["rule"]
                action = original = decision(options["style"], signs)
                if rule == "ordinary":
                    action = "ordinary"
                if rule == "immediate":
                    action = "commit"
                if rule == "keep":
                    action = "reserve"
                if rule == "once":
                    action = (
                        "volunteer" if active and not seen and not tried else "commit"
                    )
                fork = not forced and (
                    rule == "earlier"
                    and original != "commit"
                    or rule == "later"
                    and original == "commit"
                )
                if fork:
                    action = "reserve" if original == "commit" else "commit"
                forced |= fork
                tried = True
                require(
                    (original, action, fork) == (e["normal"], e["act"], e["fork"]),
                    "changed decision",
                )
                count = int(action == "commit")
                valid_wishes += count
                require(
                    sum(z["kind"] == "wish-attempt" for z in rows)
                    == sum(z["kind"] == "main" and z["what"] == "Wish" for z in rows)
                    == count,
                    "unpaid main action",
                )
                if action in ("volunteer", "reserve"):
                    require(
                        not any(
                            p[1:4] == [turn, W, W] and p[5] == 9 for p in r["paid"]
                        ),
                        "spent reserve",
                    )
    require(
        not times
        and valid_wishes == sum(e["kind"] == "wish-attempt" for e in r["events"]),
        "unbound decision",
    )


def inspect(mode, key, row):
    crown.inspect(mode, key, row)
    if key == ("coverage",):
        return
    q = row["request"]
    require(
        not any(
            len(k) == 5 and k[4] == "other" and k[0] != "entry" for k, _ in row["words"]
        ),
        "unidentified combat roll",
    )
    follow.cost(q, row)
    camp(q, row)
    check_policy(q, row)


def pair(actual, alt):
    # Compare everything already paid and observed through the same choice.
    forks = [i for i, e in enumerate(alt["events"]) if e.get("fork")]
    if not forks:
        require(actual == alt, "non-fork changed a result")
        return None
    (index,) = forks
    a = actual["events"][index]
    b = alt["events"][index]
    require(
        a["kind"] == b["kind"] == "rescue-decision"
        and a["act"] != b["act"]
        and a["before"] == b["before"]
        and actual["events"][:index] == alt["events"][:index]
        and a["signs"] == b["signs"],
        "different fork",
    )
    cut = next(j for j, f in enumerate(actual["frames"]) if f[1:3] == [a["round"], W])
    require(
        actual["frames"][:cut] == alt["frames"][:cut]
        and actual["begin"] == alt["begin"],
        "incompatible histories",
    )
    return index


def validate(scene, versions, hist, rows, pilot=False):
    from . import rescue_trials as trial

    index = {tuple(k): name for *k, name in versions}
    require(len(versions) == len(index) == 4, "wrong programme menu")
    pairs = {m: {} for m in grid.MODES}
    for q, x in zip(trial.schedule(scene, pilot), rows, strict=True):
        trial.build.earlier.crown.validate(q, x, index[trial.address(q)])
        r = x["observation"]
        draws.verify_words(q, "separate", r["words"])
        k = q["seed"], q["control"], q["policy"]
        require(k not in pairs[q["mode"]], "duplicate run")
        pairs[q["mode"]][k] = {**r, "request": q}
    return grid.choose(
        {m: {**p, ("coverage",): (hist[m], p)} for m, p in pairs.items()}, inspect
    )
