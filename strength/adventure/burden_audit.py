"""Audit the observed party, not the number of possible rescue methods."""

from collections import Counter
from fractions import Fraction as F
from itertools import pairwise

from . import aftermath_audit as former
from . import aftermath_scores, life_review, life_trial
from . import burden_sheets as stock
from . import grid_policy as grid
from . import survival_score as life
from .field_profiles import require

NAMES = stock.ROLES
SAFE = "retreat-safe"


def load_check(e, data, strict, own, other, body, free, street=False):
    weight = own + other + body * 100
    limit = data["strength"] * 1500
    require(
        1 <= free <= 2
        and e["hands"] == free
        and e["personal"] == own
        and e["equipment"] == other
        and e["weight100"] == weight
        and e["normal100"] == limit
        and e["strict"] is strict
        and e["capacity"] * 100 == limit
        and round(e["weight"] * 100) == weight
        and e["body"] == body * (1 if street else 100),
        "incorrect mass or equipment",
    )
    if strict:
        require(weight <= limit * 2, "strict ceiling")
    option = (
        "carry"
        if free == 2 and weight <= limit
        else "drag"
        if strict and free == 2
        else "hold"
    )
    require(
        e["method"] == option
        and e["grip"] == (option == "hold")
        and e["drag"] == (strict and weight > limit),
        "different rescue ruling",
    )
    rate = 5 if e["drag"] else (40 if data["cls"] == "Barbarian" else 30)
    require(e["pace"] == rate / (2 if option == "hold" else 1), "incorrect speed")
    return option


def reactions(b, style):
    """Match responses to the hit (never a later damage roll) and actual slot loss."""
    pending = {}
    used = set()
    costs = Counter()
    stats = Counter()
    barriers = set()
    for e in b["effects"]:
        if e["type"] == "shield-response":
            actor = e["id"]
            key = (e["round"], e["owner"], actor)
            require(
                style == e["policy"]
                and key not in used
                and e["owner"] in ("Trobriand", "ordinary-shell")
                and actor in NAMES
                and b["begin"]["team"][NAMES.index(actor)][1] == "Wizard"
                and "Shield" in b["begin"]["prepared"][NAMES.index(actor)]
                and 0 < e["rank"] <= 9
                and 1 <= e["face"] <= 20
                and e["bonus"] == 13
                and e["ac"] == 16
                and e["face"] + 13 >= 16
                and e["time"] == e["at"] + 6,
                "invalid hit",
            )
            used.add(key)
            view = {"hit": True, "announced": style == "announced"}
            if style == "announced":
                view.update(total=e["face"] + 13, critical=e["face"] == 20, ac=16)
                require(
                    view["total"] < 21 and not view["critical"],
                    "invalid declared total",
                )
            require(e["disclosure"] == view, "hidden roll disclosed")
            stats["shield"] += 1
            before = e["enemyBefore"].copy()
            counter = e["counter"]
            answer = e["ally"]
            prevented = False
            if counter is not None:
                require(
                    e["witnessed"]
                    and e["owner"] == "Trobriand"
                    and 3 <= counter <= 9
                    and before[counter - 1] > 0,
                    "illegal opposition",
                )
                stats["enemy"] += 1
                if answer:
                    require(
                        style == "support"
                        and answer["id"] == "warlock"
                        and answer["fee"] == 5
                        and answer["dc"] == 19
                        and len(answer["rolls"]) == 2
                        and all(1 <= i <= 20 for i in answer["rolls"])
                        and answer["success"] == (max(answer["rolls"]) + 5 >= 19)
                        and "Counterspell" in b["begin"]["prepared"][2],
                        "bad assistance",
                    )
                    costs["warlock", 5] += 1
                    prevented = not answer["success"]
                    stats["ally"] += 1
                    stats["stoppedCounter"] += int(prevented)
                if not prevented:
                    before[counter - 1] -= 1
            else:
                require(answer is None, "no spell to interrupt")
            require(before == e["enemyAfter"], "opponent slot cost")
            save = e["save"]
            if counter is not None and not prevented:
                require(
                    save
                    and save["plus"] in (0, 5)
                    and (not save["plus"] or b["q"]["who"] == "Paladin")
                    and 1 <= save["die"] <= 20
                    and save["mod"] == 4 + save["plus"]
                    and save["dc"] == 20
                    and save["cancel"] == (save["die"] + save["mod"] < 20),
                    "illegal Shield save",
                )
            else:
                require(save is None, "spurious save")
            require(
                e["paid"] == (0 if save and save["cancel"] else e["rank"]),
                "interrupted slot charged",
            )
            if e["paid"]:
                costs[actor, e["paid"]] += 1
                stats["paid"] += 1
            pending[key] = e
        elif e["type"] == "enemy-turn" and e.get("choice", {}).get("move") == "Sword":
            target = e["choice"]["target"]
            key = (e["round"], e["actor"], target)
            ward = pending.pop(key, None)
            active = False
            for index, (who, faces, ac, hit, damage, amount) in enumerate(e["attacks"]):
                if ward and ward["face"] in faces and (not ward["paid"] or ac == 21):
                    active = bool(ward["paid"])
                    ward = None
                if active:
                    barriers.add((*key, index))
                    require(ac == 21, "missing bonus")
                    if not hit and len(faces) == 1 and faces[0] + 13 >= 16:
                        stats["averted"] += 1
                if len(faces) == 1:
                    require(
                        hit
                        == (faces[0] == 20 or (faces[0] != 1 and faces[0] + 13 >= ac)),
                        "wrong shielded hit",
                    )
            require(ward is None, "unmatched trigger")
    require(not pending, "missing sword")
    return costs, barriers, stats


def equipment(b, kit, fees):
    require(
        b["epoch"] == 6
        and len(b["initialEquipment"]) == len(b["endingEquipment"]) == 4
        and b["before"]["prepared"] == b["begin"]["prepared"],
        "unpaid preparation",
    )
    before = b["before"]["team"]
    expected = []
    drops = {}
    for who, at, items in b["dropped"]:
        require(
            who == "rogue"
            and items == ["knife"]
            and who not in drops
            and b["epoch"] <= at <= b["at"] + 6,
            "unearned gear change",
        )
        drops[who] = at - 6
    for i, (first, opening, last, a, z) in enumerate(
        zip(
            before,
            b["begin"]["team"],
            b["end"],
            b["initialEquipment"],
            b["endingEquipment"],
            strict=True,
        )
    ):
        who = NAMES[i]
        info = kit[who]
        require(
            first[:7] == opening[:7]
            and opening[:2] == last[:2] == [who, info["cls"]]
            and first[2] == life_review.HP[info["cls"]]
            and first[3:7] == [False, False, 0, 0],
            "different actor",
        )
        wizard = info["cls"] == "Wizard"
        if wizard:
            require(
                "Mage Armor" in b["before"]["prepared"][i]
                and not info["armor"]
                and any(it[0] == "Component Pouch" for it in info["items"]),
                "unavailable protection",
            )
            expected.append(who)
        slots = first[7].copy()
        if wizard:
            require(slots[0] == 4, "wrong entry stock")
            slots[0] -= 1
        require(slots == opening[7], "armor slot not charged")
        require(
            0 <= last[2] <= first[2]
            and not (last[2] and (last[3] or last[4]))
            and not (last[3] and last[4]),
            "invalid HP",
        )
        for snap, loss in ((a, False), (z, who in drops)):
            require(
                snap["id"] == who
                and snap["mass"] == info["load100"] - 100 * loss
                and snap["hands"]
                == 2 - int(info["shield"]) - int(who == "rogue" and not loss)
                and snap["shield"] == info["shield"]
                and snap["armorUntil"] == (28800 if wizard else None)
                and snap["actual"] == snap["expected"] == info["baseAC"] + 3 * wizard,
                "impossible defense or duplicate item",
            )
    require(
        expected == [x[0] for x in b["preparation"]]
        and b["prepaid"]
        == [[uid, id0, 0, 1, "Mage Armor"] for id0, uid in b["preparation"]],
        "wrong prepayments",
    )
    pool = {x[0]: x[7].copy() for x in b["begin"]["team"]}
    seen = set()
    for who, spell, rank, turn in former.fees("4D", b):
        require(
            spell in b["begin"]["prepared"][NAMES.index(who)]
            and (who, turn) not in seen
            and 0 < rank <= len(pool[who])
            and pool[who][rank - 1] > 0,
            "unearned cast",
        )
        pool[who][rank - 1] -= 1
        seen.add((who, turn))
    for (name, lev), number in fees.items():
        pool[name][lev - 1] -= number
        require(pool[name][lev - 1] >= 0, "unpaid response")
    require(all(x[7] == pool[x[0]] for x in b["end"]), "slot imbalance")
    require(
        not any(
            drops.get(x[1], 9999) < 6 * x[0] and x[3] == "dagger-body"
            for x in b["orders"]
        ),
        "lost dagger reused",
    )
    return drops


def movement(b, kit, strict, drops, wards):
    # A 20-foot leg has a real corner. Physical feet and the amount of
    # movement used are distinct when a grapple, rather than a lift, is paid.
    pos = dict.fromkeys(NAMES, 0)
    held = {}
    orders = {x[2]: x for x in b["orders"]}
    dash = {(x[0], x[1]) for x in b["orders"] if x[3] == "withdraw-dash"}
    used = Counter()
    attacks = Counter()
    moves = Counter()
    interrupted = Counter()
    more = set()
    surplus = 2
    front = 0
    counts = Counter()
    for e in b["effects"]:
        k = e["type"]
        id0 = e.get("id")
        pair = e["round"], id0
        if k == "aid-lift":
            t = e["target"]
            require(
                id0 != t
                and id0 not in held
                and t not in held
                and t not in {x[0] for x in held.values()}
                and orders[e["action"]][:5] == [e["round"], id0, e["action"], k, t]
                and pos[id0] == pos[t]
                and pos[t] in (0, 20)
                and (id0 == "rogue") == (t == "rogue"),
                "unreachable lift",
            )

            def mass(who, e=e):
                return kit[who]["load100"] - 100 * (drops.get(who, 9999) <= e["at"])

            method = load_check(
                e,
                kit[id0],
                strict,
                mass(id0),
                mass(t),
                kit[t]["body"],
                2
                - int(kit[id0]["shield"])
                - int(id0 == "rogue" and drops.get(id0, 9999) > e["at"]),
            )
            held[id0] = (t, method, e["drag"])
            counts[method] += 1
        elif k == "set-down":
            require(
                held.pop(id0)[0] == e["patient"] and pos[id0] == pos[e["patient"]],
                "wrong passenger",
            )
        elif k == "surge-dash":
            surplus -= 1
            require(
                kit[id0]["cls"] == "Fighter"
                and id0 in held
                and pair not in more
                and orders[e["action"]][3] == "surge-dash"
                and e["remaining"] == surplus >= 0,
                "extra action without payment",
            )
            more.add(pair)
            counts["surge"] += 1
        elif k == "aid-route":
            t, method, slow = held.get(id0, (None, "", False))
            d = e["spent"]
            zone = "11c" if id0 == "rogue" else "13"
            require(
                pos[id0] < 40
                and e["room"] == (zone if pos[id0] < 20 else "passage-" + zone)
                and e.get("target") == t
                and id0 not in {v[0] for v in held.values()}
                and e["old"] == pos[id0] % 20
                and e["feet"] == 20
                and 0 < d <= min(e["available"], 20 - e["old"])
                and d % 5 == 0
                and e["reached"] == (d + e["old"] == 20),
                "wrong leg",
            )
            speed = 5 if slow else (40 if kit[id0]["cls"] == "Barbarian" else 30)
            moves[pair] += 1
            used[pair] += d * (2 if method == "hold" else 1)
            require(
                used[pair] <= speed * (1 + (pair in dash) + (pair in more)),
                "unpaid movement",
            )
            pos[id0] += d
            if t:
                pos[t] += d
        elif k == "opportunity-attack":
            attack = e["roll"]
            d = attack.get("damage")
            if d and d["before"]["hp"] > 0 and not d["after"]["hp"]:
                require(
                    attack["id"] == id0
                    and attack["hit"]
                    and e["atRoom"] in ("13", "11c")
                    and pos[id0] < 20,
                    "unconfirmed interruption",
                )
                interrupted[pair] += 1
                counts["interrupted"] += 1
        elif k == "follow":
            require(
                e["previous"] == front
                and e["front"] == pos[e["target"]] < 20
                and e["travel"] == e["front"] - front
                and abs(e["travel"]) <= e["spent"] <= 30,
                "unpaid pursuit",
            )
            front = e["front"]
        elif k == "enemy-turn" and e.get("choice", {}).get("move") == "Sword":
            require(front == pos[e["choice"]["target"]] < 20, "attack around corner")
            for index, (target, _, ac, *_) in enumerate(e["attacks"]):
                require(
                    ac
                    == b["initialEquipment"][NAMES.index(target)]["actual"]
                    + 5 * ((e["round"], e["actor"], target, index) in wards),
                    "wrong AC",
                )
                attacks[target] += 1
        elif k == "aid-check":
            former.medic(e)
            require(
                orders[e["action"]][3:5] == [k, e["target"]]
                and abs(pos[id0] - pos[e["target"]]) <= 5,
                "impossible aid",
            )
        elif k == "aid-heal":
            require(
                any(x[0] == e["action"] and x[-1] == e["spell"] for x in b["paid"])
                and all(y[1] + y[2] == y[3] <= y[4] for y in e["portions"]),
                "free healing",
            )
    require(
        moves + interrupted
        == Counter((x[0], x[1]) for x in b["orders"] if x[3] == "withdraw-walk"),
        "missing leg",
    )
    for name, d in pos.items():
        z = "11c" if name == "rogue" else "13"
        require(
            b["loc"][name] == (SAFE if d == 40 else "passage-" + z if d >= 20 else z),
            "wrong terminal position",
        )
    w = b["withdrawal"]
    require(
        w["deadline"] == 30
        and b["goal"]["at"] <= 30
        and b["at"] <= 60
        and w["all"] == (len(w["arrivals"]) == 4)
        and {k["id"] for k in w["arrivals"]}
        == {id0 for id0, z in zip(NAMES, b["goal"]["rooms"], strict=True) if z == SAFE},
        "backdated arrival",
    )
    return counts


def room_result(b, mode, policy, style=None):
    require(b["rankEligible"] is False and b["q"]["layout"] == "near", "wrong lane")
    kit = stock.party(b["q"]["who"], mode)
    fees, wards, stats = reactions(b, style)
    drops = equipment(b, kit, fees)
    counts = movement(b, kit, policy == "strict", drops, wards)
    counts.update(stats)
    rolls = life_review.check_work(b)
    places = [b["loc"][i] == SAFE for i in NAMES]
    code = "".join(
        life.end_state(t[2], t[3], t[4], safe=s, pending=not s)
        for t, s in zip(b["end"], places, strict=True)
    )
    rates = life.facts(
        NAMES,
        code,
        [
            True if s and c in "AH" else False if c == "D" else None
            for s, c in zip(places, code, strict=True)
        ],
        NAMES[1],
    )
    flags = b["goal"]["disabled"], b["withdrawal"]["all"], not b["goal"]["mageFree"]
    total = sum(
        (
            life_review.PARTS[k] * v
            for k, v in zip(("workshop", "retreat", "mage"), flags, strict=True)
        ),
        F(),
    )
    return code, flags, life_trial.outcome("4D", (total, total), rates), counts, rolls


def street_geometry(mode, row):
    geo = row["geo"]
    refs, steps = former.geometry("2A", mode, {"moves": [], "ranges": geo["ranges"]})
    cursor = {}
    for (
        t,
        turn,
        who,
        first,
        end,
        prior,
        last,
        spent,
        budget,
        path,
        costs,
        terrain,
        target,
        add,
    ) in geo["moves"]:
        k = (t, turn, who)
        require(
            type(add) is int
            and add in (0, 1)
            and (not add or target)
            and len(path) == len(costs) == len(terrain) > 0,
            "unbound passenger",
        )
        grid.consistent(
            prior == cursor.get(k, 0)
            and end == path[-1]
            and sum(costs) == spent <= budget,
            "unpaid path",
        )
        for (a, b), price, slow in zip(
            pairwise([first, *path]), costs, terrain, strict=True
        ):
            require(slow in (0, 1), "unbound terrain")
            quoted, prior = former.segment(mode, a, b, prior, slow + add)
            grid.consistent(quoted == price, "incorrect step cost")
            steps += 1
        grid.consistent(prior == last, "carry drift")
        cursor[k] = prior
    return refs, steps


def street_result(q, b, strict):
    require(
        b["prior"]["at"] <= b["now"] <= 480 and b["prior"]["at"] <= 144,
        "different horizon",
    )
    paid = former.roster(q, b)
    held = set()
    for i, (init, end) in enumerate(zip(b["before"], b["after"], strict=True)):
        who = b["begin"]["team"][i][1]
        kit = stock.kit(who, 5)
        burden = kit["load100"] + 200 * (who in ("Rogue", "Cleric"))
        require(
            init["id"] == end["id"] == NAMES[i]
            and init["load"] == burden
            and init["ac"] == end["ac"] == kit["baseAC"]
            and 0 <= end["hands"] <= 2,
            "street equipment drift",
        )
        if who == "Rogue":
            require(
                init["arrows"] == 20 and 0 <= end["arrows"] <= 20, "incorrect arrows"
            )
        else:
            require(init["arrows"] == 0, "borrowed ammo")
    care = Counter()
    for e in b["events"]:
        action = e["action"]
        if action in (
            "aid-lift",
            "aid-check",
            "Healing Word",
            "Cure Wounds",
            "Spare the Dying",
        ):
            id0 = e.get("actorId", e.get("id"))
            target = e["target"]
            require(
                id0 in NAMES
                and (
                    target in NAMES
                    or target in ("darz", "darathra", "urgala")
                    or target in {a[0] for a in b["arriving"]}
                )
                and id0 != target,
                "wrong patient",
            )
            grid.consistent(
                former.span(
                    q["mode"],
                    [x - y for x, y in zip(e["from"], e["to"], strict=True)] + [0],
                )
                == e["distance"]
                <= ({"Healing Word": 60, "Spare the Dying": 30}.get(action, 5)),
                "out of range",
            )
            if action == "aid-lift":
                who = b["begin"]["team"][NAMES.index(id0)][1]
                load_check(
                    e,
                    stock.kit(who, 5),
                    strict,
                    e["personal"],
                    e["equipment"],
                    stock.MASS[NAMES.index(target)],
                    e["hands"],
                    True,
                )
                require(target not in held, "duplicate rescue")
                held.add(target)
            if action == "aid-check":
                former.medic(e)
            if action in ("Healing Word", "Cure Wounds"):
                require(
                    e["before"]["hp"] == 0 and e["after"]["hp"] == e["restored"] > 0,
                    "wrong restore",
                )
                care[id0, action, e["rank"]] += 1
        if action == "aid-set-down":
            held.remove(e["target"])
    require(
        care
        == Counter(
            {k: n for k, n in paid.items() if k[1] in ("Healing Word", "Cure Wounds")}
        ),
        "healing balance",
    )
    for id0, x, y, zone in b["loc"]:
        grid.consistent(
            (y + 2.5 <= -240) == (zone == "south-safe"), "destination drift"
        )
    return aftermath_scores.observation(q, b)
