"""Check identities, ability costs, deadline, route, later deaths and paired rolls."""

from collections import Counter
from fractions import Fraction as F

from . import aftermath_audit as audit
from . import life_trial as trial
from . import survival_score as life
from .field_profiles import require
from .passage_score import PARTS

NAMES = audit.NAMES
SAFE = "retreat-safe"
HP = {
    "Ref": 104,
    "Wizard": 138,
    "Cleric": 156,
    "Warlock": 156,
    "Rogue": 122,
    "Fighter": 191,
    "Paladin": 140,
    "Barbarian": 209,
}


def grip_route(b):
    """Rebuild actual 20+20 ft progress; no numeric distance shortcut on the first leg."""
    require(
        b["q"]["layout"] == "near" and b["q"]["who"] in ("Ref", "Fighter"),
        "unbound grip",
    )
    pos = dict.fromkeys(NAMES, 0)
    pos["rogue"] = 0
    held = False
    spent = Counter()
    moves = Counter()
    orders = {uid: (r, who, act, target) for r, who, uid, act, target, _ in b["orders"]}
    dashes = {(r, who) for r, who, act, _ in orders.values() if act == "withdraw-dash"}
    more = set()
    front = 0
    uses = 2
    for e in b["effects"]:
        kind = e["type"]
        id0 = e.get("id")
        pair = e["round"], id0
        if kind == "aid-lift":
            require(
                not held
                and e.get("grip")
                and id0 == "cleric"
                and e["target"] == "wizard"
                and not pos[id0]
                and not pos["wizard"]
                and e["capacity"] < e["weight"] <= 2 * e["capacity"]
                and orders[e["action"]] == (*pair, "aid-lift", "wizard"),
                "bad grapple",
            )
            held = True
        elif kind == "set-down":
            require(
                held and e["patient"] == "wizard" and pos[id0] == pos["wizard"],
                "wrong release",
            )
            held = False
        elif kind == "surge-dash":
            uses -= 1
            require(
                held
                and b["q"]["who"] == "Fighter"
                and uses == e["remaining"] >= 0
                and orders[e["action"]] == (*pair, "surge-dash", None)
                and spent[pair] == 30
                and e["available"] == 15
                and pair not in more,
                "invalid extra movement",
            )
            more.add(pair)
        elif kind == "aid-route":
            t = e.get("target")
            distance = e["spent"]
            require(
                pos[id0] < 40
                and e["old"] == pos[id0] % 20
                and e["feet"] == 20
                and 0 < distance <= 20 - e["old"]
                and distance % 5 == 0
                and (e["room"].startswith("passage-") == (pos[id0] >= 20))
                and e["reached"] == (distance + e["old"] == 20)
                and (t == "wizard" if held and id0 == "cleric" else t is None),
                "bad step",
            )
            require(not held or id0 != "wizard", "grappled target moved")
            moves[pair] += 1
            spent[pair] += distance * (2 if t else 1)
            require(
                spent[pair] <= 30 * (1 + (pair in dashes) + (pair in more)),
                "lost grapple cost",
            )
            pos[id0] += distance
            if t:
                pos[t] += distance
        elif kind == "follow":
            require(
                front == e["previous"]
                and 0 <= e["front"] < 20
                and e["front"] == pos[e["target"]]
                and e["front"] - front == e["travel"]
                and abs(e["travel"]) <= e["spent"] <= 30
                and e["feet"] == 5,
                "unpaid pursuit",
            )
            front = e["front"]
        elif kind == "enemy-turn" and e.get("choice", {}).get("move") == "Sword":
            require(pos[e["choice"]["target"]] == front < 20, "swing out of reach")
        elif kind == "aid-check":
            audit.medic(e)
            require(
                abs(pos[e["target"]] - pos[id0]) <= 5
                and orders[e["action"]] == (*pair, "aid-check", e["target"]),
                "medicine",
            )
        elif kind == "aid-heal":
            raise ValueError("different spell lane")
    require(
        moves
        == Counter((r, i) for r, i, k, _ in orders.values() if k == "withdraw-walk"),
        "missing movement",
    )
    for i0, v in pos.items():
        area = "11c" if i0 == "rogue" else "13"
        require(
            b["loc"][i0]
            == (SAFE if v == 40 else "passage-" + area if v >= 20 else area),
            "wrong destination",
        )
    require(
        b["withdrawal"]["deadline"] == 30
        and b["goal"]["at"] <= 30
        and b["withdrawal"]["all"] == (len(b["withdrawal"]["arrivals"]) == 4)
        and {a["id"] for a in b["withdrawal"]["arrivals"]}
        == {
            i
            for i, where in zip(NAMES, b["goal"]["rooms"], strict=True)
            if where == SAFE
        },
        "deadline",
    )


def check_people(b):
    q = b["q"]
    who = q["who"]
    expect = ("Wizard", who, "Warlock", "Rogue")
    start = b["begin"]["team"]
    end = b["end"]
    require(
        who in (*trial.CLASSES, "Ref")
        and (who == "Ref") == q["control"]
        and b["rankEligible"] is False
        and len(b["tape"]) == 64
        and len(b["begin"]["prepared"]) == 4,
        "wrong seat",
    )
    for team in (start, end):
        require(
            tuple(x[0] for x in team) == NAMES and tuple(x[1] for x in team) == expect,
            "changed four",
        )
        for _, cl, hp, dead, stable, loss, wins, slots in team:
            require(
                0 <= hp <= HP[cl]
                and not (hp and (dead or stable))
                and not (dead and stable)
                and min(wins, loss) >= 0
                and all(k >= 0 for k in slots),
                "invalid life",
            )
    require(
        all(t[2:7] == [HP[t[1]], False, False, 0, 0] for t in start), "different start"
    )
    if who in ("Ref", "Fighter", "Barbarian"):
        require(not start[1][7] and not b["begin"]["prepared"][1], "foreign magic")
    slots = {x[0]: x[-1].copy() for x in start}
    used = set()
    charges = Counter()
    for name, spell, rank, turn in audit.fees("4D", b):
        require(
            spell in b["begin"]["prepared"][NAMES.index(name)]
            and (name, turn) not in used,
            "spell not available",
        )
        used.add((name, turn))
        require(1 <= rank <= len(slots[name]) and slots[name][rank - 1] > 0, "no slot")
        slots[name][rank - 1] -= 1
        charges[name, spell, rank] += 1
    require(all(slots[x[0]] == x[-1] for x in end), "slot balance")
    if any(e.get("grip") for e in b["effects"]):
        grip_route(b)
        return
    audit.workshop(
        q, dict(b, now=b["at"], events=b["effects"], objective=b["goal"]), charges
    )


def check_work(b):
    q = b["q"]
    who = q["who"]
    subject = NAMES[1]
    spend = {x[2]: x for x in b["orders"]}
    seen = set()
    for t, id0, uid, key, target, rank in b["orders"]:
        channel = (
            "bonus"
            if key in ("Rage", "Second Wind", "Lay on Hands", "help-bonus")
            else "main"
        )
        if key == "withdraw-walk":
            continue
        if key in ("surge-help", "surge-dash"):
            channel = "surge"
        require(
            (t, id0, channel) not in seen and id0 in NAMES and 0 <= 6 * t <= b["at"],
            "action taken twice",
        )
        seen.add((t, id0, channel))
    moment = b["goal"]
    w = b["withdrawal"]
    require(
        moment["mageFree"] == (b["freedom"]["freedom"] == "free")
        and (moment["mageFree"] or moment["disabled"]),
        "unearned mage outcome",
    )
    checks = {e["actionId"]: e for e in b["checks"]}
    uncast = {e[0] for e in b["reactions"] if e[1:3] == ["Dispel Magic", "countered"]}
    require(
        len(checks) == len(b["checks"])
        and not checks.keys() & uncast
        and checks.keys() | uncast
        == {uid for uid, x in spend.items() if x[3] == "dispel-pillar"},
        "unmatched dispel",
    )
    stopped = []
    for uid, roll in checks.items():
        x = spend[uid]
        require(
            roll["actor"] == x[1]
            and roll["at"] == 6 * x[0]
            and x[4:] == [roll["target"], roll["rank"]]
            and roll["dc"] == 19
            and roll["modifier"] == 5
            and 1 <= roll["face"] <= 20
            and roll["total"] == roll["face"] + roll["modifier"]
            and roll["success"] == (roll["total"] >= 19),
            "invalid check",
        )
        if roll["success"]:
            stopped.append(roll["at"])
    arrivals = []
    column = 80
    hit = Counter()
    pool, wind, rage, surge = 85, 4, 6, 2
    actions = {
        "lay": "Lay on Hands",
        "wind": "Second Wind",
        "rage": "Rage",
        "surge-help": "surge-help",
    }
    paid = set()
    attacks = {}
    for e in b["effects"]:
        kind = e["type"]
        require(e["at"] == 6 * e["round"] and 0 <= e["at"] <= b["at"], "wrong time")
        if (
            kind == "aid-route"
            and e["reached"]
            and e["room"].startswith("passage-")
            and e["at"] < 30
        ):
            arrivals.extend(
                (pid, e["at"], e["room"]) for pid in (e["id"], e.get("target")) if pid
            )
        if kind in actions:
            uid = e["action"]
            require(
                uid not in paid
                and e["id"] == subject
                and spend[uid][:4] == [e["round"], subject, uid, actions[kind]],
                "unpaid ability",
            )
            paid.add(uid)
        if kind == "lay":
            pool -= e["cost"]
            require(
                who == "Paladin"
                and e["t"] == spend[e["action"]][4]
                and e["t"] != subject
                and 0 <= e["feet"] <= 5
                and e["cost"] == e["healed"] == min(pool + e["cost"], 25)
                and pool == e["left"] >= 0,
                "wrong healing pool",
            )
        if kind in ("aura", "death-aura"):
            require(who == "Paladin" and 0 <= e["feet"] <= 10, "unearned aura")
            if kind == "aura":
                require(
                    e["source"] == e["room"]
                    and (e["id"] != subject or e["modifier"] == 7),
                    "duplicated or remote aura",
                )
        if kind == "wind":
            wind -= 1
            require(
                who == "Fighter" and 0 < e["healed"] <= 27 and e["left"] == wind >= 0,
                "wrong recovery",
            )
        if kind == "rage":
            rage -= 1
            require(who == "Barbarian" and e["left"] == rage >= 0, "wrong rage")
        if kind == "resist":
            require(
                who == "Barbarian"
                and rage < 6
                and 2 * e["applied"] <= e["amount"] <= 2 * e["applied"] + 1,
                "wrong resistance",
            )
        if kind == "surge-help":
            surge -= 1
            audit.medic(e)
            require(
                who == "Fighter"
                and e["left"] == surge >= 0
                and any(
                    x[0] == e["round"]
                    and x[1] == subject
                    and x[3:5] == ["aid-lift", e["target"]]
                    for x in b["orders"]
                ),
                "extra help not followed by carrying",
            )
        if kind == "blade":
            action = e["action"]
            require(
                who in ("Barbarian", "Fighter", "Ref")
                and spend[action][3:5] == ["strike-column", "pillar-west"]
                and q["layout"] == "near"
                and e["target"] == "pillar-west"
                and e["hp"] == column > 0,
                "wrong attack or location",
            )
            limit = {"Barbarian": 2, "Fighter": 3, "Ref": 1}[who]
            batch = hit[action]
            require(
                (e["pass"], e["i"]) == divmod(batch, limit)
                and (not e["pass"] or who == "Fighter" and e["pass"] == 1),
                "wrong attacks",
            )
            if e["pass"] and not e["i"]:
                surge -= 1
            require(
                e["surge"] == (surge if who == "Fighter" else 0) and surge >= 0,
                "invalid surge",
            )
            natural = e["natural"]
            mod = 2 if who == "Ref" else 5
            total = natural + mod + (0 if who == "Ref" else 6)
            success = natural == 20 or natural != 1 and total >= 17
            require(
                1 <= natural <= 20
                and e["total"] == total
                and all(1 <= n <= 8 for n in e["dice"])
                and len(e["dice"]) == ((2 if natural == 20 else 1) if success else 0),
                "invalid attack",
            )
            damage = (
                (sum(e["dice"]) + mod + 4 * (who == "Barbarian" and rage < 6))
                if success
                else 0
            )
            column = max(0, column - damage) if damage >= 10 else column
            require(
                e["damage"] == damage and column == e["left"], "incorrect threshold"
            )
            if not column:
                stopped.append(e["at"])
            hit[action] += 1
        if kind == "enemy-turn" and e.get("choice", {}).get("move") == "Sword":
            require(
                e["attacks"] and 5 <= e["feet"] <= 10 and len(e["attacks"]) <= 2,
                "invalid sword",
            )
            for i, (t, faces, ac, success, damage, amount) in enumerate(e["attacks"]):
                require(
                    t == e["choice"]["target"]
                    and len(faces) in (1, 2)
                    and all(1 <= k <= 20 for k in faces)
                    and len(damage) in ((3, 6) if success else (0,)),
                    "wrong attack",
                )
                k = (e["round"], e["actor"], t, i)
                require(k not in attacks, "repeated sword")
                attacks[k] = (faces, damage)
    require(
        paid == {k for k, v in spend.items() if v[3] in actions.values()}
        and set(hit) == {k for k, v in spend.items() if v[3] == "strike-column"},
        "unresolved action",
    )
    require(
        arrivals == [(a["id"], a["at"], a["from"]) for a in w["arrivals"]]
        and len({x[0] for x in arrivals}) == len(arrivals),
        "arrival mismatch",
    )
    require(
        min(stopped, default=None) == w["workshopDisabledAt"]
        and moment["disabled"] == any(t < 30 for t in stopped),
        "different disabling event",
    )
    return attacks


def measure(b):
    check_people(b)
    rolls = check_work(b)
    safe = [b["loc"][id0] == SAFE for id0 in NAMES]
    code = "".join(
        life.end_state(x[2], x[3], x[4], safe=s, pending=not s)
        for x, s in zip(b["end"], safe, strict=True)
    )
    living = life.facts(
        NAMES,
        code,
        [
            True if s and c in "AH" else False if c == "D" else None
            for s, c in zip(safe, code, strict=True)
        ],
        NAMES[1],
    )
    flags = (b["goal"]["disabled"], b["withdrawal"]["all"], not b["goal"]["mageFree"])
    task = sum(
        (
            PARTS[k] * v
            for k, v in zip(("workshop", "retreat", "mage"), flags, strict=True)
        ),
        F(),
    )
    return code, flags, trial.outcome("4D", (task, task), living), rolls
