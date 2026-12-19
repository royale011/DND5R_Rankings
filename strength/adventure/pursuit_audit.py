"""Reconstruct clocks, real expenses and movement before comparing a single score."""

from collections import Counter
from math import ceil

from . import grid_policy as grid
from . import outpost_audit as prev
from . import outpost_trials, passage_audit
from .field_profiles import require

IDS = prev.IDS
NORTH = prev.NORTH
SOUTH = prev.SOUTH
MAGE = "Trobriand"
SHELL = "ordinary-shell"


def origins(orders, events, comparison=False):
    attempts = [
        6 * o[0]
        for o in orders
        if o[3] in ("dagger-body", "dagger-pillar", "dispel-pillar", "dispel-shell")
    ]
    doors = [x["at"] for x in events if x["type"] == "threshold" and x.get("opened")]
    clashes = [
        x["at"]
        for x in events
        if x["type"] == "workshop-contact"
        or (
            x["type"] == "enemy-turn"
            and x.get("choice", {}).get("move")
            in ("Sword", "Poison Breath", "approach")
        )
    ]
    facts = {
        k: min(v)
        for k, v in [
            ("hostile", attempts),
            ("gate", doors),
            ("engaged", doors + clashes),
        ]
        if v
    }
    start = (
        facts.get("gate")
        if comparison
        else min((facts[k] for k in ("hostile", "engaged") if k in facts), default=None)
    )
    return {**facts, "start": start, "deadline": None if start is None else start + 30}


def clock(b):
    q = b["q"]
    epoch = b["epoch"]
    facts = origins(b["orders"], b["effects"], q["clock"] == "gate")
    end = facts["deadline"]
    require(
        end
        and b["watch"] == {k: t + epoch for k, t in facts.items()}
        and end == b["withdrawal"]["deadline"] == 6 * q["limit"]
        and facts["gate"] == q["hold"] * 6,
        "wrong clock",
    )
    require(
        len(b["sightings"]) > 0 and not b["reports"] and not b["contact"], "silent team"
    )
    turns = [e for e in b["effects"] if e["type"] == "initiative-dice"]
    ring = q["initiative"]
    require(
        turns and len(turns) <= 72 and set(ring) == set(passage_audit.ORDER),
        "unpaid window",
    )
    for i, e in enumerate(turns):
        t, j = divmod(i, 6)
        who = ring[j]
        require(
            e["round"] == t
            and e["at"] == 6 * t
            and e["id"] == who
            and e["slot"] == passage_audit.slot(q["seed"], t, who),
            "different dice",
        )
    if ring != list(passage_audit.ORDER):
        require(
            [e["id"] for e in b["effects"] if e["type"] == "threshold"] == list(IDS[:3])
            and all(
                e["at"] >= facts["gate"] or not e.get("attacks") for e in b["effects"]
            ),
            "early attack",
        )
    g = b["goal"]
    require(
        g["at"] == min(b["at"], end) and b["withdrawal"]["end"] == b["at"],
        "wrong endpoint",
    )
    stopped = min((r["at"] for r in b["checks"] if r["success"]), default=None)
    require(
        stopped == b["withdrawal"]["workshopDisabledAt"]
        and g["disabled"] == (stopped is not None and stopped < end),
        "misdated suppression",
    )
    return end


def prefix(b, reference):
    q = b["q"]
    p = b["prefix"]
    old = reference["prefix"]
    require(
        not b["rankEligible"]
        and q["history"] == "tapestry"
        and b["before"] == reference["before"]
        and p["known"] == ["51b"]
        and all(p[k] == old[k] for k in ("veil", "perimeter", "member")),
        "stale briefing",
    )
    trigger = q.get("investigate", False)
    hush = q.get("hush", False) and "Silence" in b["before"]["prepared"][1]
    dt = 6 * int(hush)
    start = old["doors"][1][0]
    if trigger:
        a = p["alert"]
        faces = [prev.roll(q["seed"], 6, "audible-11a", i) for i in range(2)]
        require(
            a["distanceRoll"] == faces
            and a["leader"] == a["within"] == 40
            and a["from"] == start
            and a["guardSound"] == (50 if q["loud"] else 10)
            and ("silence" in a) == hush,
            "foreign alert",
        )
        if hush:
            z = a["silence"]
            require(
                z["at"] == start
                and 0 < z["end"] - z["at"] <= 600
                and [z["action"], "cleric", start, 2, "Silence"]
                in (b.get("prepaid") or b["paid"]),
                "invalid ward",
            )
        heard = sum(faces) * (10 if hush else a["guardSound"]) >= 80
        first = start + (0 if hush else 6) if heard else None
        require(a["first"] == first and heard == ("volley" in b), "scouted unseen team")
        if heard:
            require(
                a["open"] == first + 12 == p["at"]
                and len(p["shots"]) == (0 if hush else 2)
                and p["reason"] == "skulls-in-11a",
                "free opening",
            )
    for v, w in zip(p["shots"], old["shots"][: len(p["shots"])], strict=True):
        require(
            {**w, "at": w["at"] + dt, "aim": v["aim"], "shot": v["shot"]} == v,
            "changed guard sequence",
        )
    if "volley" in b:
        require(p["arrows"] == 20 - len(p["shots"]), "free arrows")
        return
    require(
        len(p["shots"]) == len(old["shots"])
        and p["enemies"] == {"west": 0, "east": 0}
        and all(y["total"] >= 20 for y in p["search"])
        and p["reason"] == "entered",
        "bypassed sentry",
    )
    linked = q["method"] in ("linked", "rally")
    mass = 25 if linked else 0
    require("shard" in p if linked else "shard" not in p, "unearned link")
    require(
        b["initialEquipment"][0]["mass"]
        == reference["initialEquipment"][0]["mass"] + mass
        <= 12000,
        "free weight",
    )
    deploy = old["screen"]["at"] + dt
    if linked:
        require(
            p["shard"]
            == {
                "at": deploy + 12,
                "name": "11a-bench",
                "carrier": "wizard",
                "mass": 25,
            },
            "false token",
        )
        deploy += 18
    turns = ceil(q["deploy"] / 30)
    if q["border"]:
        v = p["border"]
        require(
            "screen" not in p
            and v["group"] == list(IDS[:3])
            and v["visibility"] == 30
            and v["at"] == deploy
            and v["end"] == deploy + 6 * (1 + turns)
            and [v["id"], "wizard", deploy, 8, "Etherealness"] in b["prepaid"],
            "unpaid crossing",
        )
        expected = v["end"] + 12
    else:
        s = p["screen"]
        require(
            s["at"] == deploy
            and s["rank"] == 5
            and s["caster"] == "warlock"
            and s["end"] < s["at"] + 3600,
            "no veil",
        )
        before = old["doors"][-2][0] + dt + 18 * linked
        require(
            p["doors"][-3:-1]
            == [[before, "11a-south", k] for k in ("open", "close-behind")],
            "forgot rear door",
        )
        require(
            [r["faces"] for r in p["hide"]] == [r["faces"] for r in old["hide"]],
            "false stealth",
        )
        expected = before + 6 * turns + 12
    require(
        expected == p["at"] == b["epoch"]
        and p["doors"][-1] == [expected, "13-east" if q["east"] else "13-west", "shut"],
        "changed route clock",
    )
    require(
        expected < p["fuel"]["wizard"]["until"]
        and expected < p["fuel"]["rogue"]["until"]
        and p["spells"] == b["prepaid"],
        "missing equipment",
    )


def expenses(b):
    book = {i: row[7].copy() for i, row in zip(IDS, b["before"]["team"], strict=True)}

    def pay(owner, rank, spell):
        require(
            spell in b["before"]["prepared"][IDS.index(owner)]
            and rank > 0
            and len(book[owner]) >= rank
            and book[owner][rank - 1] > 0,
            "free or unprepared spell",
        )
        book[owner][rank - 1] -= 1

    for _, i, _, r, s in b["prepaid"]:
        pay(i, r, s)
    require(
        list(book.values()) == [v[7] for v in b["begin"]["team"]],
        "stale slots at entry",
    )
    orders = {o[2]: o for o in b["orders"]}
    blocked = {r[0] for r in b["reactions"] if r[2] == "countered"}
    spent = set()
    for k, i, t, r, s in b["paid"]:
        if i == MAGE:
            continue
        require(
            k in orders
            and k not in blocked
            and (t, i) not in spent
            and orders[k][0] * 6 == t
            and orders[k][1] == i
            and orders[k][5] == r,
            "free retry or duplicate payment",
        )
        spent.add((t, i))
        pay(i, r, s)
    for e in b["effects"]:
        if e["type"] == "shield-response" and e["paid"]:
            pay(e["id"], e["paid"], "Shield")
    require(
        list(book.values()) == [v[7] for v in b["end"]]
        and b["end"] == b["final"]
        and not b["afterPaid"],
        "final expenses",
    )
    slots = [4, 3, 3, 3, 3, 1, 1, 1, 1]
    reactions = set()
    windows = set()
    for cast in b["expenditure"]:
        turn = cast["turn"]
        n = cast["rank"]
        require(cast["at"] == b["epoch"] + 6 * turn["round"], "enemy spell misdated")
        if cast["channel"] == "reaction":
            require(
                turn["ownRound"] not in reactions and cast["spell"] == "Counterspell",
                "reaction twice",
            )
            reactions.add(turn["ownRound"])
        if n:
            key = turn["round"], turn["owner"]
            slots[n - 1] -= 1
            require(
                key not in windows and slots[n - 1] == cast["remaining"] >= 0,
                "reset at transfer",
            )
            windows.add(key)
    require(slots == b["finishState"]["slots"], "wrong final mage slots")
    paid = {(k, s) for k, _, _, _, s in b["paid"]}
    for _, i, k, act, _, r in b["orders"]:
        if act in ("linked-return", "corner-pair"):
            spell = "Teleport" if act == "linked-return" else "Dimension Door"
            if spell == "Teleport":
                require(
                    "shard" in b["prefix"] and i == "wizard" and r >= 7,
                    "no qualifying scrap",
                )
            require(((k, spell) in paid) == (k not in blocked), "ghost spell")


def geometry(mode, key, b):
    q = b["q"]
    grid.consistent(
        q["grid"] == mode and q["route11"] == outpost_trials.route(mode), "route drift"
    )
    if "volley" in b:
        grid.consistent(
            b["prefix"]["alert"]["leader"] <= 40
            and b["prefix"]["alert"]["within"] <= 60,
            "alert lane",
        )
        return
    if q["initiative"] == list(passage_audit.ORDER):
        prev.threshold(b)
    grid.consistent(
        q["deploy"] == 110 + 20 * q["east"]
        and q["tail"] == 20 + 20 * q["east"]
        and q["pillar"] == ("pillar-east" if q["east"] else "pillar-west"),
        "moved pillar",
    )
    arrivals = {i: [] for i in IDS}
    for e in b["withdrawal"]["arrivals"]:
        arrivals[e["id"]].append(e)
    for i, trail in arrivals.items():
        require(len(trail) <= 2, "two arrivals on one leg")
        for e in trail:
            require(
                e["from"] in ("passage-11c", "passage-13", "13", SOUTH),
                "unbound movement",
            )
        if len(trail) == 2:
            require(
                [e["from"] for e in trail] == ["passage-13", SOUTH]
                and trail[0]["at"] <= trail[1]["at"],
                "double counting",
            )
    for t, i, k, act, target, rank in b["orders"]:
        if act not in ("linked-return", "corner-pair"):
            continue
        party = set(IDS[:3]) if act == "linked-return" else {i, target}
        if any(r[0] == k and r[2] == "countered" for r in b["reactions"]):
            party = set()
        manifested = [
            (who, e) for who, z in arrivals.items() for e in z if e["actionId"] == k
        ]
        require(
            party == {who for who, _ in manifested}
            and len(party) == len(manifested)
            and all(
                e["at"] == 6 * t
                and (e["from"] == SOUTH or e["from"] == "13" and act == "linked-return")
                for _, e in manifested
            ),
            "unpaid rider",
        )
        grid.consistent(
            not manifested or len({e["from"] for _, e in manifested}) == 1,
            "cross-room lift",
        )
    order = {}
    for t, i, _, act, *_ in b["orders"]:
        order.setdefault((t, i), []).append(act)
    spent = Counter()
    turn = {}
    saw = False
    last = 0
    total = 0
    chased = False
    position = dict.fromkeys(IDS, 0)
    for e in b["effects"]:
        kind = e["type"]
        uid = e.get("id")
        pair = e["round"], uid
        require(e["at"] == e["round"] * 6, "wrong time")
        if kind == "threshold":
            grid.consistent(
                e["used"] == 10 and e["prior"] >= e["used"], "invalid ingress"
            )
            spent[pair] += e["used"]
        if kind == "pc-turn":
            turn[pair] = e["feet"]
        if kind == "last-sight":
            require(uid != "rogue" and e["corner"] == 20, "unknown direction")
            saw = True
        if kind == "panel":
            chased = e["observedNorth"]
        if kind == "aid-route":
            leg = e["room"]
            length = {
                "11c": 10,
                "passage-11c": q["route11"][1],
                "13": 20,
                "passage-13": q["tail"],
            }[leg]
            before = position[uid]
            available = (
                turn[pair]
                + q_speed(b, uid)
                * sum(
                    a in ("withdraw-dash", "cunning-dash", "surge-dash")
                    for a in order[pair]
                )
                - spent[pair]
            )
            grid.consistent(
                e["feet"] == length
                and before == e["old"]
                and 0 < e["spent"] <= e["available"] <= available
                and e["spent"] == min(length - before, e["available"] // 5 * 5)
                and e["reached"] == (e["spent"] + before == length),
                "step, clock or door",
            )
            position[uid] = 0 if e["reached"] else before + e["spent"]
            if e.get("target"):
                position[e["target"]] = position[uid]
            spent[pair] += e["spent"]
        if kind == "pursuit":
            require(
                saw
                and e["actor"] == SHELL
                and q["chase"]
                and b["withdrawal"]["workshopDisabledAt"] is not None
                and b["withdrawal"]["workshopDisabledAt"] <= e["at"],
                "no magical remote pursuit",
            )
            extra = 5 * int(q["narrow"] and e["from"] <= 15 < e["front"])
            grid.consistent(
                e["front"] >= e["from"] >= last
                and e["extra"] == extra
                and e["used"] == e["front"] - e["from"] + extra
                and e["used"] + e["approach"] <= 30
                and e["sight"] == (e["front"] >= 20),
                "impossible shell stride",
            )
            last = e["front"]
            if e.get("strike"):
                grid.consistent(
                    e["sight"]
                    and e["reach"] == max(5, e["seenAt"] - last) <= 10
                    and 20 <= e["seenAt"] <= 20 + q["tail"]
                    and 1 <= len(e["attacks"]) <= 2,
                    "blind or long strike",
                )
            for a in e["attacks"]:
                require(
                    a["id"] == uid
                    and a["bonus"] == 13
                    and a["hit"]
                    == (
                        a["face"] == 20 or a["face"] != 1 and a["face"] + 13 >= a["ac"]
                    ),
                    "phantom hit",
                )
                require(
                    len(a["damageDice"]) == (3 + 3 * a["critical"]) * a["hit"]
                    and all(1 <= d <= 10 for d in a["damageDice"]),
                    "wrong sword",
                )
        if kind == "north":
            r = e["pace"]
            grid.consistent(
                chased
                and total == r["at"]
                and total + r["spent"] == e["offset"]
                and 0 <= r["spent"] <= r["allowance"] <= 30,
                "mage stride",
            )
            total = e["offset"]
            if e["rank"]:
                grid.consistent(
                    r["sees"] and r["feet"] <= 30 and total >= 10, "blind spell"
                )
                require(
                    any(
                        v["actionId"] == "track-blight-" + str(e["round"])
                        and v["spell"] == "Blight"
                        and v["rank"] == e["rank"]
                        and v["form"] == "body"
                        for v in b["expenditure"]
                    ),
                    "free follow-up",
                )
                hit = e["effect"]
                require(
                    len(hit["faces"]) == e["rank"] + 4
                    and sum(hit["faces"]) == hit["total"]
                    and hit["targets"][0]["id"] == "rogue",
                    "wrong spell",
                )
    for ident, loc in zip(IDS, b["goal"]["local"]["sites"], strict=True):
        seen = [
            a["from"] for a in arrivals[ident] if a["at"] < b["withdrawal"]["deadline"]
        ]
        require(
            bool(seen) == (loc in (SOUTH, NORTH))
            and (not seen or (loc == SOUTH) == (seen[-1] == "passage-13")),
            "incorrect endpoint",
        )
    grid.consistent(
        all(v["target"] == q["pillar"] for v in b["checks"]), "target mismatch"
    )


def q_speed(b, uid):
    return b["prefix"]["member"][uid]["speed"]


def volley(b):
    q = b["q"]
    z = b["volley"]
    require(
        len(z["log"]) == 6
        and q["who"] in ("Cleric", "Ref")
        and z["pre"]["prepared"] == b["before"]["prepared"],
        "unearned volley",
    )
    team = [v[:7] + [list(v[7])] for v in b["before"]["team"]]
    for key, i, t, rank, name in b["paid"]:
        require(name in b["before"]["prepared"][IDS.index(i)], "no exterior spell")
        team[IDS.index(i)][7][rank - 1] -= 1
    require(z["pre"]["team"] == team and team[2][7][4] == 3, "reset after alert")
    reactions = ["wizard", "warlock"]
    for j, cast in enumerate(z["log"]):

        def roll(s, *k, j=j):
            return prev.roll(q["seed"], s, "flameskulls", j, *k)

        require(j == cast["i"], "missing skull")
        if reactions:
            pc = reactions.pop(0)
            rank = 3 if pc == "wizard" else 5
            faces = [roll(20, "resist", n) for n in range(2)]
            cancel = max(faces) + 2 < 19
            require(
                cast["reply"]
                == {"id": pc, "rolls": faces, "dc": 19, "rank": rank, "cancel": cancel}
                and cast["slotSpent"] != cancel,
                "invalid response",
            )
            team[IDS.index(pc)][7][rank - 1] -= 1
            if cancel:
                continue
        else:
            require(cast["reply"] is None and cast["slotSpent"], "extra response")
        dice = [roll(6, "area", k) for k in range(8)]
        require(dice == cast["dice"] and sum(dice) == cast["sum"], "different area")
        wounds = iter(cast["wounds"])
        for a, mod in zip(team, [3, 2, 2, 11], strict=True):
            if a[3]:
                continue
            h = next(wounds)
            require(
                h["id"] == a[0] and a[2] == h["prev"] and mod == h["mod"],
                "invalid participant",
            )
            ok = a[2] > 0 and roll(20, "save", a[0], 0) + mod >= 13
            amount = sum(dice) // (2 if ok else 1)
            if a[0] == "rogue" and a[2]:
                amount = 0 if ok else amount // 2
            if a[2]:
                a[2] = max(0, a[2] - amount)
            elif amount:
                a[5] += 1
                if a[5] >= 3:
                    a[3] = True
            require(
                h["ok"] == ok and h["amount"] == amount and h["after"] == a[2],
                "wrong damage",
            )
        require(next(wounds, None) is None, "extra target")
    require(team == z["after"] == b["prefix"]["end"]["team"], "volley state reset")


def common(b, draws, counts):
    def check(key, value):
        k = (b["q"]["seed"], *key)
        if k in draws:
            require(draws[k] == value, "same opportunity, different roll " + str(key))
            counts[key[0]] += 1
        draws[k] = value

    for r in b.get("checks", []):
        check(("check", r["at"], r["actor"]), r["face"])
        require(
            r["total"] == r["face"] + r["modifier"]
            and r["success"] == (r["total"] >= 19),
            "wrong dispel",
        )
    owner = None
    for e in b.get("effects", []):
        if e["type"] == "initiative-dice":
            owner = e["id"]
        if e["type"] == "vessel-test":
            for field in ("faces", "extra"):
                for ix, v in enumerate(e[field]):
                    check((field, e["at"], ix), v)
        if e["type"] == "pursuit":
            for i, s in enumerate(e["attacks"]):
                for field in ("faces", "damageDice"):
                    for j, v in enumerate(s[field]):
                        check(("sword", e["at"], owner, s["id"], i, field, j), v)
        if e["type"] == "north" and e["effect"]:
            for ix, v in enumerate(e["effect"]["faces"]):
                check(("blight", e["at"], ix), v)
