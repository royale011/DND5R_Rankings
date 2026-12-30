"""A local pass after assistance and a later whole-operation checkpoint."""

from .chain_catalog import require
from .pyarados import COURT, INSIDE, NOR, TRAIL
from .roles_day import execute
from .roles_rescue import controllers
from .secure_people import Status

NORMAL = "flurry"
CONTROLLERS = {key: controllers(key) for key in ("flurry", "steady", "full", "without")}
STOPS = ("no-approach", "cleared", "lost-commander", "offsite", "incapacitated", "dead", "window", "deadline")
FIELDS = (
    "roadSafe",
    "roadDead",
    "safe",
    "dead",
    "stable",
    "dying",
    "ready",
    "held",
    "dispatch",
    "stop",
    "patrol",
    "patrolSafe",
    "patrolDead",
    "patrolBack",
    "stationSafe",
    "stationDead",
    "joined",
    "court",
    "roof",
    "window",
    "slots",
    "ownSlots",
    "care",
    "extra",
    "revived",
    "minute",
)


def positions(people, predicate):
    return sum((1 << i) for i, p in enumerate(people) if predicate(p))


def observe(people, clear):
    return Status.observe([p.life for p in people], clear, unsafe=positions(people, lambda p: bool(p.burn)))


def patrol(s, f, first):
    # An order to fall back or leaving the combat roster is insufficient.
    # The allies remain unconfirmed until the threat actually ends.
    now = first
    if f:
        for p in f.escorts:
            bit = 1 << TRAIL.index(f.patrol[p.i])
            require(first.safe & bit, "unverified departure")
            last = observe([p], int(f.finished == "cleared"))
            now = now.replace(Status(bit * last.safe, bit * last.dead, bit * last.open))
    return now


def snapshot(r, s, f, hero, v):
    passed = s.finished == "cleared"
    first = observe(s.team, 15 if passed else 0)
    relieved = observe(s.men, 7 if passed else 0)
    require(relieved.safe == r["road"], "unverified rescue")
    people = f.party[:4] if f else s.team
    danger = 0
    held = 0
    station = Status(0, 0, 255)
    stop = f.finished if f else "no-approach"
    if f:
        require(passed and len(f.party) >= 4, "arrival without clearance")
        held = positions(people, lambda p: not p.active)
        require(
            all(
                (p.hp, p.life.stable, p.life.dead)
                == (s.team[p.i].hp, s.team[p.i].life.stable, s.team[p.i].life.dead)
                for p in people
                if not p.active
            ),
            "unseen change off site",
        )
        danger = 0 if stop == "cleared" else 15 & ~held
        station = Status.observe(
            [f.station.roster[k] for k in (*COURT, *INSIDE, NOR)], 255 if stop == "cleared" else 0
        )
    end = observe(people, 15 & ~danger if passed else 0)
    require(not end.safe & ~first.safe and (end.safe & held) == (first.safe & held), "retroactive escape")
    last = patrol(s, f, relieved)
    require(last.dead == relieved.dead | r["lost"] and end.dead == r["dead"], "missing later death")
    require(not r["joined"] or stop == "cleared", "unconfirmed alliance")
    # Gate relief and a later defeat are not the same as reaching safety.
    care = sum(v[i + "/flurryAid"] for i in ("pass", "fort"))
    extra = s.record["followUp"] + (f.record["followUp"] if f else 0)
    require(extra <= care * 2, "multiple flurries from one payment")
    row = (
        first.safe,
        first.dead,
        end.safe,
        end.dead,
        positions(people, lambda p: p.life.stable),
        r["dying"],
        r["up"],
        held,
        int(bool(f)),
        STOPS.index(stop),
        relieved.safe,
        last.safe,
        last.dead,
        r["returned"],
        station.safe,
        station.dead,
        r["joined"],
        r["court"],
        r["roof"],
        r["window"] + r["trailWindow"],
        r["slots"],
        r["ownSlots"],
        care,
        extra,
        positions(s.team, lambda p: p.i in s.fallen and not p.life.dead),
        r["prayer"],
    )
    require(len(row) == len(FIELDS), "missing outcome")
    return bytes(row)


def battle(
    crew, forms, hero, seed, mode, panel, cost, *, policy=NORMAL, order="cover", trace=False, classes=None
):
    road, station = classes or CONTROLLERS[policy]
    r, v, s, f = execute(
        crew, forms, hero, seed, mode, panel, cost, trace=trace, order=order, road=road, station=station
    )
    return snapshot(r, s, f, hero, v), r, v, s, f
