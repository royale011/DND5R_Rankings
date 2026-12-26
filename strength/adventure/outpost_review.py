"""Probe interventions at the original state without splicing their costs into another route."""

from copy import deepcopy

from . import outpost_audit as audit
from . import outpost_fire as skulls
from .decision_trials import table
from .field_profiles import require
from .validation import digest as encode_digest


def key(tag, name, b):
    return tag, name, b["q"]["grid"], b["q"]["seed"]


def watch_revisions(sources):
    dash, relief, esc = sources
    require(
        all(v["rankEligible"] is False and len(v["entry"]) == 64 for v in (dash, esc))
        and relief["rankEligible"] is False
        and relief["pilot"] is False,
        "wrong diagnosis",
    )
    actions = {}
    helped = {}
    for name, pin, rows in dash["results"]:
        require(len(pin) == 64, "bad action source")
        for b in rows:
            k = key("entry", name, b)
            require(k not in actions, "duplicated replay")
            actions[k] = b
    for tag, name, history, pin, rows in relief["rows"]:
        require(
            history in ("spent", "available") and len(pin) == 64, "unregistered prior"
        )
        for b in rows:
            versions = helped.setdefault(key(tag, name, b), {})
            require(history not in versions, "repeated prior")
            versions[history] = b
    for panel, name, pin, rows in esc["runs"]:
        require(len(pin) == 64, "bad escort")
        for b in rows:
            versions = helped[key(panel, name, b)]
            require("escort" not in versions, "repeat escort")
            versions["escort"] = b
    return actions, helped


def attempt(original, other):
    for k in (
        "q",
        "prefix",
        "epoch",
        "before",
        "begin",
        "sightings",
        "prepaid",
        "windows",
        "reports",
        "checks",
    ):
        require(original[k] == other[k], "different history: " + k)

    def before(b):
        idx = next(i for i, e in enumerate(b["effects"]) if e["type"] == "cunning-dash")
        j = next(i for i, o in enumerate(b["orders"]) if o[3] == "cunning-dash")
        return (
            b["effects"][:idx],
            b["orders"][: j - 1],
            b["orders"][j - 1 : j + 1],
            b["effects"][idx],
        )

    a, b, x, protect = before(original)
    c, d, y, fast = before(other)
    require(
        a == c
        and b == d
        and [o[3] for o in x] == ["withdraw-disengage", "cunning-dash"]
        and [o[3] for o in y] == ["withdraw-dash", "cunning-dash"],
        "different prefix or substitution",
    )
    require(
        protect["prior"] == 15
        and protect["available"] == 45
        and protect["disengaged"]
        and not fast["disengaged"]
        and fast["prior"] == 45
        and fast["available"] == 75
        and not fast["remaining"]
        and fast["round"] == protect["round"] == 4,
        "extra move",
    )
    attacks = [
        r
        for r in other["effects"]
        if r["type"] == "opportunity-attack" and r["id"] == "rogue" and r["round"] == 4
    ]
    require(
        len(attacks) == 1 and attacks[0]["enemy"] == "Trobriand",
        "missing actual reaction",
    )
    hit = attacks[0]["roll"]
    injury = hit["damage"]
    require(
        hit["ac"] == 17
        and hit["hit"]
        and hit["bonus"] == 6
        and hit["face"] + 6 >= 17
        and injury["before"]["hp"] == 1
        and injury["amount"] == sum(hit["damageDice"]) + 2
        and injury["amount"] // 2 >= 1
        and not injury["after"]["hp"]
        and other["goal"]["rooms"][3] == "11c"
        and not other["withdrawal"]["all"],
        "unverified escape",
    )
    return [
        original["withdrawal"]["all"],
        original["goal"]["rooms"][3],
        hit["face"],
        injury["amount"],
        injury["amount"] // 2,
        other["goal"]["rooms"][3],
        other["end"][3][3],
    ]


def check_patient(b, alt, mode):
    require(
        {k: v for k, v in b.items() if k not in ("post", "tape", "afterPaid", "final")}
        == {
            k: v
            for k, v in alt.items()
            if k not in ("post", "tape", "afterPaid", "final")
        },
        "different casualty",
    )
    base, post = b["post"], alt["post"]
    q = b["q"]
    case = b["end"]
    require(
        post["eligible"]
        and case[0][2] == 0
        and case[0][4]
        and not case[0][3]
        and post["consent"] == ["warlock", "wizard", "11a"]
        and post["before"] == base["before"]
        and post["history"] == ("used" if mode == "spent" else "ready"),
        "unearned passenger",
    )
    n = case[2][7][4]
    ready = mode != "spent" and n < 3
    require(("rite" in post) == ready, "free recovery")
    clock = base["departure"]
    pool = n
    if ready:
        rite = post["rite"]
        start, finish = rite["events"]
        require(
            rite["prior"] == n
            and start["at"] == clock
            and finish["at"] == clock + 60
            and rite["paid"] == 60
            and start["kind"] == "rite-start"
            and finish["kind"] == "rite-completed"
            and finish["recovered"] == 2
            and start["actorId"] == finish["actorId"] == "warlock"
            and rite["key"] == start["actionId"] == finish["actionId"]
            and rite["left"] == finish["after"] == n + 2,
            "unfunded one-minute rite",
        )
        clock += 60
        pool += 2
    actions = []
    on_foot = mode == "escort"
    require(
        post["departure"] == clock + (6 * len(post["hide"]) if on_foot else 0),
        "missing elapsed time",
    )
    if on_foot:
        require(pool == 2 and n == 0, "unneeded diversion")
        actions.append([clock, "escort", "cleric"])
        for j, (at, face, add) in enumerate(post["hide"]):
            require(
                at == clock + 6 * j
                and face == audit.roll(q["seed"], 20, "return-hide", j)
                and add == b["prefix"]["member"]["cleric"]["modifier"]
                and (face + add >= 15) == (j == len(post["hide"]) - 1),
                "unearned hiding",
            )
        clock += 6 * len(post["hide"])
        start_foot = 0
        for j, (moment, old, new) in enumerate(post["walk"]):
            require(
                moment == clock + j * 6
                and old == start_foot
                and new == min(old + b["prefix"]["member"]["cleric"]["speed"], 110)
                and moment < actions[0][0] + 3600,
                "invalid walk",
            )
            start_foot = new
        require(start_foot == 110, "incomplete walk")
    if pool:
        actions.append([clock, "go", "wizard"])
    if pool >= 3:
        actions.extend([[clock + 6, "back", "warlock"], [clock + 12, "go", "cleric"]])
    require(
        [[r[0], r[3], r[4]] for r in post["spent"]] == actions
        and all(z[2] == "warlock" and z[5] == 5 for z in post["spent"]),
        "wrong rescue order",
    )
    due = [
        [
            r[1],
            "warlock",
            r[0],
            5,
            "Invisibility" if r[3] == "escort" else "Dimension Door",
        ]
        for r in post["spent"]
    ]
    end = deepcopy(case)
    end[2][7][4] = pool - len(actions)
    require(
        alt["afterPaid"] == due and alt["final"] == end, "bad fee or unearned healing"
    )
    rooms = dict(post["before"])
    if pool:
        rooms.update(warlock="11a", wizard="11a")
    if pool >= 3 or on_foot:
        rooms["cleric"] = "11a"
    meet = all(v == "11a" for v in rooms.values())
    require(
        rooms == post["after"]
        and post["completed"] == meet
        and post["meeting"]
        == ((post["walk"][-1][0] if on_foot else clock + 12) if meet else None),
        "claimed a reunion",
    )
    return [
        mode,
        n,
        int(ready),
        len(actions),
        int(rooms["wizard"] == "11a"),
        int(meet),
        None if not meet else post["meeting"] - alt["epoch"],
        end[2][7][4],
    ]


def fire(q, r, shared):
    require(
        q == r["q"]
        and not r["complete"]
        and not r["rankEligible"]
        and len(r["log"]) == 7,
        "not a seven-cast screen",
    )
    team = deepcopy(r["before"]["team"])
    hero = q["who"]
    identities = ["Wizard", hero, "Warlock", "Rogue"]
    require(identities == [z[1] for z in team], "changed roster")
    wizards = [
        k for k, name in zip(audit.IDS, identities, strict=True) if name == "Wizard"
    ]
    require(
        wizards == [x[0] for x in r["preparation"]]
        and r["armor"]
        == [[act, name, 0, 1, "Mage Armor"] for name, act in r["preparation"]],
        "free armor",
    )
    for z in team:
        if z[1] == "Wizard":
            z[7][0] -= 1
    dex = {
        "Wizard": 3,
        "Warlock": 2,
        "Rogue": 11,
        "Paladin": 0,
        "Fighter": 5,
        "Barbarian": 2,
        "Ref": 2,
        "Cleric": 2,
    }
    reactions = list(wizards + ["warlock"]) if q["policy"] == "interrupt" else []
    # The second Wizard acts before the Warlock in the same declared order.
    spells = interrupted = evaded = rerolls = 0
    for i, e in enumerate(r["log"]):

        def draw(size, *parts, i=i):
            val = audit.roll(q["seed"], size, "flameskulls", i, *parts)
            key = q["seed"], i, parts
            require(shared.setdefault(key, val) == val, "different area event")
            return val

        require(e["i"] == i, "moved cast")
        while reactions and team[audit.IDS.index(reactions[0])][2] <= 0:
            reactions.pop(0)
        if reactions:
            actor = reactions.pop(0)
            z = team[audit.IDS.index(actor)]
            answer = e["reply"]
            rank = 5 if actor == "warlock" else 3
            rolls = [draw(20, "resist", j) for j in range(2)]
            cancel = max(rolls) + 2 < 19
            require(
                answer
                == {
                    "id": actor,
                    "rolls": rolls,
                    "dc": 19,
                    "rank": rank,
                    "cancel": cancel,
                }
                and e["slotSpent"] != cancel
                and z[7][rank - 1] > 0,
                "bad counter",
            )
            z[7][rank - 1] -= 1
            if cancel:
                interrupted += 1
                continue
        else:
            require(not e["reply"] and e["slotSpent"], "phantom counter")
        dice = [draw(6, "area", j) for j in range(8)]
        total = sum(dice)
        aura = 5 if hero == "Paladin" and team[1][2] > 0 else 0
        require(
            e["dice"] == dice and e["sum"] == total and e["plus"] == aura,
            "split area damage",
        )
        spells += 1
        wounds = iter(e["wounds"])
        for z in team:
            if z[3]:
                continue
            owner, cls, hp = z[:3]
            mod = dex[cls] + aura
            rolls = (
                [
                    draw(20, "save", owner, j)
                    for j in range(2 if cls == "Barbarian" else 1)
                ]
                if hp
                else []
            )
            ok = bool(hp and max(rolls) + mod >= 13)
            again = None
            if hp and not ok and cls == "Fighter" and rerolls < 3:
                again = draw(20, "retry", owner)
                rerolls += 1
                ok = True
            evade = cls == "Rogue" and hp > 0
            evaded += evade
            damage = (
                (0 if ok else total // 2) if evade else (total // 2 if ok else total)
            )
            if hp:
                z[2] = max(0, hp - damage)
            else:
                z[5] += 1
                z[3] = z[5] >= 3
            require(
                next(wounds)
                == {
                    "id": owner,
                    "prev": hp,
                    "mod": mod,
                    "rolls": rolls,
                    "ok": ok,
                    "reroll": again,
                    "evade": evade,
                    "amount": damage,
                    "after": z[2],
                    "dead": z[3],
                    "failures": z[5],
                },
                "bad survival",
            )
        require(next(wounds, None) is None, "extra target")
    require(team == r["after"] and spells + interrupted == 7, "wrong volley result")
    return [
        spells,
        interrupted,
        rerolls,
        evaded,
        sum(z[2] == 0 for z in team),
        sum(z[3] for z in team),
        int(all(z[2] for z in team)),
    ]


def check_fire(index, batches):
    require(
        index["rankEligible"] is False and len(index["driver"]) == 64,
        "not a diagnostic",
    )
    seen = {}
    table_rows = [
        [
            "class",
            "policy",
            "starts",
            "resolved",
            "countered",
            "indomitable",
            "evasion",
            "downIncDead",
            "dead",
            "allStanding",
        ]
    ]
    for who, meta, records in zip(
        skulls.main.SEATS, index["groups"], batches, strict=True
    ):
        require(
            meta[0] == who and len(meta[1]) == 64 and meta[2] == encode_digest(records),
            "tampered fire screen",
        )
        remaining = iter(records)
        for policy in skulls.POLICIES:
            samples = [
                fire(q, next(remaining), seen) for q in skulls.requests(who, policy)
            ]
            table_rows.append(
                [who, policy, len(samples), *map(sum, zip(*samples, strict=True))]
            )
        require(next(remaining, None) is None, "extra panel")
    return table(table_rows)
