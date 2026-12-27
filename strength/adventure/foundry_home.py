"""Carry the same combat into first aid, communication and an actual homecoming."""

import json
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, replace
from fractions import Fraction as F
from functools import cache
from itertools import pairwise, product
from pathlib import Path

from strength.adventure import foundry_duel as duel
from strength.adventure import foundry_reprise as fight
from strength.adventure import foundry_trail as trail
from strength.adventure import grid_policy as grid
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.landro_return import Stream
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.mission_registry import current
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/hollow-home-20261227"
EXIT = ((0, 9), (-1, 9), (-1, 10))
COMMISSION = trail.landing.Commission


@cache
def medicine():
    stats = {}
    team = duel.verified()
    with duel.start.inputs.full_vocabulary():
        for role in duel.start.TROOP:
            c = duel.start.options(role, 4, 0, 0)[0][1][0]
            require(
                digest(c) == team[role]["card"] and c["speed"] == 30,
                "other rescue crew",
            )
            if role == "Druid":
                require(
                    "Healing Word" in c["known"] and c["stat"][4] == 4,
                    "post-fight care",
                )
            stats[role] = c["skills"][12]
    require(stats == {"Fighter": 2, "Rogue": 1, "Wizard": 1, "Druid": 4}, "Medicine")
    return stats


def audit(mode, key, path):
    if key[0] == "door":
        grid.consistent(
            path == EXIT
            and all(duel.distance(a, b, mode) == 5 for a, b in pairwise(path))
            and duel.distance(path[-1], (-1, 11), mode) == 5,
            "exit signal",
        )
        return
    _, start, target, avoid = key
    grid.consistent(
        path
        and path[0] == start
        and all(duel.valid_lane(t) and t not in avoid for t in path)
        and all(
            sum(abs(i - j) for i, j in zip(p, q, strict=True)) == 1
            for p, q in pairwise(path)
        )
        and duel.distance(path[-1], target, mode) <= 5,
        "aid route",
    )


def care(seed, mode, order, bodies, spots, poisoned, cycles, *, lifted, paths):
    """A bounded, witnessed route after a win. Never spend the escort's turn
    or tell them about a kill through the wall. Failed reaching stays open."""
    require(
        mode in grid.MODES
        and type(lifted) is bool
        and set(order) == {*duel.INSIDE, duel.ENEMY}
        and spots.keys() == bodies.keys()
        and 0 <= cycles <= 50,
        "not the same combat",
    )
    stream = Stream(seed)
    sick = set() if lifted else poisoned
    counts = Counter()
    down = sum(t.dying for t in bodies.values())
    lost = sum(t.dead for t in bodies.values())
    message = None
    # One circuit starts immediately after the killing turn. A creature at
    # zero follows the saves it already made. People know who is down, not
    # which hidden die or death save will come next.
    for circuit in range(1, 11):
        for p in order:
            if p not in bodies:
                continue
            actor = bodies[p]
            if actor.dying:
                roll = stream.number(f"after/{p}/save/{circuit}", 20)
                actor.death_save(19 if roll == 20 and p in sick else roll)
                counts["save"] += 1
            if not actor.hp:
                continue
            feet = 15 if actor.prone else 30
            actor.prone = False
            avoid = tuple(sorted(v for k, v in spots.items() if k != p))
            fallen = [k for k, t in bodies.items() if t.dying]
            reporting = not fallen
            if reporting:
                # A closed door may be opened from the inner side. Stop adjacent
                # to Serapio, in sight of his escort, before giving the message.
                if EXIT[0] in avoid:
                    continue
                targets = [EXIT[0]]
            else:
                targets = [spots[k] for k in fallen]
            moves = []
            for target in targets:
                route = duel.path(mode, spots[p], target, avoid)
                if not route:
                    continue
                paths[("aisle", spots[p], target, avoid)] = route
                if reporting:
                    if route[-1] != EXIT[0]:
                        if (
                            sum(
                                abs(i - j)
                                for i, j in zip(route[-1], EXIT[0], strict=True)
                            )
                            != 1
                        ):
                            # The aisle path helper stops at melee reach. A
                            # diagonal last step to the empty threshold costs 5.
                            grid.consistent(
                                duel.distance(route[-1], EXIT[0], mode) == 5,
                                "threshold",
                            )
                        route = (*route, EXIT[0])
                    route = (*route, *EXIT[1:])
                moves.append((len(route), target, route))
            if not moves:
                continue
            size, target, route = min(moves)
            steps = size - 1
            dash = steps * 5 > feet
            paid = min(steps, feet // 5 + 6 * int(dash))
            counts["move"] += 5 * paid
            counts["dash"] += int(dash)
            spots[p] = route[paid]
            if reporting:
                if paid == steps:
                    message = circuit * 6
                    break
                continue
            if dash:
                continue
            k = next(k for k in fallen if spots[k] == target)
            score = stream.number(f"after/{p}/{k}/check/{circuit}", 20)
            if p in sick:
                score = min(
                    score, stream.number(f"after/{p}/{k}/disadvantage/{circuit}", 20)
                )
            counts["aid"] += 1
            if score + medicine()[p] >= 10:
                bodies[k].stabilize()
        if message is not None:
            break
    require(
        message is None or not any(t.dying for t in bodies.values()),
        "abandoned patient",
    )
    return {
        "dying": down,
        "deathChecks": counts["save"],
        "firstAid": counts["aid"],
        "moreDead": sum(t.dead for t in bodies.values()) - lost,
        "stable": sum(t.stable for t in bodies.values()),
        "patients": "|".join(sorted(k for k, t in bodies.items() if t.stable)),
        "keeper": p if message else "",
        "feet": counts["move"],
        "dashes": counts["dash"],
        "signal": message or 0,
    }


@dataclass(frozen=True)
class Street:
    """Facts of the journey. These are not available to choose a destination."""

    seconds: int
    clear: bool
    received: bool
    answers: bool
    rest_verified: bool = False
    until: int | None = None
    escort_free: bool = True

    def __post_init__(self):
        require(
            type(self.seconds) is int
            and self.seconds > 0
            and all(
                type(v) is bool
                for v in (
                    self.clear,
                    self.received,
                    self.answers,
                    self.rest_verified,
                    self.escort_free,
                )
            )
            and (self.until is None or type(self.until) is int and self.until >= 0),
            "unproved street",
        )


def walk(start, street):
    arrival = start + street.seconds
    if (
        street.clear
        and street.received
        and (street.until is None or arrival <= street.until)
    ):
        return arrival
    return None


def ask(seed, start, at, street, limit):
    """One action per attempt. Time limit here is the safety of the site.
    Only a verified uninterrupted short rest can replace a failed check."""
    require(
        type(limit) is int
        and 0 <= limit <= 10
        and type(start) is type(at) is int
        and 0 <= start <= at,
        "aid clock",
    )
    action = 0
    stream = Stream(seed)
    awake = None
    while action < limit and (not street.rest_verified or at + 6 < start + 3600):
        at += 6
        action += 1
        if stream.number(f"home/Druid/aid/{action}", 20) + medicine()["Druid"] >= 10:
            awake = at
            break
    if awake is None and street.rest_verified:
        awake = start + 3600
    if awake is None or not street.answers:
        return action, awake, None
    return action, awake, max(awake, at) + 6


def home(seed, visit, event, *, knocked, informed, street, limit=10, family_proof=None):
    """Escort of a rescued patient. 'informed' is a received victory message.
    A drawing must have been independently matched to the family. Finding a
    street or hearing a noise alone does not tell anyone to bring him there."""
    require(
        type(knocked) is int
        and isinstance(street, Street)
        and event.separated is not None
        and visit.factory is not None
        and visit.factory <= knocked <= event.separated
        and event.delivered is None
        and event.external is None
        and event.died_under_control is None
        and (
            informed is None
            or type(informed) is int
            and event.destroyed is not None
            and event.destroyed <= informed
        ),
        "incorrect recovery order",
    )
    visit.receipt(knocked, event)
    if informed is None:
        return event, "unconfirmed", 0, None, None
    visit.receipt(informed, event)
    info = visit.known(informed)
    if family_proof is not None:
        require(
            type(family_proof) is int and family_proof >= visit.paloma,
            "unverified relation",
        )
    if info.asked is not None or (
        info.address is not None
        and family_proof is not None
        and family_proof <= informed
    ):
        how, checks, awake, depart = "prior", 0, None, informed
    else:
        checks, awake, depart = ask(seed, knocked, informed, street, limit)
        how = "directions" if depart is not None else "noReply"
    if not street.escort_free:
        depart = None
    arrived = walk(depart, street) if depart is not None else None
    return replace(event, delivered=arrived), how, checks, awake, depart


def situation(label):
    if label in ("accepted", "declined", "briefKnown"):
        return trail.Contact(
            0,
            10,
            15,
            16,
            17 if label == "accepted" else None,
            20,
            30,
            "caught",
            "release for the promised address",
        )
    if label == "watched":
        return trail.Contact(
            0,
            address=10,
            chased=20,
            factory=30,
            via="owl",
            evidence="saw him flee and followed the spotted owl",
        )
    return trail.Contact(
        0, factory=30, via="independent", evidence="separately verified location"
    )


# The 30-second offset just indexes earlier testimony in this comparison.
# The actual clock for the knock-out starts after the previous fight.
TRIP = Street(1800, True, True, True)
TRIALS = {
    "accepted": (TRIP, 10),
    "declined": (TRIP, 10),
    "watched": (TRIP, 10),
    "matched": (replace(TRIP, answers=False), 10),
    "stranger": (TRIP, 10),
    "once": (TRIP, 1),
    "twice": (TRIP, 2),
    "three": (TRIP, 3),
    "noSplit": (TRIP, 10),
    "brief": (TRIP, 10),
    "briefKnown": (TRIP, 10),
    "refuses": (replace(TRIP, answers=False), 10),
    "absent": (replace(TRIP, received=False), 10),
    "blocked": (replace(TRIP, clear=False), 10),
    "safeRest": (replace(TRIP, rest_verified=True), 0),
    "interrupted": (TRIP, 0),
}


def follow(row, first, source, paths, *, lifted=True):
    seed, mode = int(row["seed"]), row["mode"]
    opening, link = fight.approach(seed, row["entry"])
    require(
        link
        and all(str(v) == first[k] for k, v in opening.items())
        and row["joined"] == first["joined"] == digest(link.__dict__)
        and row["policy"] == "reserve",
        "mismatched fight",
    )
    detail = []
    for arm, hp in fight.RULINGS:
        rescue = []

        def take_turn(
            order, bodies, spots, poisoned, cycles, *, arm=arm, rescue=rescue
        ):
            require(
                cycles == int(row[arm + "_victoryCycle"]) and 0 <= cycles <= 50,
                "different winning turn",
            )
            rescue.append(
                care(
                    seed,
                    mode,
                    order,
                    bodies,
                    spots,
                    poisoned,
                    cycles,
                    lifted=lifted,
                    paths=paths,
                )
            )

        v = duel.run(
            seed, mode, hp, "reserve", source, entry=link, on_victory=take_turn
        )
        require(
            all(str(t) == row[arm + "_" + k] for k, t in v.items())
            and len(rescue) == v["victory"],
            "divergent round",
        )
        if not rescue:
            continue
        # Ready kills precede the first cycle. A later kill occurred inside
        # the observed cycle. Keep the whole cycle for all subsequent costs.
        c = v["victoryCycle"]
        ko = 30 + 6 * opening["rounds"]
        cast = ko + v["secondsBefore"]
        last = cast + 6 * c
        # Last whole second before the cycle boundary; no in-cycle travel.
        win = last - 1 if c else cast
        msg = rescue[0]["signal"]
        told = last + msg if msg else None
        high = link.healer[1] - 1
        spent2 = min(high, v["pre"])
        low = link.healer[0] - (v["pre"] - spent2)
        high -= spent2
        require(
            min(low, high) >= 0 and low + high == v["leftHealingSlots"],
            "unpaid recovery",
        )
        first_patient = [
            who
            for who, value in zip(duel.INSIDE, link.hp, strict=True)
            if not value and opening["sidelined"]
        ]
        require(len(first_patient) == opening["sidelined"], "first patient")
        detail.append(
            dict(
                entry=row["entry"],
                mode=mode,
                seed=seed,
                batch=int(row["batch"]),
                arm=arm,
                lifted=lifted,
                knocked=ko,
                cast=cast,
                won=win,
                learned=told,
                priorLost=opening["lost"],
                priorStable=opening["sidelined"],
                priorPatient="|".join(first_patient),
                slot1=low,
                slot2=high,
                secondLost=v["dead"],
                secondDown=v["zero"],
                **rescue[0],
                rankEligible=False,
            )
        )
    return detail


def totals(rows, visits):
    # All 1,024 openings remain in each block. No victory, notification or
    # return is inferred for a row outside the observed branches.
    summary = defaultdict(Counter)
    for row in rows:
        mode = row["mode"]
        for label, (street, limit) in TRIALS.items():
            if not row["lifted"] and label != "stranger":
                continue
            visit = visits[label]
            event = COMMISSION(
                visit.paloma,
                visit.accepted,
                separated=row["cast"],
                destroyed=row["won"],
                outside_observed=True,
            )
            # Independent stress conditions. A short access window is not
            # implied by the book. Losing contact or missing it leaves an open case.
            has_patient = bool(row["priorStable"] or row["stable"])
            if label == "noSplit" and has_patient:
                street = replace(street, escort_free=False)
            if label in ("brief", "briefKnown"):
                street = replace(street, until=row["knocked"] + 1800 + 180)
            ticket, how, checks, awake, depart = home(
                row["seed"],
                visit,
                event,
                knocked=row["knocked"],
                informed=row["learned"],
                street=street,
                limit=limit,
                family_proof=20 if label == "matched" else None,
            )
            bound = visit.receipt(
                ticket.delivered if ticket.delivered is not None else row["won"], ticket
            )
            if ticket.delivered is not None:
                require(
                    depart >= row["learned"]
                    and ticket.delivered - depart == street.seconds
                    and visit.receipt(ticket.delivered - 1, ticket).low == F(1, 2)
                    and bound.low == 1,
                    "early handover",
                )
            else:
                require(bound.low == F(1, 2) and bound.high == 1, "invented defeat")
            for batch in (row["batch"], 2):
                t = summary[row["entry"], mode, batch, row["arm"], row["lifted"], label]
                t.update(
                    {
                        "won": 1,
                        "beforeMessage": int(row["learned"] is None),
                        "zero": row["secondDown"],
                        "dying": row["dying"],
                        "moreDead": row["moreDead"],
                        "firstAid": row["firstAid"],
                        "stabilized": row["stable"],
                        "checks": checks,
                        "prior": int(how == "prior"),
                        "waitingPatients": int(has_patient),
                        "askSeconds": 0 if depart is None else depart - row["learned"],
                        "answered": int(how == "directions"),
                        "awake": int(awake is not None),
                        "setOut": int(depart is not None),
                        "returned": int(ticket.delivered is not None),
                        "confirmed": bound.low,
                    }
                )
    out = []
    for (entry, mode, batch, arm, lifted, label), values in sorted(summary.items()):
        starts = 1024 if batch == 2 else 512
        require(
            values["returned"] <= values["setOut"] <= values["won"] <= starts
            and 2 * values["confirmed"] == values["returned"] + values["won"],
            "unbalanced",
        )
        out.append(
            dict(
                entry=entry,
                mode=mode,
                batch=batch,
                ruling=arm,
                lifted=lifted,
                case=label,
                n=starts,
                **values,
                open=starts - values["returned"],
                rankEligible=False,
            )
        )
    return out


def experiment():
    visits = {k: situation("watched" if k == "matched" else k) for k in TRIALS}
    source = {m: {} for m in grid.MODES}
    paths = {m: {("door",): EXIT} for m in grid.MODES}
    previous = fight.PUBLIC
    arr = data(previous / "arrival.csv.gz")
    starts = {(t["entry"], t["seed"]): t for t in arr if t["asleep"] == "1"}
    matched = set()
    rows = []
    for row in data(previous / "paired.csv.gz"):
        if row["policy"] != "reserve":
            continue
        m = row["mode"]
        key = row["entry"], row["seed"]
        require(
            (key, m) not in matched
            and key in starts
            and row["batch"] == starts[key]["batch"],
            "unmatched",
        )
        matched.add((key, m))
        for lifted in (True, False):
            rows.extend(follow(row, starts[key], source, paths[m], lifted=lifted))
    require(
        len(arr) == 3072
        and len(starts) == 1276
        and matched == set(product(starts, grid.MODES)),
        "not the whole comparison",
    )
    # Audit the complete set of visited paths on both grids. No choice
    # between the two readings based on the resulting number of rescues.
    complete = {m: {} for m in grid.MODES}
    for key in sorted(set.union(*(set(items) for items in paths.values()))):
        for m in grid.MODES:
            if key not in paths[m]:
                _, start, target, avoid = key
                paths[m][key] = duel.path(m, start, target, avoid)
            complete[m][key] = paths[m][key]
    result = grid.choose(complete, audit)
    return result, {"recovery": rows, "delivery": totals(rows, visits)}


def build(out=None):
    index = read("adventure/adventure-jttrc.json", "/adventureData/0/data/4/entries")
    locations = [index[5]["entries"][2], *index[9]["entries"][4:8], index[10]]
    proof = {
        "rankEligible": False,
        "origin": digest(locations),
        "task": current(4, "hollow").signature,
        "predecessors": {
            p.name: sha((p / "evidence.json").read_bytes())
            for p in (fight.PUBLIC, trail.PUBLIC)
        },
        "code": {
            Path(t).name: sha(Path(t).read_bytes())
            for t in (
                __file__,
                duel.__file__,
                fight.__file__,
                trail.__file__,
                trail.landing.__file__,
            )
        },
        "medicine": medicine(),
    }
    info, items = experiment()
    proof["grid"] = info
    if out is None:
        old = json.loads((PUBLIC / "evidence.json").read_bytes())
        tables = old.pop("tables")
        require(old == proof, "updated homecoming conditions")
        for (k, rows), (filename, n, h) in zip(items.items(), tables, strict=True):
            require(
                filename == k + (".csv.gz" if k == "recovery" else ".csv")
                and n == len(rows)
                and sha((PUBLIC / filename).read_bytes()) == h
                and data(PUBLIC / filename)
                == [
                    {i: ("" if v is None else str(v)) for i, v in row.items()}
                    for row in rows
                ],
                "divergent return",
            )
    else:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "fresh external output",
        )
        out.mkdir()
        proof["tables"] = [
            save(out, k, rows, compress=k == "recovery") for k, rows in items.items()
        ]
        (out / "evidence.json").write_bytes(encode(proof))
        print(info, proof["tables"])


if __name__ == "__main__":
    build(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
