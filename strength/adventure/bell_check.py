"""Independent checks of information, hands, movement, dice and final payment."""

from collections import Counter

from . import chime_audit as old
from .chain_catalog import require
from .cordon_grants import roll
from .ritual_sides import ROSTER


def appraisal(e, mode, plan, heard, hand, spent, travel, visible, items):
    people = e["positions"]
    require(
        {p["id"] for p in people} == visible and len(people) == len(visible), "cannot aim through crystal"
    )
    require((hand, spent, travel) == (e["hand"], e["spent"], e["travel"]), "different decision budget")
    for p in people:
        require(
            p["feet"] == max(5, abs(e["x"] - p["at"]))
            and all(p[k] == (items[k] == p["id"]) for k in ("rod", "chime")),
            "concealed equipment or distance",
        )
    bell = next((p for p in people if p["chime"] and mode in ("chime", "both")), None)
    rod = next((p for p in people if p["rod"] and (mode == "both" or p["id"] in heard)), None)
    backups = sorted(p["id"] for p in people if bell and p != bell and abs(p["at"] - bell["at"]) <= 35)
    pinned = any(p["feet"] <= 5 for p in people)
    reach = 5 if pinned else 5 + travel
    can = bool(bell and bell["feet"] <= reach)
    possible = (
        can
        and not spent
        and (hand == "empty" or plan in ("release", "secure"))
        and plan not in ("wait", "guard", "focus")
    )
    legal = rod and rod["feet"] <= (120 if e["part"] == "fate" else reach)
    switch = bool(
        backups
        and legal
        and (plan in ("relay", "focus") or (plan in ("switch", "cautious", "secure") and not possible))
    )
    require(
        [e[k] for k in ("bell", "rod", "backup", "access", "canTake", "shift")]
        == [bell and bell["id"], rod and rod["id"], backups, can, possible, switch],
        "unearned prediction",
    )


def aim(seed, mode, step, e, seen, last):
    limit = (
        120
        if step["part"] == "fate"
        else 5
        if any(p["feet"] <= 5 for p in step["positions"])
        else 5 + step["travel"]
    )
    require(
        e["round"] == step["round"]
        and e["part"] == step["part"]
        and e["last"] == last
        and e["limit"] == limit,
        "unpaired decision",
    )
    ranks = {}
    for p in step["positions"]:
        who = p["id"]
        if p["feet"] > limit:
            continue
        signals = seen.get(who, set())
        rank = (
            0
            if p["chime"] and mode in ("chime", "both")
            else (
                (-1 if step["shift"] else 1)
                if p["rod"] and (mode == "both" or "impact" in signals)
                else 2
                if "harm" in signals
                else 3
            )
        )
        ranks[who] = [rank, p["feet"], int(not signals and rank == 3), int(who != last)]
    require(ranks == {r["id"]: r["rank"] for r in e["choices"]}, "different targeting priority")
    winners = sorted(i for i in ranks if ranks[i] == min(ranks.values()))
    d = (
        roll(seed, len(winners), "target-tie", "4E", 20, "R3", "Vecna", step["round"], step["part"])
        if len(winners) > 1
        else None
    )
    require(
        e["die"] == d
        and winners == e["candidates"]
        and e["target"] == (winners[(d or 1) - 1] if winners else None),
        "unproved tie",
    )
    return e["target"]


def ledger(x, arm, rule):
    q = x["q"]
    require(not x["rankEligible"] and x["entered"] and q["tableMode"] == "blind", "wrong scope")
    slots = {i: [] if i == arm else list(s) for i, s in zip(ROSTER, old.FULL, strict=True)}
    payments = 0
    charges = 2
    used = 0
    cast = Counter()
    for who, t, k, n, name, fee in x["pay"]:
        if k == "dismantle":
            if who == "Paladin":
                charges -= 1
            else:
                require(who == ("Wizard" if arm != "Wizard" else "Bard"), "unexpected payer")
                slots[who][6] -= 1
            if not payments and q["order"][0] == 2 and arm == "Bard":
                slots["Wizard"][2] = 3
            payments += 1
        elif k == "chime":
            require(fee == 1 and (who, t) == (x["ch"]["id"], x["ch"]["at"]), "unpaid activation")
            used += 1
        else:
            require(
                k in ("forecast", "cast")
                and who != arm
                and (name in old.CASTS[who] or name == "Foresight" and who == "Wizard"),
                "borrowed spell",
            )
            if n:
                slots[who][n - 1] -= 1
            cast[who, t + (60 if k == "forecast" else 1), name] += 1
            if k == "forecast":
                require(n == 9 and name == "Foresight" and x["watched"]["caster"] == who, "borrowed buff")
    require(
        payments == 3
        and sorted(e["plane"] for e in x["front"] if e["kind"] == "unreality-ejected") == [1, 2, 3]
        and used == int(bool(x["ch"])) == 1 - x["uses"]
        and x["rod"] == charges == 0
        and list(slots.values()) == [v[2] for v in x["occupants"]]
        and all(n >= 0 for s in slots.values() for n in s),
        "different expenditure",
    )
    require(bool(x["watched"]) == q.get("forecast", False), "unannounced spell")
    left = 5
    for op in x["ops"]:
        require(
            op["prior"] == left and cast[op["id"], op["at"], op["name"]] == 1 and op["id"] == op["turn"],
            "free pressure",
        )
        left -= int(op.get("spend", False))
        require(op["left"] == left >= 0, "changed reserve")
    e = x["ch"]
    if e:
        require(
            e["hp"] > 0
            and e["policy"] == rule
            and e["before"] == left
            and e["automaticFailure"] == (e["hp"] <= 50),
            "wrong chime",
        )
    require(
        x["won"] == bool(e and e["hp"] <= 50 and (rule == "chapter" or left == 0))
        and (not x["won"] or x["done"] == 1)
        and x["remaining"] == left - int(bool(e and e["spend"])),
        "wrong resolution",
    )
    old.addressed(q["seed"], x["rolls"], "ritual-turn")


def audit(x, arm, rule="chapter"):
    ledger(x, arm, rule)
    q = x["q"]
    mode = q["attention"]
    plan = q["strategy"]
    living = {i for i, (hp, dead) in zip(ROSTER, x["risk"]["from"], strict=True) if hp > 0 and not dead}
    central = set()
    seen = {}
    hit = set()
    items = {"rod": "Paladin", "chime": "Rogue"}
    ground = {}
    hands = set()
    c = Counter()
    hand = "empty" if plan in ("ready", "cautious") else "dagger"
    spent = False
    last = None
    pending = False
    used = False
    travel = 0
    rd = -1
    position = None
    step = None
    first = None
    knocked = False
    attack_count = Counter()
    for i, e in enumerate(x["defense"]):
        k = e["kind"]
        e["at"]
        if k == "A2-ruby-used":
            central.add(e["id"])
        if k in ("injury", "death-save"):
            if e["hp"]:
                living.add(e["id"])
            else:
                living.discard(e["id"])
        if k == "witness":
            who = e["id"]
            cue = e["cue"]
            require(who in central & living, "unseen cue")
            seen.setdefault(who, set()).add(cue)
            if cue == "impact":
                hit.add(who)
        if k == "rebuke-resolution":
            position = e["to"]
        if k == "knocked-out":
            knocked = True
        if k == "defender-start":
            require(
                not knocked and e["round"] > rd and e["hand"] == hand and not pending and seen,
                "unearned turn",
            )
            if position is not None:
                require(position == e["x"], "changed position")
            rd = e["round"]
            travel = 30
            last = None
            used = spent = False
            position = e["x"]
        if k == "appraise":
            require(
                not used and not knocked and e["round"] == rd and step is None and position == e["x"],
                "cannot act",
            )
            appraisal(e, mode, plan, hit, hand, spent, travel, central & living, items)
            step = e
            c["shift"] += e["shift"]
            c["backup"] += bool(e["backup"])
        if k == "aim":
            require(step is not None, "no evidence")
            last = aim(q["seed"], mode, step, e, seen, last)
            step = None
            if first is None:
                first = last
        if k == "vecna-move":
            require(position == e["from"], "movement origin")
            position = e["to"]
            travel -= abs(position - e["from"])
            require(travel == e["travel"] >= 0, "renewed movement")
        if k == "access-window":
            require(
                mode in ("chime", "both")
                and items["chime"] != "Vecna"
                and not knocked
                and (hand, spent, position, travel) == (e["hand"], e["spent"], e["x"], e["travel"]),
                "no warning or wrong hand",
            )
            if items["chime"] is not None:
                require(items["chime"] not in living, "seized a held item")
            require(
                abs(position - e["ground"]) == e["gap"]
                and e["reachable"] == (e["gap"] <= 5 or not e["pinned"] and e["gap"] <= 5 + travel),
                "wrong approach",
            )
            expect = (
                "leave"
                if plan in ("focus", "wait") or not e["reachable"]
                else "cover"
                if plan == "guard" or spent
                else (
                    "pick"
                    if hand == "empty"
                    else "release-pick"
                    if plan in ("release", "secure")
                    else "utilize"
                    if e["before"]
                    else "stow"
                )
            )
            require(e["plan"] == expect, "wrong interaction choice")
            c["opening"] += int(e["before"] and e["gap"] <= 30)
            window = e
        if k == "draw-dagger":
            require(hand == "empty" and not used and not spent, "occupied hand")
            hand = "dagger"
            spent = True
        if k == "object-budget":
            key = e["plan"]
            require(
                not spent
                and not used
                and e["prior"] == hand
                and e["x"] == position
                and abs(e["ground"] - position) <= 5
                and (e["at"], key, e["ground"]) == (window["at"], window["plan"], window["ground"]),
                "payment out of reach",
            )
            spent = True
            used = key == "utilize"
            pending = key != "stow"
            hand = "chime" if pending else "empty"
            require(
                hand == e["hand"] and used == e["used"] and (not used or e["before"]), "double interaction"
            )
            c[key] += 1
        if k in ("afterthought", "rotten-fate"):
            attack_count[rd, k] += 1
            require(last == e["target"] and not used and not knocked, "target no longer legal")
            if k == "afterthought":
                require(
                    hand == "dagger" and attack_count[rd, k] <= (2 if q["npcPolicy"] == "rotten-fate" else 1),
                    "occupied dagger hand",
                )
                c["blades"] += 1
            else:
                require(attack_count[rd, k] == 1 and q["npcPolicy"] == "rotten-fate", "two casts")
        if k == "dropped-item":
            item = e["item"]
            require(items[item] == e["id"] and e["id"] not in living, "invalid drop")
            items[item] = None
            ground[item] = e
        if k == "enemy-took":
            require(
                pending
                and hand == "chime"
                and items["chime"] is None
                and e["round"] == rd
                and e["depth"] == position
                and e["ground"] == ground["chime"]["depth"]
                and ground["chime"]["room"] == "center"
                and abs(position - e["ground"]) <= 5,
                "invalid capture",
            )
            items["chime"] = "Vecna"
            ground.pop("chime")
            pending = False
            c["take"] += 1
        if k == "enemy-dropped":
            require(
                items["chime"] == "Vecna"
                and hand == "chime"
                and (knocked or x["alive"] == 0)
                and e["depth"] == position,
                "kept object while unconscious",
            )
            hand = "empty"
            items["chime"] = None
            ground["chime"] = {**e, "room": "center"}
            c["released"] += 1
        if k == "picked-item":
            item = e["item"]
            actor = e["id"]
            p = ground.pop(item)
            require(
                actor in living & central
                and items[item] is None
                and p["id"] == e["owner"]
                and e["at"] >= p["at"]
                and e["room"] == p["room"] == "center"
                and p["depth"] == e["ground"]
                and e["awake"] == (not knocked)
                and abs(e["depth"] - p["depth"]) <= 5
                and abs(e["before"] - e["depth"]) == e["feet"]
                and e["stand"] + e["feet"] <= e["speed"]
                and (actor, e["round"]) not in hands,
                "invalid recovery",
            )
            if actor != p["id"]:
                require(
                    item == "chime"
                    and (knocked or (q["rescue"] == "near" and e["feet"] == 0 and items["rod"] != actor)),
                    "overreaching before knockout",
                )
                c["prompt"] += int(not knocked)
            hands.add((actor, e["round"]))
            items[item] = actor
    require(
        not pending and step is None and c["take"] == c["released"] + int(items["chime"] == "Vecna"),
        "unsettled item",
    )
    if x["ch"]:
        require(items["chime"] == x["ch"]["id"] and items["chime"] in living & central, "missing rescuer")
    return c, first
