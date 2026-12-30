"""Run the final clock after a fixed paid battle. No result is a controller input."""

from collections import Counter
from dataclasses import dataclass
from itertools import pairwise

from . import grid_policy as grid
from . import raiders_check
from . import raiders_recovery as parent
from . import town_heat as heat
from .chain_catalog import require
from .town_handoff import FOLK, HEROES


@dataclass(frozen=True)
class Patient:
    who: str
    xy: tuple
    due: int
    since: int
    hours: int
    prone: bool
    burning: bool
    speed: int
    load: float
    capacity: int
    cap: int
    phase: int
    outside: bool


def patient(s, last, who, point, speed, prone, burn, weight, capacity, cap):
    event = next(t for t in reversed(last["recovery"]) if t["id"] == who)
    values = [
        n
        for id, rd, turn, n in s["triggers"]
        if (id, rd, turn) == (who, event["round"], event["turn"])
    ]
    require(
        len(values) == 1 and 1 + 4 * values[0] // 2**32 == event["hours"],
        "borrowed wake-up die",
    )
    require(
        event["at"] <= s["now"] < event["due"] == event["at"] + 3600 * event["hours"]
        and last["next"] <= event["due"]
        and weight >= 0
        and capacity > 0
        and cap > 0,
        "changed recovery time",
    )
    return Patient(
        who,
        tuple(point),
        event["due"],
        event["at"],
        event["hours"],
        prone,
        burn,
        speed,
        weight,
        capacity,
        cap,
        last["phases"][who],
        point[1] <= -245,
    )


def scene(s, last):
    require(
        not s["alive"]
        and not any(
            hp > 0
            for id, _, _, hp, *_ in last["bodies"]
            if id not in (*FOLK, *raiders_check.GUARDS, "buster")
        ),
        "unsafe pause",
    )
    spots = Counter()
    watch = []
    targets = []
    for t in last["tents"]:
        spots.update(parent.squares(t["xy"], t["width"]))
    for id, p, width, hp, dead, burn, stable in last["bodies"]:
        spots.update(parent.squares(p, width))
        if id in raiders_check.GUARDS and not dead and hp > 0 and not burn:
            watch.append(id)
        if id in FOLK and stable and not hp and not dead and p[1] > -245:
            require(width == 5, "unverified evacuee")
            targets.append(patient(s, last, id, p, 30, True, burn, 0, 150, 4))
    for i, ((who, hp, speed, stable, prone, burn, dead), team, loc, load) in enumerate(
        zip(last["hp"], s["end"], s["loc"], last["loads"], strict=True)
    ):
        require(
            who == HEROES[i] == team[0] == loc[0] == load["id"]
            and [hp, dead, stable] == team[2:5],
            "wrong patient",
        )
        point = tuple(loc[1:3])
        spots[point] += 1
        if dead or not stable:
            continue
        require(not hp and speed == 30, "unverified body")
        targets.append(
            patient(
                s,
                last,
                who,
                point,
                speed,
                prone,
                burn,
                load["lb"],
                load["capacity"],
                s["endHP"][i],
            )
        )
    require(len(targets) == len({t.who for t in targets}) > 0, "no recorded recovery")
    return spots, sorted(targets, key=lambda t: (t.due, t.who)), watch


def journey(unit, roads, depart, cutoff):
    """Debit standing and each square against a live balance. Record actual location, rounds and receipt."""
    plan = parent.walk(unit.xy, set(roads), set())
    if not plan:
        return [], []
    require(tuple(plan[0]) == unit.xy and unit.xy not in roads, "wrong departure")
    stand = unit.speed // 2 if unit.prone else 0
    steps = []
    frames = []
    place = unit.xy
    used = stand
    begin = depart
    for pt in plan[1:]:
        if used + 5 > unit.speed:
            frames.append((begin, begin + 6, place, used))
            begin += 6
            used = 0
        if begin + 6 > cutoff:
            return steps, frames
        grid.consistent(
            abs(place[0] - pt[0]) + abs(place[1] - pt[1]) == 5, "jumped over a cell"
        )
        require(pt not in roads and used + 5 <= unit.speed, "unpaid or occupied")
        place = pt
        used += 5
        steps.append(pt)
    if used:
        frames.append((begin, begin + 6, place, used))
    return steps, frames


def continue_scene(s, last, seed, mode):
    require(mode in heat.MODES, "unknown pressure")
    blocked, patients, watch = scene(s, last)
    times, weather = heat.scheduled(seed, mode, s["now"], last["tents"])
    observations = []
    free = s["now"]
    # The queue belongs to the referee. No player can see the future order.
    # No voluntary use of a resource, short rest or new rescue is assumed.
    for t in patients:
        point = t.xy
        record = {
            "who": t.who,
            "at": t.since,
            "due": t.due,
            "hours": t.hours,
            "from": t.xy,
            "outside": t.outside,
            "hpBefore": 0,
            "hpAfter": 0,
            "load": t.load,
            "capacity": t.capacity,
            "speed": t.speed,
            "guards": watch,
            "prone": t.prone,
            "burning": t.burning,
            "stand": 0,
            "steps": [],
            "turns": [],
            "begin": None,
            "exit": None,
            "ready": None,
            "contact": None,
            "damage": [],
            "slots": 0,
            "hitDice": 0,
            "items": 0,
            "result": "open",
        }
        if t.burning or (blocked[point] != 1 and not t.outside):
            record["result"] = "unverified"
        elif point in times:
            contact, end = times[point]
            require(contact < t.due and end < t.due, "fire window crossed waking")
            first = contact + (t.phase - contact) % 6
            result, turns = heat.exposure(seed, t.who, t.cap, contact, end, first)
            record.update(contact=contact, damage=turns, result=result)
        else:
            require(
                all(end < t.due for _, end in times.values()), "walk into active front"
            )
            record.update(hpAfter=1, ready=t.due, result="awake")
            if t.outside:
                record.update(result="sheltered")
            elif t.speed > 0 and t.load <= t.capacity:
                start = max(free, t.due)
                obstacles = {p for p, v in blocked.items() if v and p != point}
                steps, turns = journey(t, obstacles, start, 4 * 86400)
                if steps:
                    record.update(
                        stand=t.speed // 2 if t.prone else 0,
                        begin=start,
                        steps=steps,
                        turns=turns,
                    )
                    blocked[point] -= 1
                    point = steps[-1]
                    blocked[point] += 1
                    free = turns[-1][1]
                    if point[1] + 2.5 <= -240:
                        record.update(exit=free, result="exited")
        record.update(to=point)
        observations.append(record)
    return observations, weather


def certify(t):
    if t["result"] != "exited":
        require(t["exit"] is None, "phantom safe credit")
        return
    require(
        t["ready"] == t["due"] <= t["begin"] < t["exit"]
        and t["hpAfter"] == 1
        and t["contact"] is None
        and not t["outside"]
        and t["load"] <= t["capacity"],
        "early movement",
    )
    path = [t["from"]] + t["steps"]
    grid.consistent(path[-1] == t["to"] and path[-1][1] == -245, "wrong terminal point")
    for a, b in pairwise(path):
        grid.consistent(abs(a[0] - b[0]) + abs(a[1] - b[1]) == 5, "non-orthogonal step")
    available = t["begin"]
    travel = 0
    for i, (start, end, point, cost) in enumerate(t["turns"]):
        require(
            available == start and end == start + 6 and cost <= t["speed"], "free turn"
        )
        stood = t["stand"] if i == 0 else 0
        grid.consistent(cost >= stood and not (cost - stood) % 5, "partial step")
        travel += (cost - stood) // 5
        grid.consistent(
            travel < len(path) and path[travel] == point, "position mismatch"
        )
        available = end
    require(travel == len(path) - 1 and available == t["exit"], "unfinished withdrawal")
