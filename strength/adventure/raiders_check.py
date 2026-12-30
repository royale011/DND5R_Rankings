"""Independently verify the sequence, paid attacks, turns and street consequences."""

import json
from collections import Counter, defaultdict

from . import aftermath_audit, triboar_proof
from . import slot_evidence as ev
from .chain_catalog import require

GUARDS = ("darathra", "darz", "urgala", "ghelryn")
NAMES = aftermath_audit.NAMES
RESIDENTS = tuple("civil-" + str(i) for i in range(1, 9))
GIANTS = ("ildmane", "okssort")


def initiative(x, variant):
    """Check die addresses, NPC/PC ties and actual first round, not just distinct totals."""
    table = x["unitRolls"]
    ranks = dict(x["ranks"])
    first_round = [
        r["seat"]
        for r in x["turnLedger"][-1]["turns"]
        if r["rd"] == 1 and r["phase"] == "turn"
    ]
    draws = next(v for k, v in x["words"] if k == ["round", 1, "-", 0, "other"])
    require(
        len(table) == len(draws) == 34 and len(ranks) == len(x["field"]) == 44,
        "lost participants",
    )
    actors = [item[0] for item in x["field"]]
    order = [who for who in actors if who not in GUARDS and not who.startswith("axe-")]
    require([r["id"] for r in table] == order and actors == list(ranks), "wrong seat")
    basis = {}
    for ix, who in enumerate(order):
        role = who.split("-")[0]
        mod = {
            "ildmane": -1,
            "okssort": -1,
            "orog": 1,
            "orc": 1,
            "magmin": 2,
            "civil": 0,
            "buster": 1,
        }[role]
        kind = "giants" if who in GIANTS else role
        if variant == "individual":
            kind = who
        elif variant == "units" and role in ("magmin", "civil"):
            kind += str(int(who.split("-")[1]) > (6 if role == "magmin" else 4))
        leader, face = basis.setdefault(kind, (who, 1 + 20 * draws[ix] // 2**32))
        row = table[ix]
        require(
            (row["source"], row["face"], row["mod"]) == (leader, face, mod)
            and ranks[who] == mod + face,
            "wrong group roll",
        )
    require(
        len(basis) == {"units": 8, "individual": 34, "type": 6}[variant],
        "changed initiative partition",
    )
    for i in range(1, 7):
        require(ranks["axe-" + str(i)] == ranks["orc-" + str(i)], "mount initiative")
    # The four special defenders act immediately after their own player.
    indices = [i for i, who in enumerate(actors, 16) if not who.startswith("axe-")]
    indices += list(range(4))

    def priority(i):
        tot = ranks[actors[max(0, i - 16) if i >= 16 else i]]
        return (-tot, 2 * i if i < 4 else 2 * (i - 16) + 1 if i < 20 else 32 + i)

    require(first_round == sorted(indices, key=priority), "wrong turn order")
    return [(leader, face) for leader, face in basis.values()]


def inspect_attacks(x, policy):
    aims = {}
    bymove = defaultdict(list)
    result = Counter()
    for legs, move in zip(x["travel"], x["geo"]["moves"], strict=True):
        seq, rd, seat, who, start, end, cost = legs
        require(
            [rd, seat, who, start, end] == move[:5] and cost == move[7],
            "different journey",
        )
        bymove[rd, seat, who].append((seq, move))
    activity = defaultdict(list)
    for turn in x["turnLedger"][-1]["turns"]:
        for actor, claim in turn["actions"]:
            activity[turn["rd"], turn["seat"], actor].append(claim)
    strikes = defaultdict(list)
    for seq, rd, seat, at, who, action, target, feet, hit, amount in x["attacks"]:
        if target in GUARDS:
            result["againstGuard"] += 1
        if target not in RESIDENTS:
            continue
        result["attacks"] += 1
        if action == "Opportunity Attack":
            require(
                feet <= 10 and (who in GIANTS or feet <= 5), "illegal opportunity hit"
            )
            result["oa"] += 1
        else:
            key = rd, seat, who
            require(activity[key] == ["printed-attack"], "unpaid blow")
            strikes[key].append((target, feet, seq, hit, amount))
            if policy != "chase":
                require(
                    who.startswith("orog-") and action == "Greataxe" and feet == 5,
                    "not a passing blow",
                )
    seen = set()
    examples = []
    for t in x["decisions"]:
        target = t["target"]
        key = t["rd"], t["seat"], t["id"]
        if t["kind"] == "aim":
            require(key not in aims, "another target in one turn")
            aims[key] = target
            if target in RESIDENTS or target == "buster":
                require(policy == "chase", "left assignment")
                result["civilTarget" if target in RESIDENTS else "horseTarget"] += 1
                result["pursuit"] += int(
                    target in RESIDENTS
                    and bool(
                        bymove.get(key)
                        or (t["riding"] and bymove.get((*key[:2], t["riding"])))
                    )
                )
            continue
        if t["kind"] == "down":
            require(
                policy == "pass"
                and key in seen
                and len(strikes[key]) == 1
                and strikes[key][0][3]
                and any(
                    k == t["id"]
                    and v == target
                    and hp == 0
                    and not dead
                    and r == t["rd"]
                    and z == t["seat"]
                    and seq < t["seq"]
                    for seq, r, z, _, v, k, _, hp, dead in x["ledger"]
                ),
                "not responding to actual fall",
            )
            result["stopped"] += 1
            continue
        require(
            t["kind"] == "pass"
            and policy in ("route", "pass")
            and key not in seen
            and t["id"].startswith("orog-")
            and t["aim"] == aims[key]
            and target in RESIDENTS,
            "wrong interruption",
        )
        seen.add(key)
        require(
            1 <= len(strikes[key]) <= 2
            and all(
                w == target and d == 5 and seq >= t["seq"]
                for w, d, seq, _, _ in strikes[key]
            )
            and max(abs(u - v) for u, v in zip(t["from"], t["to"])) == 5,
            "overreach",
        )
        n = t["pathIndex"]
        path = []
        if n:
            candidates = [m for seq, m in bymove[key] if seq >= t["seq"]]
            require(
                candidates
                and len(candidates[0][9]) >= n
                and candidates[0][9][n - 1] == t["from"],
                "off the announced route",
            )
            path = candidates[0][9]
        require(
            not any(
                o["action"] == "retreat-order-received"
                and o["to"] == t["id"]
                and o["seq"] < t["seq"]
                for o in x["notices"]
            ),
            "abandoned cover",
        )
        examples.append({**t, "path": path, "blows": strikes[key]})
    require(policy == "chase" or set(strikes) == seen, "unaccounted attack")
    result["inPassing"] = len(seen)
    return result, examples


def changed_legs(q, x, tag, original):
    """Check both prices and diagonal carry. A changed priority may not buy distance."""
    shifts = x.get("shifts", [])
    if not shifts and tag in ("pass/line", "pass/sweep"):
        require(
            x["tape"] == original["tape"] and x["end"] == original["end"],
            "tactics changed without a path",
        )
    if shifts:
        cut = shifts[0]["seq"]
        for k in ("ledger", "travel", "attacks"):
            require(
                [e for e in x[k] if e[0] < cut]
                == [e for e in original[k] if e[0] < cut],
                "different action before first reroute",
            )
    for item in shifts:
        before = item["original"]
        after = item["way"]
        require(
            item["aim"] not in (*RESIDENTS, "buster")
            and item["id"].startswith("orog-")
            and len(before) == len(after) >= 2
            and before[-1]["p"] == after[-1]["p"]
            and (
                item["after"] < item["before"]
                or tag == "pass/sweep"
                and not item["priorContact"]
                and item["contact"]
            ),
            "wrong endpoint or tie",
        )
        for path, measure in [(before, "before"), (after, "after")]:
            carry = item["prior"]
            at = item["start"]
            total = 0
            dx, dy = (l - r for l, r in zip(path[-1]["p"], at))
            deviation = 0
            for step in path:
                pos = step["p"]
                cost, carry = aftermath_audit.segment(q["mode"], at, pos, carry, 0)
                require(step["cost"] in (cost, cost * 2), "wrong step price")
                total += step["cost"]
                at = pos
                deviation += (
                    dx * (at[1] - item["start"][1]) - dy * (at[0] - item["start"][0])
                ) ** 2
            require(
                total == item["paid"]
                and carry == item["carry"]
                and deviation == item[measure],
                "changed price or path",
            )
        movements = [
            m
            for t, m in zip(x["travel"], x["geo"]["moves"], strict=True)
            if t[0] >= item["seq"]
            and (m[0], m[1], m[2]) == (item["rd"], item["seat"], item["id"])
        ]
        if movements:
            m = movements[0]
            if m[3] == item["start"]:
                require(
                    m[9] == [p["p"] for p in after][: len(m[9])]
                    or any(
                        v["action"] == "movement-budget-stop"
                        and v["id"] == item["id"]
                        and v["round"] == item["rd"]
                        for v in x["events"]
                    ),
                    "announced route lost",
                )
    return shifts


def prepare(q, x, tag, original, model):
    policy, arts, *opts = tag.split("/")
    require(
        x["begin"] == original["begin"] and x["initialHP"] == original["initialHP"],
        "switched resources",
    )
    draws = next(v for k, v in x["words"] if k == ["round", 1, "-", 0, "other"])
    require(
        draws
        == next(v for k, v in original["words"] if k == ["round", 1, "-", 0, "other"]),
        "different NPC randomness",
    )
    for key in ("round", "now", "prior", "end", "arriving"):
        require(key in x, "lost terminal information")
    if x["extended"]:
        require(
            x["prior"]["at"] == 144
            and all(not s[2] and (s[3] or s[4]) for s in x["prior"]["team"]),
            "not an abandoned observation",
        )
    shifts = changed_legs(q, x, tag, original)
    roster = initiative(x, opts[0] if opts else "units") if "unitRolls" in x else []
    value, details = inspect_attacks(x, policy)
    cast = triboar_proof.actions(q, x, arts, model)
    # Arrival may share an integer second with a later attack. Use the ordered events.
    for who, at, _, hp, dead in x["arriving"]:
        history = [t for t in x["exitLog"] if t["id"] == who]
        arrivals = [
            j for j, t in enumerate(history) if t["action"] == "civilian-arrived"
        ]
        require(len(arrivals) == int(at is not None), "missed arrival")
        if arrivals:
            place = history[arrivals[0]]
            require(
                at == place["at"]
                and place["alive"]
                and place["point"][1] + 2.5 <= -240,
                "not alive on arrival",
            )
            value["postDeath"] += int(dead)
            value["postInjury"] += int(
                any(
                    t["action"] == "damage" and t["amount"]
                    for t in history[arrivals[0] + 1 :]
                )
            )
        value["beforeDeath"] += int(at is None and dead)
    high = [o for o in x["budget"]["offers"] if o["minimum"]]
    for offer in high:
        require(
            arts == "both"
            and offer["giant"]
            and offer["top"] == offer["minimum"] == offer["rank"] == 3
            and offer["slots"][2] > 0
            and len(offer["darts"]) == 5
            and all(2 <= n <= 5 for n in offer["darts"]),
            "illegal high missiles",
        )
    if arts in ("fire", "team", "focus", "both"):
        first = (
            next((t for t in x["budget"]["offers"] if t["minimum"]), None)
            if arts == "both"
            else cast
        )
        if first:
            start = next(
                o for o in original["budget"]["offers"] if o["at"] == first["at"]
            )
            require(
                start["slots"] == (first["slots"] if arts == "both" else first["prior"])
                and start["free"],
                "not same cast opportunity",
            )

            def prefix(w):
                return [
                    t for t in w["turnLedger"][-1]["turns"] if t["at"] < first["at"]
                ]

            require(prefix(x) == prefix(original), "changed an earlier turn")
        else:
            require(
                x["tape"] == original["tape"] and x["end"] == original["end"],
                "unexplained change",
            )
    if arts == "south":
        require(x["prefix"] == original["prefix"], "flight changed before arrival")
    treatment = [
        m
        for m in x["events"]
        if m["action"] in ("Cure Wounds", "Healing Word")
        and m.get("target") in RESIDENTS
    ]
    assisted = {m["target"] for m in treatment}
    reached = {m for m, t, _, _, _ in x["arriving"] if t is not None}
    player_turn = min(
        t["ord"]
        for t in x["turnLedger"][-1]["turns"]
        if t["rd"] == 1 and 0 <= t["seat"] < 4 and t["phase"] == "turn"
    )
    first = {
        t["seat"]: t["ord"]
        for t in x["turnLedger"][-1]["turns"]
        if t["rd"] == 1 and t["phase"] == "turn"
    }
    hit_early = {
        who
        for _, rd, seat, _, who, _, amount, _, _ in x["ledger"]
        if who in RESIDENTS and rd == 1 and first[seat] < player_turn and amount
    }
    state, results = ev.outcome(q, x)
    require(
        value["beforeDeath"] + value["postDeath"] == results["residentDeaths"],
        "wrong casualty cohort",
    )
    require(sum(int(t[0] in GUARDS) for t in x["field"]) == 4, "missing defenders")
    notices = x["notices"]
    orders = {o["to"] for o in notices if o["action"] == "retreat-order-received"}
    for o in notices:
        if o["action"] == "retreat-order-received":
            require(
                o["from"] in GIANTS and o["range"] <= 240 and o["to"] not in GIANTS,
                "impossible retreat order",
            )
    first_order = {}
    for event in notices:
        if event["action"] == "retreat-order-received" and event["to"].startswith(
            ("magmin-", "orog-", "orc-")
        ):
            first_order.setdefault(
                event["to"],
                [
                    event["at"],
                    event["round"],
                    event["turn"],
                    event["from"],
                    event["range"],
                ],
            )
    guards = [
        "D" if dead else "H" if hp else "S" if stable else "?"
        for id, hp, dead, departed, pt, rider, burn, stable in x["field"]
        if id in GUARDS
    ]
    facts = {
        # Missing information can raise the ceiling only. Do not reverse a delivered message.
        "arrivalOpen": sum(
            t is None and not dead and not x["finished"]
            for _, t, _, _, dead in x["arriving"]
        ),
        "messageOpen": int(not results["message"] and not x["finished"]),
        "arrivalNorth": sum(t[1] is not None for t in x["arriving"][:4]),
        "allArrive": int(results["arrived"] == 8),
        "residentOpen": 8 - results["residentAlive"] - results["residentDeaths"],
        "guardDead": guards.count("D"),
        "guardStanding": guards.count("H"),
        "guardStable": guards.count("S"),
        "guardOpen": guards.count("?"),
        "out": int(all(t[3] for t in x["end"])),
        "signal": len(orders),
        "remaining": int(bool(x["alive"])),
        "missed": sum(
            name not in orders and name.startswith(("orog-", "orc-", "magmin-"))
            for name in x["alive"]
        ),
        "extended": int(x["extended"] and x["now"] > 144),
        "limit": int(x["round"] >= 80),
        "cast": int(bool(cast)),
        "upcasts": len(high),
        "relicOpen": 1 - results["kept"] - results["escaped"],
        "earlyHurt": len(hit_early),
        "heals": len(treatment),
        "helped": len(assisted),
        "reachedAfterHelp": len(assisted & reached),
        "atLimitClear": int(x["round"] >= 80 and not x["alive"]),
        "clearStable": sum(
            not x["alive"] and v[4] and not v[3] and loc[-1] != "south-safe"
            for v, loc in zip(x["end"], x["loc"], strict=True)
        ),
        "rescuerDown": int(bool(assisted) and x["end"][1][3]),
        "changedLegs": len(shifts),
        "routesChanged": int(bool(shifts)),
        "moreContacts": sum(m["contact"] and not m["priorContact"] for m in shifts),
        "lessContacts": sum(m["priorContact"] and not m["contact"] for m in shifts),
        "laterHits": sum(z[3] > 144 for z in x["attacks"]),
    }
    require(facts["relicOpen"] >= 0 and facts["residentOpen"] >= 0, "negative balance")
    return (
        {
            **results,
            **ev.life(state, 1),
            **facts,
            **{
                c: value[c]
                for c in (
                    "attacks",
                    "oa",
                    "inPassing",
                    "stopped",
                    "civilTarget",
                    "horseTarget",
                    "pursuit",
                    "postDeath",
                    "postInjury",
                    "beforeDeath",
                    "againstGuard",
                )
            },
        },
        {
            "partyStatus": state,
            "guardStatus": "".join(guards),
            "reason": " | ".join(x["gap"]),
            "at": x["now"],
            "standing": ",".join(x["alive"]),
            "actionStamp": x["tape"],
            "turnOrder": json.dumps(roster, separators=(",", ":")),
            "reports": json.dumps(
                first_order,
                sort_keys=True,
                separators=(",", ":"),
            ),
            "legs": json.dumps(shifts, sort_keys=True, separators=(",", ":")),
            "example": json.dumps(details, sort_keys=True, separators=(",", ":")),
        },
    )
