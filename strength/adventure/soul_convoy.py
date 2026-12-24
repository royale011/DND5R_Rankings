"""Transport after a paid call. No mass disappears and lifting is not ordinary carrying."""

import ast
from dataclasses import dataclass
from functools import lru_cache
from math import ceil

from . import soul_seats as slots
from .chain_catalog import read, require
from .soul_seats import BLANKET, KEY, ROPE, TRAVEL_CLOTHES, C, L, R, W


@dataclass(frozen=True)
class Policy:
    body: int = 15000
    token: int = KEY
    shed: bool = True
    split: bool = True
    strip: bool = True
    lift: bool = False
    admissible: bool = True
    incense: int = 0
    animal: bool = True
    rope: bool = True
    safe: int = 14400

    def __post_init__(self):
        require(
            all(
                type(x) is int for x in (self.body, self.token, self.incense, self.safe)
            )
            and self.body > 0
            and min(self.token, self.incense, self.safe) >= 0,
            "weight or time",
        )


CASES = {
    "strict": Policy(),
    "intact": Policy(split=False),
    "no-cache": Policy(shed=False, split=False),
    "lift": Policy(lift=True),
    "gear-only": Policy(admissible=False, lift=True, incense=1000),
    "goat": Policy(incense=1000),
    "goat-hand": Policy(incense=1000, animal=False),
    "goat-no-rope": Policy(incense=1000, rope=False),
    "goat-short": Policy(incense=1000, safe=3600),
    "body-110": Policy(body=11000),
    "body-115": Policy(body=11500),
    "no-strip": Policy(strip=False),
    "body-170": Policy(body=17000),
    "body-172": Policy(body=17200),
    "body-160": Policy(body=16000, incense=1000),
    "key-2": Policy(token=200, incense=1000),
    "key-4": Policy(token=400, incense=1000),
}


@lru_cache(None)
def goat():
    g = read("bestiary/bestiary-xmm.json", "/monster/213")
    spell = read("spells/spells-xphb.json", "/spell/135")
    rope = read("items.json", "/item/1938")
    kit = read("items.json", "/item/364")
    require(
        g["name"] == "Goat"
        and g["size"] == ["M"]
        and g["cr"] == "0"
        and g["type"] == "beast"
        and g["str"] == 11
        and g["speed"]["walk"] == 40
        and "Challenge Rating of 0" in spell["entries"][0]
        and spell["components"]["m"]["cost"] == 1000
        and spell["components"]["m"]["consume"]
        and spell["time"] == [{"number": 1, "unit": "hour"}]
        and rope["weight"] == 5
        and "Rope|XPHB" in kit["entries"][0],
        "wrong porter",
    )
    # Use only the source's lower bound (+5 Dexterity, proficiency +4).
    # No need to grant a new expertise or assume a retry.
    body = ast.parse(slots.weight.BASE.read_bytes())
    training = next(
        ast.literal_eval(n.value)
        for n in body.body
        if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id == "SKILLS"
    )
    require(
        "Sleight" in training["Rogue"].split()
        and all(slots.kit("Rogue", l)["stats"][1] == 20 for l in (9, 10)),
        "no specialist",
    )
    return g["str"] * 1500, g["speed"]["walk"]


def options(team, rule):
    # Time is a serial upper bound for the declared jobs. The active caller
    # can return to the known body location and fetch an ally from area31.
    p = team[C]
    require(
        p.fallen
        and not team[W].fallen
        and team[W].where == "stone32"
        and p.where == "area32",
        "wrong request",
    )
    for actor in (W, L, R):
        a = team[actor]
        if not a.ready:
            continue
        cases = [(a.gear, 0)]
        if rule.shed:
            if a.cls == "Wizard":
                cases.append((a.gear - 2200, 12))
            cases.append((a.cache, 60))
            if rule.strip and a.cache > TRAVEL_CLOTHES:
                cases.append((TRAVEL_CLOTHES, 120))
        for personal, delay in cases:
            for split in (False, True) if rule.split else (False,):
                luggage = TRAVEL_CLOTHES if split else p.gear
                total = personal + rule.body + luggage + rule.token
                if total > 2 * a.limit:
                    continue
                # Floor speed cap for a lift or drag. Two hands; key worn,
                # gear not in use is stowed. No creature-grapple shortcut.
                pace = a.speed if total <= a.limit else min(5, a.speed)
                actions = [(W, "request", 6), (W, "return-to-body", 6)]
                if actor != W:
                    actions.extend(
                        [
                            (W, "reach-team", 6),
                            (W, "explain", 6),
                            (actor, "join", 6),
                            (W, "pass-key", 6),
                        ]
                    )
                actions.append((actor, "wear-key-stow-weapon", 6))
                if delay:
                    actions.append((actor, "place-own-baggage", min(delay, 60)))
                if delay > 60:
                    actions.append((actor, "doff-own-armor", 60))
                if split:
                    actions.extend(
                        [
                            (actor, "doff-breastplate", 60),
                            (actor, "separate-equipment", 60),
                        ]
                    )
                actions.append((actor, "lift", 6))
                actions.extend(
                    [
                        (actor, "cross-room", 6 * ceil(30 / pace)),
                        (actor, "to-rim", 6 * ceil(10 / pace)),
                    ]
                )
                gate = rule.admissible and (total <= a.limit or rule.lift)
                if gate:
                    actions.append((actor, "portal", 6))
                yield route(
                    rule,
                    actor,
                    a.cls,
                    total,
                    a.limit,
                    gate,
                    actions,
                    held=personal,
                    stored=a.gear - personal,
                    withBody=luggage,
                    bodyStore=p.gear - luggage,
                    lift=total > a.limit,
                    casting=None,
                )

    if not (
        rule.split
        and rule.rope
        and rule.incense >= 1000
        and rule.animal
        and team[R].ready
        and team[R].cls == "Rogue"
        and team[C].cls == "Cleric"
    ):
        return
    # A separate pre-purchase branch only. The caster actually has the
    # ritual in this book. The group has a rope, blanket and a trained rigger.
    cap, speed = goat()
    load = rule.body + TRAVEL_CLOTHES + ROPE + BLANKET + rule.token
    if load > cap:
        return
    for caster in (W, L):
        a = team[caster]
        if not (a.ready and a.familiar):
            continue
        require(
            a.cls in ("Wizard", "Warlock") and team[R].strength == 8, "unsupported kit"
        )
        actions = [
            (W, "request", 6),
            (W, "return-to-body", 6),
            (W, "reach-team", 6),
            (W, "explain", 6),
            (R, "join", 6),
            (caster, "join", 6),
            (caster, "ritual-incense", 4200),
            (R, "doff-breastplate", 60),
            (R, "separate-equipment", 60),
            (R, "blanket-and-rope", 12),
            (R, "secure-front", 6),
            (R, "secure-back", 6),
            (W, "pass-key", 6),
            (caster, "order", 6),
            ("goat", "cross-room", 6 * ceil(30 / speed)),
            ("goat", "to-rim", 6 * ceil(10 / speed)),
        ]
        if rule.admissible:
            actions.append(("goat", "portal", 6))
        yield route(
            rule,
            "goat",
            "Goat",
            load,
            cap,
            rule.admissible,
            actions,
            held=0,
            stored=0,
            withBody=TRAVEL_CLOTHES + BLANKET,
            bodyStore=p.gear - TRAVEL_CLOTHES - BLANKET,
            lift=False,
            casting=caster,
        )


def route(rule, actor, cls, total, cap, gate, actions, **extra):
    seconds = sum(e[-1] for e in actions)
    reached = seconds - 6 * int(gate) <= rule.safe
    return dict(
        actor=actor,
        cls=cls,
        total=total,
        capacity=cap,
        delivered=gate and seconds <= rule.safe,
        reached=reached,
        seconds=seconds,
        incense=1000 if actor == "goat" else 0,
        events=actions,
        **extra,
    )


def choose(team, rule):
    answers = list(options(team, rule))
    for a in answers:
        check(team, rule, a)
    if not answers:
        return None
    # Never choose by later ritual results.
    return min(
        answers,
        key=lambda z: (
            not z["delivered"],
            not z["reached"],
            z["incense"],
            z["seconds"],
            z["actor"],
        ),
    )


def check(team, rule, a):
    p = team[C]
    animal = a["actor"] == "goat"
    moved = a["withBody"] + a["held"] + rule.body + rule.token + ROPE * int(animal)
    require(
        a["withBody"] + a["bodyStore"] == p.gear
        and moved == a["total"]
        and a["capacity"] == (goat()[0] if animal else team[a["actor"]].limit)
        and moved <= 2 * a["capacity"]
        and a["lift"] == (moved > a["capacity"]),
        "lost equipment",
    )
    steps = [x[1] for x in a["events"]]
    for i, _, d in a["events"]:
        require(
            (i == "goat" and animal or i in team and team[i].ready)
            and d > 0
            and not d % 6,
            "inactive porter",
        )
    require(
        a["seconds"] == sum(e[2] for e in a["events"]) and a["incense"] <= rule.incense,
        "free action",
    )
    require(
        "portal" not in steps
        or rule.admissible
        and (moved <= a["capacity"] or rule.lift),
        "illegal portal",
    )
    require(
        a["delivered"] == ("portal" in steps and a["seconds"] <= rule.safe)
        and a["reached"]
        == (sum(x[-1] for x in a["events"] if x[1] != "portal") <= rule.safe),
        "unearned transport",
    )
    if animal:
        require(
            a["incense"] == 1000
            and team[a["casting"]].familiar
            and rule.animal
            and rule.rope
            and a["events"][steps.index("ritual-incense")][2] == 4200
            and steps.index("secure-back") < steps.index("pass-key"),
            "unearned familiar",
        )
    else:
        carrier = team[a["actor"]]
        require(
            a["held"] + a["stored"] == carrier.gear
            and a["held"] >= TRAVEL_CLOTHES
            and (a["held"] >= carrier.cache or rule.strip and "doff-own-armor" in steps)
            and ("place-own-baggage" in steps) == bool(a["stored"])
            and "wear-key-stow-weapon" in steps
            and (a["actor"] == W or "pass-key" in steps),
            "missing bearer",
        )
