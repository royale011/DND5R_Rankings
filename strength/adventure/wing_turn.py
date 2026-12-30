"""Finite guard roster and the V13 movement/initiative boundary. No escape credit."""

from collections import Counter, defaultdict
from fractions import Fraction
from functools import lru_cache
from itertools import product

from . import captive_initiative, gallery_party, wing_watch
from .chain_catalog import read, require
from .handoff_audit import draw
from .validation import digest

BASE = "/adventureData/0/data/1/entries/"
CARD = "adventure/adventure-kftgv.json"
SITES = ("V1", "V3", "V4", "V8", "V9", "V11", "V12", "V13")
# Among V9/V10's two guards, neither has a second shift in the next gallery.
ROSTER = {
    z + "-" + str(i): z
    for z, size in zip(SITES, (2, 1, 1, 1, 2, 1, 2, 2), strict=True)
    for i in range(1, size + 1)
}
SOUTH = ((2, 8), (2, 7), (2, 6), (3, 5), (4, 4), (5, 4))


# The following are dispatch ceilings, not attack rights or instantaneous arrivals.
def detail(d3, noise, *, busy=(), glass=False):
    require(
        d3 in (None, 1, 2, 3)
        and all(1 <= die <= 4 for die in noise)
        and set(busy) <= ROSTER.keys()
        and len(busy) == len(set(busy)),
        "invalid station",
    )
    unused = set(ROSTER) - set(busy)

    def take(sites, n=12):
        group = sorted(
            (g for g in unused if ROSTER[g] in sites),
            key=lambda g: (sites.index(ROSTER[g]), g),
        )[:n]
        unused.difference_update(group)
        return group

    # This probe fixes the alarm at the V12 door. Both local guards are
    # already accounted for in a noisy fight there, even without a bell.
    local = take(("V12",)) if d3 or noise else []
    case = take(("V9",)) if glass else []
    other = ("V13", "V11", "V8", "V9")
    ward = take(other, d3) if d3 else []
    support = []
    for n in noise:
        if not unused:
            break
        support.append(take((*other, "V1", "V3", "V4"), n))
    return dict(
        local=local, case=case, ward=ward, support=support, available=sorted(unused)
    )


def calls():
    for glass in (False, True):
        for d3 in (None, 1, 2, 3):
            for d4 in (None, 1, 2, 3, 4):
                if not (d3 or d4):
                    continue
                a = detail(d3, [d4] if d4 else [], glass=glass)
                wave = a["support"][0] if a["support"] else []
                people = a["local"] + a["ward"] + wave
                require(
                    len(set(people + a["case"] + a["available"]))
                    == len(ROSTER)
                    == len(people + a["case"] + a["available"]),
                    "double assignment",
                )
                yield dict(
                    glass=int(glass),
                    bell=d3,
                    fight=d4,
                    local=" ".join(a["local"]),
                    other=" ".join(a["ward"]),
                    busyElsewhere=" ".join(a["case"]),
                    new=" ".join(wave),
                    directed=len(people),
                    remaining=len(a["available"]),
                )


def profiles(root):
    import json

    path = root / "museum-code" / wing_watch.PARENT
    if not path.exists():
        wing_watch.build(root)
    from .continuity_edition import opened

    table = json.loads(opened(path)["card.json"])
    data = json.loads(opened(path.parent / table["native"])["packet.json"])[
        "selections"
    ]
    return {
        c: dict(
            dex=table["roles"][c]["dex"],
            skill=table["roles"][c]["sleight"],
            speed=data[gallery_party.pick(c)]["profile"]["speed"],
            source=table["roles"][c]["selection"],
            saves=data[gallery_party.pick(c)]["profile"]["save"][:2],
        )
        for c in ("Rogue", "Fighter", "Ranger")
    }


def rules():
    posts = read(CARD, BASE + "6/entries/4/entries/6")
    rows = posts["entries"][0]["rows"]
    require(
        all(
            "{@area " + z + "|" in line
            and int(n) == sum(w == z for w in ROSTER.values())
            for (line, n), z in zip(rows, SITES, strict=True)
        ),
        "wrong guard budget",
    )
    guard = read("bestiary/bestiary-mm.json", "/monster/211")
    require(
        guard["name"] == "Guard"
        and guard["dex"] == 12
        and guard["speed"]["walk"] == 30,
        "guard changed",
    )
    movement = read("book/book-xphb.json", "/bookData/0/data/1/entries/16/entries/3")
    require("Breaking Up Your Move" in str(movement), "movement source")
    return dict(
        stations=digest(posts),
        initiative=captive_initiative.authority(),
        guard=digest(guard),
        movement=digest(movement),
    )


def movement(path, alternate=False):
    feet = diagonal = 0
    for a, b in zip(path, path[1:]):
        dx, dy = (abs(x - y) for x, y in zip(a, b, strict=True))
        require(max(dx, dy) == 1, "not adjacent")
        diagonal += int(dx and dy)
        feet += 10 if alternate and dx and dy and diagonal % 2 == 0 else 5
    return feet


@lru_cache(None)
def race(mod, disadvantage=False):
    # Same group roll for the guards. Surprise is a separate condition.
    outcomes = Counter()
    for faces in product(range(1, 21), repeat=2 + int(disadvantage)):
        diff = faces[0] + mod - (min(faces[1:]) + 1)
        outcomes["ahead" if diff > 0 else "behind" if diff < 0 else "tied"] += 1
    return {
        k: Fraction(outcomes[k], outcomes.total()) for k in ("ahead", "tied", "behind")
    }


def opportunity(v, cards):
    q = v["q"]
    r = v["route"]
    seed = q["seed"]
    slot = r["carrier"]
    role = ([q["subject"], *gallery_party.TEAMS[q["team"]]])[
        gallery_party.SEATS.index(slot)
    ]
    stats = cards[role]
    (swap,) = [e for e in v["checked"] if e[2] == "swap"]
    tick, i, _, dc, face, bonus, success = swap
    require(
        slot == i
        and bonus == stats["skill"]
        and dc == 10
        and face == draw(["1C/check", seed, i, "swap", 1])
        and success == (face + bonus >= dc),
        "unsupported check",
    )
    odds = race(stats["dex"])
    check = Fraction(sum(x + bonus >= dc for x in range(1, 21)), 20)
    road = (*SOUTH, *SOUTH[-2::-1])
    require(movement(SOUTH) <= stats["speed"] < movement(road), "unexpected reach")
    return dict(
        team=q["team"],
        subject=q["subject"],
        seed=seed,
        carrier=i,
        role=role,
        dex=stats["dex"],
        sleight=bonus,
        speed=stats["speed"],
        oldFace=face,
        oldClean=int(success),
        # Only a paired reroll of an identical task, never a substitute for distinct personal actions.
        roleFace=draw(["1C/role", seed, "first-exchange", 1]),
        toDisplay=movement(SOUTH),
        roundTrip=movement(road),
        altToDisplay=movement(SOUTH, True),
        altRoundTrip=movement(road, True),
        before=str(odds["ahead"]),
        tie=str(odds["tied"]),
        after=str(odds["behind"]),
        ifSurprised=str(race(stats["dex"], True)["ahead"]),
        clean=str(check),
        firstClean=str(check * odds["ahead"]),
        tiesToPC=str(check * (odds["ahead"] + odds["tied"])),
    )


def inspect(v, local):
    q = v["q"]
    r = v["route"]
    events = v["sight"]
    require(
        not v["final"]
        and not v["receipt"]
        and not v["rankEligible"]
        and v["at"] < 16200
        and not any(x[1] in ("street", "alley") for x in v["atStop"]),
        "service passage is not a receipt",
    )
    (start,) = [e for e in events if e[1] == "entry"]
    exchanges = [e for e in events if e[1] == "exchange"]
    if exchanges:
        require(
            len(exchanges) == 1
            and exchanges[0][0] == start[0] + 6
            and v["stone"]["holder"] == r["carrier"],
            "invalid exchange",
        )
    challenges = [e for e in events if e[1] == "challenge"]
    if q["focus"] == "beat":
        require(not local and not challenges, "not a control")
    else:
        require(
            set(start[2]) == {"wing-guard", "wing-partner"}
            and len(challenges) == (1 if local else int(bool(challenges))),
            "distant pursuit suppressed guard",
        )
        if challenges:
            prompt = challenges[0][0] == start[0] + 6 * int(q["focus"] == "display")
            late = not local and challenges[0][0] == start[0] + 18 and v["alarm"]
            require(
                (prompt or late) and challenges[0][3] == r["carrier"], "sight timing"
            )
    if v["error"]:
        (block,) = [e for e in events if e[1] == "combat"]
        require(
            block[0] == v["at"] == challenges[0][0] + q["response"]
            and block[3] == r["carrier"],
            "wrong intercept",
        )
    if r["why"] == "service passage":
        require(
            v["stone"]["holder"] == r["carrier"]
            and v["stone"]["at"] == "bay"
            and [r["carrier"], "bay", False] in v["atStop"]
            and not v["error"],
            "not back at passage",
        )


def study(get, cards):
    observations = defaultdict(list)
    steps = []
    orig = {}
    for seq, plans in [
        ("wing", wing_watch.plans()),
        ("wingLocal", wing_watch.alternatives()),
    ]:
        for q in plans:
            v = get(seq, q)
            inspect(v, seq == "wingLocal")
            k = (q["subject"], q["team"], q["seed"])
            if q["focus"] == "beat":
                orig[k] = v
            prior = orig[k]
            cutoff = next(e[0] for e in prior["sight"] if e[1] == "entry")
            for key in ["checked", "timeline"]:
                require(
                    [e for e in prior[key] if e[0] <= cutoff]
                    == [e for e in v[key] if e[0] <= cutoff],
                    "changed entry",
                )
            observations[seq, q["focus"], q["response"]].append(v)
            if seq == "wingLocal" and q["focus"] == "display" and q["response"] == 12:
                steps.append(opportunity(v, cards))
    summary = []
    for (run, when, delay), a in observations.items():
        for subject in ["all", *wing_watch.prior.PEOPLE]:
            g = [x for x in a if subject in ("all", x["q"]["subject"])]
            summary.append(
                dict(
                    run=run,
                    firstSeen=when,
                    delay=delay,
                    seat=subject,
                    n=len(g),
                    broken=sum(
                        any(t[2] == "break-case" for t in v["timeline"]) for v in g
                    ),
                    other=sum(
                        any(t[1] == "other" and t[2] for t in v["sight"]) for v in g
                    ),
                    challenged=sum(
                        any(t[1] == "challenge" for t in v["sight"]) for v in g
                    ),
                    swapped=sum(v["stone"]["holder"] is not None for v in g),
                    contact=sum(bool(v["error"]) for v in g),
                    barred=sum(v["route"]["why"] == "barred" for v in g),
                    passage=sum(v["route"]["why"] == "service passage" for v in g),
                )
            )
    return summary, steps, list(calls())
