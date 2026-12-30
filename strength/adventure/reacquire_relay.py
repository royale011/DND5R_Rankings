"""Can a designated teammate reach and move a willing runner? No custody or escape score here."""

from dataclasses import dataclass

from . import night_grid as grid
from . import watchhouse_street as street
from .chain_catalog import require
from .grid_policy import consistent
from .reacquire_sight import GROUND, RULES, SIDE, visible


@dataclass(frozen=True)
class Support:
    station: int
    late: bool = False
    pull: bool = False

    def __post_init__(self):
        require(self.station in SIDE, "unplanned meeting")


def arrival(receipt, who):
    return min(
        t
        for t, _, _, changes in receipt["transitions"]
        if [who, "street", None] in changes
    )


def corner(line, spot):
    x, y, z = line[spot]
    u, v, _ = line[spot - 1]
    return (2 * x - u, 2 * y - v, z)


def approach(line, runner, spot, alt):
    # A five-foot landing straight ahead of the bend. Step onto the
    # route one cell ahead, not into the runner's occupied square.
    require(GROUND <= runner <= spot and spot in SIDE, "outside assignment")
    start = corner(line, spot)
    path = (start,) + (
        tuple(reversed(line[runner + 1 : spot + 1]))
        if runner < spot
        else (line[runner + 1],)
    )
    fee = grid.cost(path, alt)
    consistent(
        fee == 5 * max(1, spot - runner)
        and runner + 1 == line.index(path[-1])
        and all(t != line[runner] for t in path),
        "occupied helper movement",
    )
    return path, fee


def alert(r, s):
    # Independently commit before or after the sentry. A hold acquired
    # afterwards is not known in advance. Only react to a real signal.
    hunter = None
    runner = None
    turns = {}
    for e in r["actions"]:
        t, k, *args = e
        if k == "walk":
            w, _start, dst, *_ = args
            record = turns.setdefault(t, {})
            if not w:
                runner = dst
                record.update(runner=runner, before=hunter, level=e[8][2])
            else:
                hunter = dst
                record.update(after=hunter, level=e[8][2], mode=e[7])
        if k == "dash" and args[0] == 0:
            turns[t]["level"] = e[-1][2]
        if k == "grab":
            turns[t]["hold"] = args[1]
    for t, row in turns.items():
        if row["level"] < 5 or row["runner"] < GROUND:
            continue
        location = row["runner"]
        if not location <= s.station or not visible(
            location, s.station, RULES["follow"]
        ):
            continue
        enemy = row.get("after") if s.late else row.get("before")
        if enemy is None:
            continue
        return t, location, enemy, s.late and bool(row.get("hold")), row["level"]
    return None


def opportunity(r, x, arrival_time, alt, s):
    line = street.path(x)
    post = s.station
    before = grid.cost(line[GROUND : post + 1] + (corner(line, post),), alt)
    ready = arrival_time + 6 * ((before + 29) // 30)
    info = alert(r, s)
    record = {
        "station": post,
        "ready": ready,
        "time": None,
        "at": None,
        "guard": None,
        "held": 0,
        "distance": None,
        "drag": 0,
        "cost": 0,
        "ahead": None,
    }

    def end(outcome):
        return record | {"result": outcome}

    if not info:
        return end("no-signal")
    t, where, enemy, held, level = info
    require(level == 5 and enemy < where, "wrong actor")
    record.update(time=t, at=where, guard=enemy, held=int(held))
    if ready >= t:
        return end("not-ready")
    _path, fee = approach(line, where, post, alt)
    record["distance"] = fee
    if fee > 30:
        return end("too-far")
    if held and not s.pull:
        return end("opposed")
    # The assistant uses a free hand and their Attack action. The
    # runner chooses to fail the saving throw. No Dash on this turn.
    cells = (30 - fee) // 10
    if not cells:
        return end("no-movement")
    finish = where + cells
    helper = line[where + 1 : finish + 2]
    carried = line[where : finish + 1]
    consistent(
        len(helper) == len(carried) == cells + 1
        and all(
            a != b and grid.lane.span(a, b, alt) == 5
            for a, b in zip(helper, carried, strict=True)
        )
        and grid.cost(helper, alt) * 2 == 10 * cells
        and grid.cost(carried, alt) == 5 * cells
        and grid.lane.span(line[enemy], line[finish], alt) > 5,
        "grip still in reach",
    )
    record.update(drag=5 * cells, cost=fee + 10 * cells, ahead=finish - enemy)
    return end("separate" if held else "move")
