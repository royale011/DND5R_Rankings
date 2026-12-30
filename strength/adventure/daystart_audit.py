"""Reconstruct the day at the boundary, including the four independent wallets."""

from collections import defaultdict
from copy import deepcopy
from math import ceil

from . import cordon_audit as old
from . import grid_policy as grid
from .chain_catalog import require
from .cordon_grants import roll
from .cordon_tables import mask
from .shelter_score import direct

IDS = ["wizard", "cleric", "warlock", "rogue"]
PACE = {
    "hall": 155,
    "spiral": 120,
    "crypt": 210,
    "south": 125,
    "empty": 110,
    "lower": 55,
    "upper": 35,
    "riddle": 60,
}


def rest(seed, who):
    bonus = [7, 11 if who == "Cleric" else 2, 7, 8]
    dice = [roll(seed, 20, "daystart", "sleep", k) for k in IDS]
    return dice, [k + mod >= 15 for k, mod in zip(dice, bonus, strict=True)]


def geometry(mode, key, row):
    b, book = row
    if book:
        for _, tag, s in book["steps"]:
            if tag not in PACE:
                continue
            feet = PACE[tag] + 5 * (tag == "upper" and mode == "alternating")
            pace = 60 if tag in {"lower", "upper"} else 30
            grid.consistent(
                s["feet"] == feet
                and s["pace"] == pace
                and s["moves"] == ceil(feet / pace)
                and s["seconds"] == 6 * ceil(feet / pace),
                "map 22/23 travel",
            )
            if pace == 60:
                grid.consistent(feet <= pace, "unresolved end in 6a")
    if not b:
        return
    p = b["prefix"]
    if "alert" not in p or p["reason"] in ("no-copy", "aid-not-modelled"):
        if "goal" in b:
            old.earlier.previous.geometry(mode, key, b)
        elif "alert" in p:
            grid.consistent(old.earlier.access(mode) == p["alert"]["within"] == 40, "wrong approach")
    else:
        old.geometry(mode, key, b)


def harm(q, r):
    plan = q["road"]
    card = plan["card"]
    require(r["card"] == card and r["lead"] == plan["lead"], "changed first traveller")
    if card == "restore":
        require(
            r["lead"] == "wizard"
            and r["slots"][0] == 3
            and r["returned"] == 1
            and r["before"] == r["after"] == 138,
            "shield and slots cannot stack",
        )
        return 0
    fire = card == "fire"
    save = roll(q["seed"], 20, "daystart", "save", card)
    ok = save + (11 if fire else 2) >= 22
    dice = [
        roll(q["seed"], 10 if fire else 6, "daystart", "damage", card, j) for j in range(10 if fire else 20)
    ]
    loss = (0 if ok else sum(dice) // 2) if fire else sum(dice) // (2 if ok else 1)
    require(
        r["lead"] == "rogue"
        and r["before"] == 122
        and r["dice"] == dice
        and r["raw"] == sum(dice)
        and r["save"] == save
        and r["ok"] == ok
        and r["mod"] == (11 if fire else 2)
        and r["loss"] == loss
        and r["after"] == 122 - loss,
        "gate damage",
    )
    return loss


def inspect(q, index):
    for tag, mod, n in (("frescoes", 14, 6), ("bookcases", 14, 4), ("copper", 16, 1)):
        x = index[tag][0][1]
        dice = [roll(q["seed"], 20, "daystart", tag, i) for i in range(n)]
        require(
            x["floor"] == 10
            and x["mod"] == mod
            and x["rolls"] == [[v, max(10, v) + mod] for v in dice]
            and all(v >= 20 for _, v in x["rolls"]),
            "secret passage or safe square",
        )
    require(
        [z["id"] for _, z in index["cross"]] == ["rogue", "wizard", "cleric", "warlock"]
        and len(index["lower"]) == len(index["upper"]) == 4,
        "unproved crossing",
    )
    groups = [["warlock", "rogue", "wizard"]]
    if q["road"]["flights"] == 2:
        groups.append(["warlock", "cleric"])
    require(
        [v["ids"] for _, v in index["passengers"]] == groups
        and len(index["library-flight"]) == q["road"]["flights"]
        and index["land"][0][0] - index["library-flight"][0][1]["start"] < 600
        and bool(index.get("held-down")) == (len(groups) == 1),
        "illegal passenger or expired flight",
    )


def charges(b, book, index):
    q = b["q"]
    plan = q["road"]
    slots = b["before"]["team"]
    full = [4, 3, 3, 3, 2, 1, 1, 1, 1]
    cleric = q["who"] == "Cleric"
    maxhp = [138, 156 if cleric else 104, 156, 122]
    require(
        [x[0] for x in slots] == IDS
        and [x[2] for x in slots] == maxhp
        and [x[7] for x in slots] == [full, full if cleric else [], [0, 0, 0, 0, 4], []],
        "wrong initial sheet",
    )
    ledger = [[a[0], a[2], 17, a[7].copy(), bool(i == 1 and cleric), ""] for i, a in enumerate(slots)]
    states = book["states"]
    require(states["start"] == {"at": 0, "state": ledger}, "invented resource")
    w, c, p, r = ledger
    w[3][0] -= 1
    loss = harm(q, index["rune"][0][1])
    r[1] -= loss
    if plan["card"] == "restore":
        w[3][0] += 1
    require(states["arrival"] == {"at": index["gate"][-1][0], "state": ledger}, "gate reset")
    p[3][4] -= plan["flights"]
    require(states["at7"] == {"at": index["riddle-mouth"][0][0], "state": ledger}, "free flight")
    if book["status"] == "unresolved":
        require(
            states["handoff"]["state"] == ledger
            and index["patron"][0][1]["reply"] == "unclear"
            and book["reason"] == "riddle-unanswered",
            "unearned destination",
        )
        return
    history = book["receipts"]["march"]
    if plan["memory"]:
        require(not history["patron"] and index["memory"][0][1]["witness"] == "6.11", "missing prior clue")
    else:
        x = history["patron"]
        require(
            x["start"] == states["at7"]["at"]
            and x["end"] == x["start"] + 60
            and x["prior"] == p[3]
            and x["questions"] == 1
            and x["end"] == index["patron"][0][0]
            and index["patron"][0][1]["reply"] == plan["reply"]
            and "Contact Other Plane" in b["before"]["prepared"][2],
            "unbound patron",
        )
    expected = [("wizard", 1, "Mage Armor")] + [("warlock", 5, "Fly")] * plan["flights"]
    if plan["query"]:
        who = "cleric" if cleric else "wizard"
        require(
            plan["reply"] == "unclear"
            and history["answer"]["who"] == who
            and history["answer"]["route"] == ("intervention" if cleric else "wish"),
            "unsupported oracle",
        )
        if cleric:
            c[4] = False
        else:
            w[3][8] -= 1
        # The full observation normalizes a no-slot payment to 0.
        # A cut before the inner doors keeps its native null instead.
        no_slot = 0 if "prepaid" in b else None
        expected.append((who, no_slot if cleric else 9, "Divination"))
    else:
        require(not history["answer"], "double divination")
    if plan.get("prayer"):
        a = book["muster"]["prayer"]
        require(
            a
            and not plan["query"]
            and not plan["pause"]
            and not plan["early"]
            and a["spell"] == "Prayer of Healing"
            and a["amount"] == sum(a["dice"])
            and a["dice"] == [roll(q["seed"], 8, "screen-recovery", "Prayer of Healing", k) for k in range(2)]
            and a["route"] == ("intervention" if cleric else "wish")
            and a["at"] == index["patron"][0][0]
            and index[a["tag"]][0][0] == a["at"] + 6,
            "prayer history",
        )
        if cleric:
            c[4] = False
        else:
            w[3][8] -= 1
        no_slot = 0 if "prepaid" in b else None
        expected.append(("cleric" if cleric else "wizard", no_slot if cleric else 9, a["spell"]))
        for x, j in zip(a["sheets"], ledger, strict=True):
            require(x["id"] == j[0] and x["initial"] == j[1:4] + [""], "player in prayer")
            if j[0] == "warlock":
                p[3][4] = 4
            if j[0] == "rogue":
                r[1] = min(122, r[1] + a["amount"])
            for v in x["spent"]:
                require(
                    j[0] == "rogue"
                    and r[2] > 0
                    and r[1] <= 119
                    and v == roll(q["seed"], 8, "screen-hit", "rogue", r[2]),
                    "prayer die",
                )
                r[2] -= 1
                r[1] = min(122, r[1] + v + 2)
            require(x["after"] == j[1:4] + [""], "impossible health")
    if plan["pause"]:
        s = history["pause"]
        require(
            s["end"] == s["at"] + 3600
            and s["initial"] == p[3][4]
            and s["recovered"] == 4
            and s["before"] == r[1:3]
            and s["con"] == 2,
            "unsupported short rest",
        )
        p[3][4] = 4
        for v in s["spent"]:
            require(
                r[2] > 0 and r[1] <= 119 and v == roll(q["seed"], 8, "road-dice", "rogue", r[2]),
                "extra hit die",
            )
            r[1] = min(122, r[1] + v + 2)
            r[2] -= 1
        require(s["after"] == r[1:3] and (r[1] > 119 or not r[2]), "wrong Hit Dice")
    else:
        require("pause" not in history, "phantom rest")
    healing = cleric and plan["tend"] and r[1] <= 102
    require(len(history["cure"]) == int(healing), "wrong initial aid")
    if healing:
        result = history["cure"][0]
        rank = 3 if r[1] <= 77 else 2
        dice = [roll(q["seed"], 8, "road-heal", 0, i) for i in range(2 * rank)]
        require(
            result["prior"] == r[1]
            and result["rank"] == rank
            and result["dice"] == dice
            and result["mod"] == 5,
            "wrong spell",
        )
        c[3][rank - 1] -= 1
        r[1] = min(122, r[1] + 5 + sum(dice))
        require(result["after"] == r[1], "overheal")
        expected.append(("cleric", rank, "Cure Wounds"))
    if plan["early"]:
        p[3][4] = min(4, p[3][4] + 2)
        require(
            book["receipts"]["rite"] == "used" and book["muster"]["ritual"]["after"] == p[3][4],
            "unearned rite",
        )
    else:
        require(book["receipts"]["rite"] == "ready" and not book["muster"]["ritual"], "spent twice")
    boundary = states["at8"]
    paid = b.get("prepaid", b["paid"])
    require(
        [(i, n, t) for _, i, tm, n, t in paid if tm < boundary["at"]] == expected,
        "ledger differs from native debits",
    )
    require(
        boundary == states["handoff"] == {"at": index["pillar-8"][-1][0], "state": ledger}
        and b["prefix"]["timeline"][0] == [boundary["at"], "staging-8", {}],
        "sheet reset at 8",
    )
    return loss


def audit(b):
    p, q = b["prefix"], b["q"]
    require(b["rankEligible"] is False, "score leak")
    plan = q.get("road")
    if not plan:
        return
    book = p["day"]
    if plan["camp"] == "36a":
        dice, passed = rest(q["seed"], q["who"])
        if not all(passed):
            require(
                book
                == {"status": "unresolved", "reason": "prior-day-required", "wisdom": dice, "passes": passed}
                and not b["preparation"]
                and p["at"] == 0
                and not b["paid"]
                and "goal" not in b,
                "unverified long rest",
            )
            return
    status = book["status"]
    require(
        status in ("unresolved", "continued")
        and book["start"] == 0
        and set(book["evidence"]) == set(IDS)
        and all(
            e
            == {
                "source": "rest",
                "witness": plan["camp"],
                "eligible": True,
                "completed": True,
                "benefited": True,
            }
            for e in book["evidence"].values()
        ),
        "rest history",
    )
    tags = defaultdict(list)
    last = 0
    for at, tag, detail in book["steps"]:
        require(at >= last and at % 6 == 0 and at - last >= detail.get("seconds", 0), "backwards clock")
        last = at
        tags[tag].append((at, detail))
    if plan["camp"] == "36a":
        require(
            tags["far-realm"] == [(0, {"wisdom": dice, "passes": passed})]
            and "empty" in tags
            and "spiral" not in tags,
            "unpaid rest",
        )
    else:
        require(
            all(t in tags for t in ("hall", "spiral", "crypt", "south")) and "empty" not in tags,
            "skipped floor",
        )
    if not plan["item"]:
        require(
            p["reason"] == "no-verified-offering"
            and not book["used"]
            and "gate" not in tags
            and not book["stock"]["offering"]["left"]
            and "goal" not in b,
            "free arch",
        )
        return
    opening = tags["request"][0][0]
    require(
        book["used"][:2] == [[opening, "offering", "wizard", "35"], [opening, "lamp", "warlock", "library"]]
        and 0 < opening - tags["draw"][0][0] <= 10
        and sorted(x["id"] for _, x in tags["gate"]) == sorted(IDS)
        and tags["gate"][-1][0] - opening <= 60
        and len(tags["rune"]) == 1
        and tags["gate"][0][1]["id"] == plan["lead"]
        and tags["gate"][0][0] == tags["rune"][0][0],
        "impossible gate",
    )
    require(
        [book["stock"][k]["left"] for k in ("offering", "lamp", "patron")] == [0, 9, int(plan["memory"])]
        and len(book["used"]) == 3 - int(plan["memory"]),
        "item or daily use",
    )
    inspect(q, tags)
    charges(b, book, tags)
    if status == "unresolved":
        require("goal" not in b and book["reason"] == p["reason"] == "riddle-unanswered", "unknown counted")
        return
    require(
        last == book["states"]["handoff"]["at"] < 28800
        and [x[1]["id"] for x in tags["pillar-8"]] == IDS
        and last - tags["answer"][0][0] + 6 <= 60,
        "portal",
    )
    at, lamp = tags["oil"][0]
    require(lamp["lit"] == tags["light"][0][0] and at - lamp["lit"] == lamp["burn"] <= 21600, "lamp")
    require(p["at"] >= last and p["at"] < 28800 and p["veil"]["at"] == last + 6, "time jump")
    carry(b, book)


def carry(b, book):
    p, q = b["prefix"], b["q"]
    # Spell payments made directly on an enemy turn are outside session
    # action receipts. Debit these exactly once from the volley record.
    ledger = deepcopy(book["states"]["at8"]["state"])
    accounts = {id_: slots for id_, _, _, slots, _, _ in ledger}
    accounts["warlock"][4] -= 1
    if q["investigate"]:
        r = p["response"]
        team = r["volley"]["pre"]["team"]
        require(
            [(a[0], a[1], a[3]) for a in ledger] == [(v[0], v[2], v[7]) for v in team], "reset before volley"
        )
        for x in r["volley"]["log"]:
            a = x["reply"]
            if a:
                accounts[a["id"]][a["rank"] - 1] -= 1
        require([a[7] for a in r["volley"]["after"]] == list(accounts.values()), "unpaid reaction")
    else:
        require("alert" not in p and "response" not in p, "invented alarm")
    if "goal" not in b:
        require(
            p["reason"] in {"no-screen-caster", "fallen", "no-copy", "aid-not-modelled"}, "unexplained stop"
        )
        if p["reason"] == "no-copy":
            require(accounts["wizard"][8] == 0 and not r["volley"]["after"][1][2], "lost wish")
        return
    for _, who, tm, rank, spell in b["prepaid"]:
        if tm <= p["veil"]["at"] or spell == "Invisibility":
            continue
        require(rank > 0 and spell in ("Mass Heal", "Wall of Force", "Heal"), "unexpected charge")
        accounts[who][rank - 1] -= 1
    war = accounts["warlock"]
    ceremony = p["muster"]["ritual"]
    early = book["muster"]["ritual"]
    require(
        ceremony
        and len(ceremony["events"]) == 2
        and ceremony["events"][1]["at"] == ceremony["at"] + 60
        and ceremony["at"] + 60 <= ceremony["verifyAt"] < p["screen"]["at"],
        "rite duration",
    )
    if early:
        require(ceremony == early, "twice in a day")
    else:
        require(ceremony["prior"] == war[4] and ceremony["after"] == min(4, war[4] + 2), "extra slots")
        war[4] = ceremony["after"]
    war[4] -= 1
    require(
        [x[7] for x in b["begin"]["team"]] == list(accounts.values())
        and all(v >= 0 for slots in accounts.values() for v in slots)
        and b["begin"]["prepared"] == b["before"]["prepared"],
        "changed preparation or debit",
    )
    require(
        p["at"] == b["epoch"] and b["withdrawal"]["deadline"] == 30 and b["goal"]["at"] <= 30,
        "reset deadline",
    )
    if q["investigate"]:
        old.validate(b)
    else:
        old.earlier.previous.base.parent.audit.prev.threshold(b)
        old.clock(b)
    return mask(b) if q["investigate"] else direct(b)[0]
