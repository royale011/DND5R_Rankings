"""Independent checks of item, spell, save, turn and information receipts."""

from collections import Counter
from functools import lru_cache

from .chain_catalog import require
from .cordon_grants import roll
from .validation import digest

ORDER = ("Wizard", "Bard", "Paladin", "Rogue")
FULL = ([4, 3, 3, 3, 3, 2, 2, 1, 1], [4, 3, 3, 3, 3, 2, 2, 1, 1], [4, 3, 3, 3, 2], [])
CASTS = {
    "Wizard": {"Magic Missile", "Disintegrate", "Fire Bolt", "Hypnotic Pattern"},
    "Bard": {"Hypnotic Pattern", "Faerie Fire", "Polymorph", "Foresight"},
    "Paladin": {"Banishment"},
    "Rogue": set(),
}


@lru_cache(maxsize=120000)
def die(seed, sides, *key):
    return roll(seed, sides, *key)


def addressed(seed, stream, label):
    actions = {}
    for key, rolls in stream:
        counter = Counter()
        require(tuple(key) not in actions, "duplicated action")
        for faces, d in rolls:
            require(d == die(seed, faces, label, *key, faces, counter[faces]), "addressed roll changed")
            counter[faces] += 1
        actions[tuple(key)] = rolls
    return actions


def charges(x):
    q = x["q"]
    slots = {k: list(v) for k, v in zip(ORDER, FULL, strict=True)}
    rod = q.get("rodCharges", 2)
    uses = q.get("chimeUses", 1)
    log = []
    paid = Counter()
    for who, t, tag, rank, name, charge in x["pay"]:
        if tag in ("cast", "forecast"):
            require(name in CASTS[who] and bool(rank) == (name != "Fire Bolt"), "unplanned caster")
            if rank:
                slots[who][rank - 1] -= 1
            paid[name, rank, t + (60 if tag == "forecast" else 1)] += 1
        elif tag == "dismantle":
            if who == "Paladin":
                log.append([t, who, "rod-charge", 0, rod, rod - 1])
                rod -= 1
            else:
                require(who == ("Bard" if q.get("share") else "Wizard"), "payer not available")
                level = next(i for i in (7, 8, 9) if slots[who][i - 1])
                before = slots[who][level - 1]
                slots[who][level - 1] -= 1
                log.append([t, who, "eligible-slot", level, before, before - 1])
        else:
            require(
                tag == "chime" and who == "Rogue" and charge == uses == 1 and x["ch"]["at"] == t,
                "chime not held or recharged without dawn",
            )
            uses = 0
            log.append([t, who, "chime-use", 0, 1, 0])
    # The prelude takes one actual short rest after the first cleared
    # plane. If that was the crown, only the Wizard's third-level Patterns
    # can have been recovered (at most 3x3 of the ten levels).
    if log and q["order"][0] == 2:
        casts = sum(
            tag == "cast" and id_ == "Wizard" and n == "Hypnotic Pattern" and at < log[0][0]
            for id_, at, tag, _, n, _ in x["pay"]
        )
        require(casts <= 3, "recovery beyond allowance")
        slots["Wizard"][2] += casts
    require(
        [a[2] for a in x["occupants"]] == list(slots.values())
        and all(v >= 0 for a in slots.values() for v in a)
        and x["uses"] == uses
        and x["rod"] == rod >= 0,
        "lost expense",
    )
    require("expenses" not in x or log == x["expenses"], "wrong column of spending")
    require(not x["entered"] or sum(s[2] != "chime-use" for s in log) == 3, "incomplete approach")
    require(not x["won"] or (x["done"] == 1 and x["entered"] and x["uses"] == 0), "unearned chapter")
    return paid


def verify_turns(x):
    q = x["q"]
    tape = addressed(q["seed"], x.get("rolls", []), "ritual-turn")
    last = Counter()
    seen = set()
    for kind, id_, rd, turn, n in x.get("rx", []):
        last[rd] += 1
        require(n == last[rd] <= 3 and (rd, turn) not in seen and turn == id_, "reaction budget")
        seen.add((rd, turn))
    require(
        "rx" not in x or x["counter"] == sum(v[0] == "dread-counterspell" for v in x["rx"]),
        "wrong counter count",
    )
    used = 0
    shape = False
    paid = charges(x)
    knockout = x.get("sleep")
    if knockout:
        require(
            knockout["id"] == knockout["turn"] == "Paladin"
            and knockout["amount"] >= knockout["before"] > 0
            and knockout["hp"] == 1
            and all(t <= knockout["at"] for t, *_ in x["harms"])
            and all(rd <= knockout["round"] for _, _, rd, _, _ in x["rx"])
            and x["at"] - knockout["at"] < 3600,
            "no reaction or attack after losing consciousness",
        )
    if x.get("watched"):
        require(
            x["watched"]["until"] > x["at"] and paid["Foresight", 9, x["watched"]["at"]] == 1,
            "free Foresight",
        )
    if x["entered"] and q.get("forecast"):
        require(x.get("watched"), "no forecast")
    for item in x.get("ops", []):
        id_, name, rank, rd = (item[k] for k in ("id", "name", "rank", "round"))
        require(
            item["turn"] == id_
            and name in CASTS[id_]
            and item["prior"] == 5 - used > 0
            and item["dc"] == 19
            and paid[name, rank, item["at"]] == 1,
            "unpaid pressure",
        )
        if knockout:
            require(
                item["at"] > knockout["at"]
                and not item["denied"]
                and item["beforeHp"] == 1
                and name in ("Disintegrate", "Polymorph"),
                "attack order",
            )
        else:
            require(
                [
                    "dread-counterspell",
                    id_,
                    rd,
                    id_,
                    next((z[4] for z in x["rx"] if z[2:4] == [rd, id_]), None),
                ]
                in x["rx"],
                "missing response",
            )
            rolls = tape[rd, "counter", id_, 0]
            blocked = rank <= 4 or rolls[0][1] + 6 >= 10 + rank
            require(blocked == item["denied"], "counterspell failed")
        if item["denied"]:
            require(item["left"] == item["prior"] and "die" not in item, "save after counter")
            continue
        ability, mod = {
            "Banishment": ("cha", 3),
            "Disintegrate": ("dex", 3),
            "Polymorph": ("wis", 15),
            "Faerie Fire": ("dex", 3),
        }[name]
        require(item["stat"] == ability and item["bonus"] == mod, "wrong save")
        blind = knockout and ability == "dex"
        face = None if blind else tape[rd, "save", id_, name, 0][0][1]
        require(item["die"] == face and item["failed"] == (face is None or face + mod < 19), "save failure")
        budget = 5 - used == 1
        risk = (
            name == "Disintegrate"
            and budget
            and (
                q["defense"] == "hold"
                and item["beforeHp"] > 40 + 6 * (10 + 3 * (rank - 6))
                or q.get("decline", False)
                and "limit" not in q
            )
        )
        shape = bool(name == "Polymorph" and item["failed"] and budget and q.get("decline", False))
        decline = bool(risk or shape)
        spend = item["failed"] and not decline
        require(item["tolerate"] == decline and item["spend"] == spend, "wrong resistance policy")
        used += int(spend)
        require(item["left"] == 5 - used, "resistance drift")
        if item["failed"] and risk:
            damage = tape[rd, "ray", id_, 0]
            require(
                len(damage) == 10 + (rank - 6) * 3
                and item["damage"] == 40 + sum(v for _, v in damage)
                and item["afterHp"] == max(0, item["beforeHp"] - item["damage"]),
                "lost ray",
            )
        else:
            require(item["afterHp"] == item["beforeHp"], "free damage")
        if shape:
            require(item["temp"] == 1 and item["form"] == "Frog" and item["left"] == 1, "unproved form")
    return used, shape


def vecna(x, rule):
    require(x["rankEligible"] is False, "not a rating")
    used, shape = verify_turns(x)
    left = 0 if shape else 5 - used
    e = x["ch"]
    if not e:
        require(not x["won"] and x["remaining"] == left, "uncharged result")
        return
    require(
        e["policy"] == rule
        and x["entered"]
        and e["id"] == "Rogue"
        and e["before"] == left
        and e["hp"] == x["alive"] > 0
        and e["automaticFailure"] == (e["hp"] <= 50),
        "early banishment",
    )
    if e["automaticFailure"]:
        require(e["face"] is None and e["total"] is None, "rolled an automatic failure")
        win = rule == "chapter" or left == 0
        expect = "ritual-ended" if win else "legendary-resistance"
    else:
        require(1 <= e["face"] <= 20 and e["face"] + 3 == e["total"] and e["dc"] == 20, "early saving throw")
        expect = "saved" if e["total"] >= 20 else "legendary-resistance" if left else "temporary-exile"
    require(
        e["outcome"] == expect
        and x["won"] == (expect == "ritual-ended")
        and e["spend"] == (expect == "legendary-resistance")
        and e["legendaryRemaining"] == x["remaining"] == left - int(e["spend"]),
        "wrong application",
    )
    if shape:
        require(e["suspended"] == 1 and e["changed"] and e["hp"] == 1, "bad transformed target")
    if x.get("sleep"):
        require(
            e["hp"] == 1 and e["at"] > x["sleep"]["at"] and e["at"] - x["sleep"]["at"] < 3600,
            "outside the observed knockout",
        )


def partner(a, b, proof):
    require(
        all(
            a.get(k) == b.get(k)
            for k in (
                "q",
                "entered",
                "at",
                "prior",
                "hits",
                "pay",
                "ops",
                "uses",
                "alive",
            )
        ),
        "adjudication altered preceding acts",
    )
    if a["won"] == b["won"]:
        require(
            proof is None and a["occupants"] == b["occupants"] and a.get("rolls") == b.get("rolls"),
            "unpaired actions",
        )
    else:
        # At the same timestamp the resisting branch can enter another
        # turn. Its consequences must exactly match the paid-state replay.
        require(
            proof is not None
            and proof["at"] == a["at"]
            and proof["prior"] == a["prior"]
            and proof["players"] == digest(b["occupants"])
            and proof["later"] == digest(a["occupants"])
            and proof["changed"] == (b["occupants"] != a["occupants"])
            and len(proof["tx"]) == 64,
            "lost chime snapshot",
        )
        require(
            proof["next"] in ([], [a["at"]]) and all(t == a["at"] for t, _, _ in proof["tail"]),
            "more than the next turn",
        )
        if "rolls" in a:
            require(a["rolls"][: len(b["rolls"])] == b["rolls"], "shift before activation")
    require(
        a["won"] <= b["won"]
        and (
            a["won"] == b["won"]
            or (a["ch"]["automaticFailure"] and a["ch"]["spend"] and not b["ch"]["spend"])
        ),
        "unrelated result",
    )


def kas(x):
    require(x["rankEligible"] is False and x["gap"] == "ridge-skirmish-and-guards", "lost missing battle")
    rolls = addressed(x["seed"], x["rolls"], "reseal-turn")
    available = {a[0]: a[4].copy() for a in x["opening"]}
    for _, id_, spell, n in x["magic"]:
        if n:
            available[id_][n - 1] -= 1
    require(
        all(available[id_] == slots and all(n >= 0 for n in slots) for id_, _, _, _, slots, _ in x["end"]),
        "changed prior balances",
    )
    require(len(x["shot"]) == sum(v[2] is None for v in x["magic"]) == 1 - x["uses"] <= 1, "no item receipt")
    n = 3
    for a in x["charges"]:
        caster = a["id"]
        require(
            any(
                j == caster and t == a["at"] and spell == a["name"] and rank == a["rank"]
                for t, j, spell, rank in x["magic"]
            ),
            "unpaid trial",
        )
        mod = 5 if a["name"] == "Disintegrate" else 11
        require(
            a["prior"] == n
            and a["totalDC"] == 19
            and mod == a["mod"]
            and a["fail"] == (a["d"] + mod < 19)
            and any(
                tag[1:4] == ("pressure", caster, a["name"]) and v == [[20, a["d"]]]
                for tag, v in rolls.items()
            ),
            "wrong exposure",
        )
        refuse = (
            x["policy"] == "hold"
            and caster == "Wizard"
            and n == 1
            and a["hp"] > 40 + 6 * (10 + 3 * (a["rank"] - 6))
        )
        require(a["risk"] == refuse, "wrong budget")
        n -= int(a["fail"] and not refuse)
        require(n == a["after"] >= 0, "negative uses")
    if x["shot"]:
        q = x["shot"][0]
        require(
            q["id"] == x["owner"]
            and q["prior"] == n
            and q["pass"] == (n == 0)
            and q["automatic"]
            and any(
                id_ == q["id"]
                and hp == q["hp"]
                and 0 < hp <= 50
                and distance == q["range"] <= 30
                and t == q["at"]
                and pc > 0
                for id_, t, hp, distance, pc in x["chances"]
            ),
            "unavailable item turn",
        )
        n -= int(n > 0)
        require(n == q["after"] and q["pass"] == x["learned"], "missing link")
    require(
        n == x["remaining"]
        and x["disclosed"] == (x["learned"] or x["informed"])
        and not (x["learned"] and x["informed"]),
        "double secret",
    )
