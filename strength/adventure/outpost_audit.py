"""Recalculate the outside checks and reject a broken continuation before scoring."""

from collections import Counter
from copy import deepcopy
from functools import lru_cache
from hashlib import sha256
from math import ceil

from . import burden_sheets as stock
from . import coord_audit, escape_map
from . import grid_policy as grid
from .field_profiles import require
from .validation import encode

IDS = ("wizard", "cleric", "warlock", "rogue")
SOUTH = "retreat-safe"
NORTH = "11a"
HERO = "rogue"


@lru_cache(maxsize=65536)
def roll(seed, size, *path):
    cap = 2**32 // size * size
    for attempt in range(10):
        n = int.from_bytes(
            sha256(encode(["outpost", seed, *path, attempt])).digest()[:4], "little"
        )
        if n < cap:
            return 1 + n % size
    raise ValueError("bad word sequence")


def prepare(b):
    q, p = b["q"], b["prefix"]
    require(
        b["rankEligible"] is False
        and p["known"] == (["51b"] if q["history"] == "tapestry" else []),
        "false portrait",
    )
    before = b["before"]
    crew = before["team"]
    sheets = p["member"]
    require(
        [a[:2] for a in crew]
        == [
            [i, c]
            for i, c in zip(IDS, ["Wizard", q["who"], "Warlock", "Rogue"], strict=True)
        ],
        "different party",
    )
    kit = stock.party(q["who"], "travel")
    for k, values in sheets.items():
        require(
            values["armor"] == (kit[k]["armor"] == "Plate Armor")
            and values["speed"] == (40 if kit[k]["cls"] == "Barbarian" else 30)
            and type(values["advantage"]) is bool
            and values["floor"] == (10 if k == "rogue" else 1),
            "stealth card",
        )
    require(
        sheets["rogue"]["modifier"] == 17 and set(sheets) == set(IDS), "wrong scout"
    )
    queue = iter(p["actions"])
    times = set()
    arsenal = {k: row[7].copy() for k, row in zip(IDS, crew, strict=True)}
    costs = []

    def action(t, id0, name, item=None):
        sec, owner, uid, kind, held = next(queue)
        require(
            (sec, owner, kind, held) == (t, id0, name, item), "wrong or missing action"
        )
        return uid

    def pay(t, id0, uid, name, lev):
        require(
            name in before["prepared"][IDS.index(id0)]
            and (t, id0) not in times
            and arsenal[id0][lev - 1] > 0,
            "forbidden spend",
        )
        times.add((t, id0))
        arsenal[id0][lev - 1] -= 1
        costs.append([uid, id0, t, lev, name])

    require(
        [i for i, k in b["preparation"]]
        == [i for i, cls, *_ in crew if cls == "Wizard"],
        "wrong Mage Armor",
    )
    for owner, key in b["preparation"]:
        pay(0, owner, key, "Mage Armor", 1)
    player = q["payer"]
    log = iter(p["timeline"])
    hides = iter(p["hide"])
    doors = iter(p["doors"])
    t = 0

    def mark(zone, extra=None):
        require(next(log) == [t, zone, extra or {}], "bad timeline " + zone)

    def boundary(name, kind):
        require(next(doors) == [t, name, kind], "door not handled")

    def conceal(leg):
        nonlocal t
        token = action(t, player, "outer-invisibility")
        rank = 5 if leg == 0 or player == "warlock" else 4
        charge = {"id": token, "at": t, "caster": player}
        if leg:
            charge["rank"] = rank
        if leg and "end" in p["screen"]:
            charge["end"] = p["screen"]["end"]
        require(p["screen" if leg else "veil"] == charge, "different veil")
        pay(t, player, token, "Invisibility", rank)
        t += 6
        assigned = IDS[:3] if leg else IDS
        waiting = list(assigned)
        for visit in range(1, q["windows"] + 1):
            for owner in list(waiting):
                uid = action(t, owner, "outer-hide")
                appearance = next(hides)
                cast = sheets[owner]
                ix = leg * 1000 + visit
                dice = [
                    roll(q["seed"], 20, "cover", owner, ix, j)
                    for j in range(1 + int(cast["armor"] != cast["advantage"]))
                ]
                total = (
                    max(cast["floor"], (min if cast["armor"] else max)(dice))
                    + cast["modifier"]
                )
                require(
                    appearance
                    == {
                        "at": t,
                        "id": owner,
                        "key": uid,
                        "attempt": ix,
                        "faces": dice,
                        "total": total,
                        "hidden": total >= 15,
                    },
                    "bad retry",
                )
                if total >= 15:
                    waiting.remove(owner)
            t += 6
            if not waiting:
                break
        return not waiting

    def stop(reason):
        require(p["reason"] == reason and p["at"] == t, "wrong outcome or clock")
        require(
            not any(next(q0, None) is not None for q0 in (queue, hides, doors, log)),
            "events after stop",
        )
        complete = reason == "entered"
        require(
            complete == ("post" in b)
            and costs == (b["prepaid"] if complete else b["paid"]),
            "unmatched payment",
        )
        end = b["begin"] if complete else p["end"]
        require(
            end["prepared"] == before["prepared"]
            and all(
                u[:7] == v[:7] and arsenal[u[0]] == v[7]
                for u, v in zip(crew, end["team"], strict=True)
            ),
            "restored resource or health",
        )
        return complete

    mark("staging-8")
    t += 6
    if not conceal(0):
        return stop("not-ready")
    pace = min(x["speed"] for x in sheets.values())
    for area, feet in q["approach"]:
        n = ceil(feet / pace)
        t += n * 6
        mark(area, {"feet": feet, "pace": pace, "steps": n})
        if area == "10b":
            require(
                p["perimeter"]
                == {
                    "at": t,
                    "masked": t < p["veil"]["at"] + 3600,
                    "quiet": not q["alarm"],
                    "skulls": 7,
                    "threat": "loud-at-gallery" if q["alarm"] else "on-sight",
                },
                "missed contact",
            )
            if q["alarm"] or not p["perimeter"]["masked"]:
                return stop("alert")
    require(t + 6 < p["veil"]["at"] + 3600, "no longer covered")
    boundary("11a-south", "close")
    t += 6
    mark("end-veil")
    action(t, HERO, "inventory:stow", "knife")
    t += 18
    require(
        p["fuel"][HERO]
        == {
            "action": action(t, HERO, "lamp"),
            "at": t,
            "until": t + 21600,
            "flasks": 6,
            "kind": "hooded",
        },
        "lost lantern",
    )
    t += 12
    action(t, HERO, "inventory:hold", "rogue-5")
    t += 6
    boundary("11a-north", "open")
    t += 6
    mark("11b-contact")
    hp = {"west": 94, "east": 94}
    require(len(p["shots"]) <= 20, "too many arrows")
    if q["guard"] == "withdraw":
        require(not p["shots"] and p["enemies"] == hp, "fired through total cover")
        return stop("guards-unseen")
    web = q["guard"] == "adapt"
    require(web == ("web" in p), "missing adaptive cast")
    saves = iter(p["web"]["turns"] if web else [])
    bound = set()
    for i, r in enumerate(p["shots"], 1):
        target = "west" if hp["west"] else "east"
        require(
            hp[target] > 0
            and r["target"] == target
            and r["hp"] == hp[target]
            and r["at"] == t
            and r["number"] == i
            and r["arrows"] == 20 - i,
            "guard already down or stale shot",
        )
        if web and i == 2:
            uid = action(t, "wizard", "outer-web")
            pay(t, "wizard", uid, "Web", 2)
            require(
                p["web"]["id"] == uid and p["web"]["at"] == t and p["web"]["dc"] == 19,
                "wrong Web",
            )
        dodge = q["guard"] in ("dodge", "adapt")
        if web and i >= 2:
            for id0, remaining in hp.items():
                if not remaining:
                    continue
                prior = id0 in bound
                die = roll(q["seed"], 20, "web", i, id0, "dex")
                save = (
                    die
                    if not prior
                    else min(die, roll(q["seed"], 20, "web", i, id0, "dis"))
                )
                struggle = (
                    roll(q["seed"], 20, "web", i, id0, "break")
                    if prior or save < 19
                    else None
                )
                if struggle and struggle + 4 < 19:
                    bound.add(id0)
                else:
                    bound.discard(id0)
                if target == id0:
                    dodge = struggle is None
                require(
                    next(saves)
                    == {
                        "n": i,
                        "who": id0,
                        "prior": prior,
                        "save": die,
                        "saveTotal": save,
                        "struggle": struggle,
                        "bound": id0 in bound,
                    },
                    "free evasion after escape",
                )
        require(
            r["aim"] == action(t, HERO, "take-aim")
            and r["shot"] == action(t, HERO, "shoot-guard")
            and r["dodge"] is dodge,
            "aim and attack",
        )
        dice = [
            roll(q["seed"], 20, "guard", i, target, "attack", j)
            for j in range(1 if dodge else 2)
        ]
        hit = max(dice) + 11 >= 19 + q["cover"]
        critical = 20 in dice
        dmg = [
            roll(q["seed"], 6, "guard", i, target, "piercing", j)
            for j in range((1 if dodge else 10) * (1 + critical) if hit else 0)
        ]
        base = sum(dmg) + 5 if hit else 0
        hp[target] = max(0, hp[target] - base // 2)
        require(
            (
                r["faces"],
                r["hit"],
                r["critical"],
                r["dice"],
                r["raw"],
                r["damage"],
                r["after"],
            )
            == (dice, hit, critical, dmg, base, base // 2, hp[target]),
            "bad guard damage",
        )
        t += 6
    require(hp == p["enemies"] and next(saves, None) is None, "guard mismatch")
    if any(hp.values()):
        require(len(p["shots"]) == 20, "dropped an opening")
        return stop("guards-spent")
    mark("11b-clear")
    if web:
        require(t == p["web"]["dismissed"] < p["web"]["at"] + 3600, "expired Web")
    action(t, HERO, "inventory:stow", "rogue-5")
    t += 12
    require(p["arrows"] == 20 - len(p["shots"]), "returned ammunition")
    boundary("11a-north", "left-open")
    t += ceil(q["stair"] / 30) * 6
    require(len(p["search"]) == 4, "incomplete sweep")
    for r, side in zip(p["search"], ("west", "north", "east", "south"), strict=True):
        t += 12
        face = roll(q["seed"], 20, "search", side)
        require(
            r
            == {
                "at": t,
                "key": action(t, HERO, "search-tile"),
                "side": side,
                "die": face,
                "modifier": 14,
                "floor": 10,
                "total": max(face, 10) + 14,
                "found": side == "east",
            }
            and t < p["fuel"][HERO]["until"],
            "unsupported discovery",
        )
        t += 6
    t += 12
    boundary("11c", "open")
    t += 6
    mark("reveal-11c")
    t += 12
    lamp = p["fuel"]["wizard"]
    require(
        lamp["action"] == action(t, "wizard", "lamp")
        and lamp["at"] == t
        and lamp["until"] == t + 21600
        and lamp["flasks"] == 9,
        "no second lamp",
    )
    t += 6
    action(t, HERO, "inventory:hold", "knife")
    t += 6
    require(lamp["off"] == action(t, "wizard", "extinguish"), "revealing light")
    t += 6
    if not conceal(1):
        return stop("south-not-ready")
    boundary("11a-south", "open")
    t += 6 * ceil(q["deploy"] / pace)
    require(p["screen"]["end"] == t < p["screen"]["at"] + 3600, "not covered")
    mark("turn-corner")
    t += 6
    require(lamp["relit"] == action(t, "wizard", "lamp"), "unlit pillar")
    t += 6
    boundary("13-west", "shut" if "gate" in q else "open")
    mark("inner")
    require(t == b["epoch"] < 28800 and p["spells"] == costs, "reset on admission")
    return stop("entered")


def geometry(mode, key, b):
    q = b["q"]
    grid.consistent(q["grid"] == mode, "wrong grid")
    route, distance, doors = escape_map.search(mode, (1, -3), -4, "11a")
    travel = escape_map.duration(route, mode, -4, False, "dash")
    escape_map.review(
        mode, (-4, (1, -3), "11a", False, "dash"), (route, distance, doors, travel)
    )
    grid.consistent(
        len(travel) == 1
        and q["route11"] == [10, distance - 10]
        and travel[0][1] == distance,
        "inconsistent route to the annex",
    )
    # Predeclared approach to the firing line. Use the near occupied
    # square of each Huge guard. Neither can cross the 11b boundary.
    for shot in b["prefix"]["shots"]:
        src = (-5, 2)
        gx = -5 if shot["target"] == "west" else -4
        dx, dy = abs(gx - src[0]), abs(-1 - src[1])
        d = 5 * (max(dx, dy) + (min(dx, dy) // 2 if mode == "alternating" else 0))
        grid.consistent(d == 15 and 10 < d <= 30 and d <= 80, "reach or shooting ray")
    if "post" not in b:
        return
    if "gate" in q:
        threshold(b)
    north_steps(b)
    hall = escape_map.search(mode, (1, -3), -4, "rally")[1]
    grid.consistent(hall <= 500, "unreachable rally")
    if b["afterPaid"]:
        grid.consistent(
            set(b["sites"].values()) <= {NORTH, SOUTH, "11c", "passage-11c"},
            "unseen rooms",
        )


def north_steps(b):
    route = b["q"]["route11"]
    legs = ("11c", "passage-11c")
    events = [e for e in b["effects"] if e["type"] == "aid-route" and e["id"] == HERO]
    if not events:
        return {}
    turns = {
        e["round"]: e
        for e in b["effects"]
        if e.get("id") == HERO and e["type"] == "pc-turn"
    }
    actions = {t: [o[3] for o in b["orders"] if o[:2] == [t, HERO]] for t in turns}
    bonus = [e for e in b["effects"] if e["type"] == "cunning-dash" and e["id"] == HERO]
    require(len(bonus) == 1, "unproved dash")
    k = bonus[0]
    t = k["round"]
    require(
        k["feet"] == 30
        and k["prior"] == turns[t]["feet"] in (15, 30)
        and k["available"] == 30 + k["prior"]
        and k["disengaged"]
        and not k["remaining"]
        and actions[t][:2] == ["withdraw-disengage", "cunning-dash"],
        "bad Cunning Action",
    )
    spent = Counter()
    pos = 0
    edge = 0
    translated = {}
    view = 0
    for e in events:
        n = e["round"]
        available = (
            turns[n]["feet"]
            + 30 * (int("withdraw-dash" in actions[n]) + int(n == t))
            - spent[n]
        )
        grid.consistent(
            edge < 2
            and e["room"] == legs[edge]
            and e["old"] == pos
            and e["feet"] == route[edge]
            and e["available"] == available
            and e["spent"] == min(route[edge] - pos, available) > 0
            and e.get("target") is None,
            "wrong northern movement",
        )
        pos += e["spent"]
        spent[n] += e["spent"]
        grid.consistent(e["reached"] == (pos == route[edge]), "stale threshold")
        # Supply old local checkers with two 20 ft accounting legs. The
        # independently charged map, times, actors and arrival do not change.
        new = 20 if e["reached"] else 20 - (route[edge] - pos)
        require(0 <= view < new <= 20, "cannot represent a partial leg")
        translated[id(e)] = {
            **e,
            "feet": 20,
            "old": view,
            "spent": new - view,
            "available": max(new - view, available),
        }
        view = new
        if e["reached"]:
            edge += 1
            pos = 0
            view = 0
    require(edge == 2 and b["sites"][HERO] == NORTH, "lost northern arrival")
    return translated


def threshold(b):
    from . import passage_audit

    q = b["q"]
    hold = q["hold"]
    require(
        q["memory"] == "51b" and not b["reports"] and not b["contact"],
        "unregistered outside information",
    )
    require(
        hold == {"now": 0, "inside": 0, "one": 1, "two": 2, "after": 2}[q["gate"]],
        "different planned wait",
    )
    slots = [e for e in b["effects"] if e["type"] == "initiative-dice"]
    for j, e in enumerate(slots):
        t, i = divmod(j, 6)
        require(
            e["round"] == t
            and e["id"] == passage_audit.ORDER[i]
            and e["slot"] == passage_audit.slot(q["seed"], t, e["id"]),
            "changed initiative",
        )
    doors = [e for e in b["effects"] if e["type"] == "threshold"]
    require([e["id"] for e in doors] == list(IDS[:3]), "wrong crossing order")
    walks = [o for o in b["orders"] if o[3] == "cross-door"]
    for e, o in zip(doors, walks, strict=True):
        k = e["id"]
        speed = b["prefix"]["member"][k]["speed"]
        require(
            e["prior"] == speed
            and e["opened"] == (k == "wizard")
            and e["used"] == 10
            and e["at"] == hold * 6
            and o == [hold, k, e["action"], "cross-door", None, 0],
            "free entrance",
        )
        before = [r for r in b["orders"] if r[1] == k and r[0] < hold]
        require(
            [r[0] for r in before] == list(range(hold))
            and all(r[3] == "life-dodge" for r in before),
            "acted through closed door",
        )
        moves = [
            v
            for v in b["effects"]
            if v.get("id") == k and v["round"] == hold and v["type"] == "aid-route"
        ]
        if moves:
            grid.consistent(
                moves[0]["available"] <= speed - 10, "moved without paying ingress"
            )
    for e in b["effects"]:
        if e["round"] < hold:
            require(
                e["type"]
                not in ("notice", "mage-spell", "shield-response", "aid-route")
                and (
                    e["type"] != "enemy-turn"
                    or e.get("choice", {}).get("move", "wait") == "wait"
                ),
                "enemy acted before sight",
            )
    for w in b["windows"]:
        v = w["evidence"]
        require(
            hold <= v["round"] < 2
            and v["order"] == "private"
            and v["plan"] == q["coord"]
            and v["clue"] == "none"
            and v["brief"] is True
            and coord_audit.step(v) == w["next"],
            "false window",
        )
    require(
        len(b["sightings"])
        and all(
            v[2] == "11c" and bool(v[4]) == (v[3] != "destroyed")
            for v in b["sightings"]
        ),
        "missing subject",
    )


def inner(b, draws, counts):
    # Independent pre-entry verification above. The previous inventory
    # audit starts at t=6 and includes the full quiver. Translate only its
    # input view, never the live equipment, HP, timing, or charge ledger.
    delta = b["epoch"] - 6
    sheets = deepcopy(b["before"])
    for row in b["prepaid"]:
        _, owner, _t, rank, spell = row
        if spell != "Mage Armor":
            sheets["team"][IDS.index(owner)][7][rank - 1] -= 1

    def gear(entries):
        r = deepcopy(entries)
        require(r[3]["id"] == HERO, "wrong quiver")
        r[3]["mass"] += len(b["prefix"]["shots"]) * 5
        return r

    shifts = north_steps(b)
    effects = []
    for e in b["effects"]:
        v = e
        if e["type"] == "shield-response":
            v = {**e, "time": e["time"] - delta}
        if e["type"] == "aid-route" and e["id"] == HERO:
            # Only after verifying the actual two lengths, turn cost and
            # uninterrupted passage. The old validator has two 20ft edges.
            v = shifts[id(e)]
        effects.append(v)
    w = b["withdrawal"]
    horizon = 42 if b["q"].get("gate") == "after" else 30
    require(w["deadline"] == horizon, "changed deadline")
    arrivals = [r for r in w["arrivals"] if r["at"] < horizon]
    require(
        len(arrivals) == len({z["id"] for z in arrivals})
        and w["all"] == (len(arrivals) == 4),
        "unfunded exit",
    )
    data = {
        **b,
        "before": sheets,
        "epoch": 6,
        "effects": effects,
        "withdrawal": {**w, "arrivals": arrivals},
        "prepaid": [r for r in b["prepaid"] if r[-1] == "Mage Armor"],
        "initialEquipment": gear(b["initialEquipment"]),
        "endingEquipment": gear(b["endingEquipment"]),
        "dropped": [[name, at - delta, items] for name, at, items in b["dropped"]],
    }
    for event in b["effects"]:
        if event["type"] == "aid-heal":
            require(
                all((z[0] == HERO) == (event["id"] == HERO) for z in event["portions"]),
                "healing across rooms",
            )
        if event["type"] in ("aid-check", "aid-lift"):
            require(
                (event["id"] == HERO) == (event["target"] == HERO),
                "cross-room assistance",
            )
    actions = b["orders"]
    has_fast = any(e["type"] == "cunning-dash" for e in effects)

    def filtered(ords):
        return [
            [t, id0, key, "withdraw-dash", dest, level]
            if action == "cunning-dash"
            else [t, id0, key, action, dest, level]
            for t, id0, key, action, dest, level in ords
            if action != "cross-door"
            and not (has_fast and id0 == HERO and action == "withdraw-disengage")
        ]

    data["orders"] = filtered(actions)
    if b["probed"]:
        data["probed"] = {
            **b["probed"],
            "prior": len(filtered(actions[: b["probed"]["prior"]])),
        }
    if "gate" in b["q"]:
        from . import signs_audit
        from . import signs_workshop as workshop

        # The old intervention tag asked if a third standing adversary
        # was present. A later entrant may still be outside. Keep real
        # notices, rolls and payments, and independently check the tag.
        probe = b["probed"]
        if probe and probe["turn"] == b["q"]["hold"]:
            at = probe["prior"]
            attempt = b["orders"][at]
            require(
                attempt[1] == "cleric"
                and attempt[3] == "dispel-pillar"
                and probe["noticed"]
                and len(probe["history"]) == 64
                and any(
                    o[1] == "warlock" and o[3] == "cross-door"
                    for o in b["orders"][at + 1 :]
                ),
                "stale probe",
            )
            for e in b["effects"]:
                if (
                    e["type"] == "notice"
                    and e["id"] == "cleric"
                    and e["round"] == probe["turn"]
                ):
                    require(
                        e["notice"]["witnessedCasualty"]
                        and not e["notice"]["anotherThreat"],
                        "actor behind wall",
                    )
            data["probed"] = None
        workshop.check_recon(
            {**data, "effects": [e for e in effects if e["type"] != "initiative-dice"]},
            "hunch",
        )
        delayed = horizon == 42
        result, _, _ = signs_audit.record(
            relative(data) if delayed else data, "guard", "hit", "column"
        )
        swings = (
            {(t + 2, *rest): v for (t, *rest), v in result[-1].items()}
            if delayed
            else result[-1]
        )
        workshop.observed(data, swings, draws, counts)
        return result[:4]
    return coord_audit.audit(data, draws, counts)


def followup(b):
    raw = b["post"]
    sites = dict(b["sites"])
    crew = {v[0]: deepcopy(v) for v in b["end"]}
    require(set(sites) == set(IDS) and raw["before"] == sites, "changed rooms")
    for id0, spot in sites.items():
        expected = NORTH if id0 == HERO else SOUTH
        require(
            spot == (expected if b["loc"][id0] == SOUTH else b["loc"][id0]),
            "unearned assembly",
        )
    eligible = all(
        sites[k] == SOUTH and not crew[k][3] and (crew[k][2] > 0 or crew[k][4])
        for k in IDS[:-1]
    )
    require(raw["eligible"] == eligible, "omniscient departure")
    payments = []
    used = set()
    if eligible:
        start = max(b["epoch"] + 24, b["epoch"] + b["at"] + 6)
        require(raw["departure"] == start, "not a fresh turn")
        casters = [
            k
            for k in IDS[:-1]
            if crew[k][2] > 0
            and "Dimension Door" in b["begin"]["prepared"][IDS.index(k)]
            and any(crew[k][7][3:])
        ]
        require(raw["casters"] == casters, "ineligible shuttle")
        now = start
    else:
        require(not raw["spent"] and not raw["completed"], "missing travelers")
    for t, key, id0, act, target, rank, *rest in raw["spent"]:
        spell = "Cure Wounds" if act == "care" else "Dimension Door"
        slots = crew[id0][7]
        require(
            (t, id0) not in used
            and t in (now, now + 6)
            and crew[id0][2] > 0
            and target in IDS
            and spell in b["begin"]["prepared"][IDS.index(id0)]
            and rank
            == next(
                (
                    i + 1
                    for i, v in enumerate(slots)
                    if v and i >= (0 if act == "care" else 3)
                ),
                None,
            ),
            "wrong relief cost",
        )
        used.add((t, id0))
        now = t
        require(sites[id0] == sites[target], "absent passenger")
        if act == "care":
            dice, mod, gained = rest
            require(
                sites[target] == NORTH
                and crew[target][2] == 0
                and not crew[target][3]
                and dice
                == [
                    roll(b["q"]["seed"], 8, "after", id0, target, j)
                    for j in range(2 * rank)
                ]
                and gained
                == min(sum(dice) + mod, b["before"]["team"][IDS.index(target)][2]),
                "unsupported cure",
            )
            crew[target][2:7] = [gained, False, False, 0, 0]
        else:
            require(
                not rest
                and target != HERO
                and crew[target][2] > 0
                and (
                    (act == "go" and sites[id0] == SOUTH)
                    or (act == "back" and sites[id0] == NORTH and id0 == target)
                ),
                "invalid shuttle",
            )
            sites[id0] = sites[target] = NORTH if act == "go" else SOUTH
        slots[rank - 1] -= 1
        payments.append([key, id0, t, rank, spell])
    require(
        b["afterPaid"] == payments
        and sites == raw["after"]
        and list(crew.values()) == b["final"],
        "reset after contact",
    )
    together = all(sites[k] == NORTH and not crew[k][3] for k in IDS)
    require(
        together == raw["completed"]
        and (
            not together
            or raw["meeting"]
            == max(t for k, id0, t, rank, name in payments if name == "Dimension Door")
        ),
        "false meeting",
    )


def inspect(b, draws, checks):
    geometry(b["q"]["grid"], None, b)
    followup(b)
    return inner(b, draws, checks)


def relative(record):
    # Cross-check the original five-turn validator on the five turns
    # starting at the doorway. The real earlier actions, initiative and
    # damage are checked separately and remain in the only scored record.
    v = deepcopy(record)
    early = [o for o in v["orders"] if o[0] < 2]
    require(
        not v["probed"]
        and all(o[3] in ("life-dodge", "dagger-body") and not o[-1] for o in early)
        and not any(e["at"] < 12 for e in v["checks"])
        and not any(p[2] < 12 for p in v["paid"]),
        "changed early payment",
    )
    v["orders"] = [[t - 2, *r] for t, *r in v["orders"] if t >= 2]
    v["effects"] = [e for e in v["effects"] if e["round"] >= 2]
    for row in v["effects"]:
        row["round"] -= 2
        row["at"] -= 12
        if row["type"] == "shield-response":
            row["time"] -= 12
    v["at"] -= 12
    v["goal"]["at"] -= 12
    v["freedom"]["at"] -= 12
    for c in v["checks"]:
        c["at"] -= 12
    for p in v["paid"]:
        p[2] -= 12
    for r in v["reactions"]:
        r[-1] -= 12
    for a in v["dropped"]:
        a[1] -= 12
    for a in v["withdrawal"]["arrivals"]:
        a["at"] -= 12
    for key in ("end", "deadline", "workshopDisabledAt"):
        if v["withdrawal"][key] is not None:
            v["withdrawal"][key] -= 12
    require(v["withdrawal"]["deadline"] == 30, "wrong frame")
    return v


def same_prefix(first, second):
    require(
        first["q"]["gate"] == "two"
        and second["q"]["gate"] == "after"
        and {**first["q"], "gate": "after"} == second["q"]
        and first["prefix"] == second["prefix"]
        and first["before"] == second["before"]
        and first["begin"] == second["begin"],
        "different outside campaign",
    )
    for key in ("effects", "orders"):

        def lead(r, key=key):
            return [e for e in r[key] if (e[0] if key == "orders" else e["round"]) < 2]

        require(lead(first) == lead(second), "different prior attack")
