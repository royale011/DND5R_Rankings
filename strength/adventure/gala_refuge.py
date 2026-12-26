"""Resume a named late guest. Keep custody, both clocks and the original roll sequence."""

import json
import lzma
from functools import lru_cache
from itertools import pairwise
from math import ceil

from strength.adventure import artwing_edition as book
from strength.adventure import gala_consent_report as archive
from strength.adventure import grid_policy, museum_path, night_grid
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import sha
from strength.adventure.validation import digest

end = archive.CLOSE
PLAY = 7506
GUEST = "three"
ARMOR = "studded"
WC = (4, 0, 0)
DOOR = (0, 4, 0)
ENTRY = (2, 7, 0)
# Book map 1.2. Start just inside the south cleaning door. Before the
# guards seal the interior doors, the public way uses V12's middle door.
PUBLIC = night_grid.steps(ENTRY, (1, 7, 0), (1, 4, 0), DOOR, (-1, 4, 0))
STALL = PUBLIC + night_grid.steps(PUBLIC[-1], night_grid.TURN, (4, -1, 0), WC)[1:]
DOWN = (
    PUBLIC
    + night_grid.steps(PUBLIC[-1], (-1, 0, 0), night_grid.LANDING, night_grid.BASE)[1:]
)
EXIT = (
    DOWN
    + night_grid.steps(
        night_grid.BASE,
        (-4, 0, -6),
        (-4, 8, -6),
        (-3, 8, -6),
        (-3, 9, -6),
        (-3, 10, -6),
    )[1:]
)
PLANS = ("timed", "crowd", "minute")
STOPS = ("V15", "no return", "visible armor")


def source():
    title = read(book.CH, book.ENTRY + "7")
    areas = title["entries"][2]["entries"]
    selected = read(book.CH, book.ENTRY + "6/entries/4/entries/5")
    require(
        "after it closes" in str(selected)
        and "hooded lanterns" in str(title["entries"][1])
        and areas[13]["id"] == "05f"
        and areas[14]["id"] == "064"
        and "anyone who hides here avoids detection"
        in str(read(book.CH, book.ENTRY + "6/entries/4/entries/8")),
        "other location",
    )
    return [digest(selected), digest(title), digest(book.facts())]


def geometry(mode, name, path):
    alt = mode == "alternating"
    grid_policy.consistent(
        path[0] == ENTRY
        and path[1 : len(PUBLIC)] == PUBLIC[1:]
        and path.count(DOOR) == 1
        and len(set(path)) == len(path),
        "wrong exit",
    )
    night_grid.grid_audit(mode, "passage", path)
    for t in path:
        if t[2] == 0:
            grid_policy.consistent(
                t[:2] not in museum_path.TABLES
                and night_grid.lane.span(t, night_grid.lane.GRAND, alt) > 5,
                "furniture or statue",
            )
        if t[2] == -6:
            # The statue check in night_watch uses the common ground origin.
            grid_policy.consistent(
                all(
                    night_grid.lane.span(x, t, alt) > 5
                    for x in ((-6, 7, -6), (0, 7, -6))
                ),
                "statue",
            )
    grid_policy.consistent(
        night_grid.cost(path, alt)
        == sum(5 if a[2] == b[2] else 10 for a, b in pairwise(path))
        and path[-1] == (WC if name == "stall" else (-3, 10, -6)),
        "different clock",
    )


def check_paths():
    return grid_policy.choose(
        {g: {"stall": STALL, "exit": EXIT} for g in grid_policy.MODES}, geometry
    )


@lru_cache(None)
def approach(grid, plan, leave):
    require(plan in PLANS and grid in grid_policy.MODES, "different schedule")
    path = EXIT if leave else STALL
    cost = night_grid.cost(path, grid == "alternating")
    # Guests walk. No free Dash while a guard is addressing them.
    moves = ceil(cost / (15 if plan == "crowd" else 30)) * 6
    return max(60, moves) if plan == "minute" else moves + (0 if leave else 6)


def advance(at, grid, plan, leave):
    require(type(at) is int and at < end, "too late")
    when = at + approach(grid, plan, leave)
    return when if when < end else None


def starts():
    root = archive.PUBLIC
    lookup = {x["id"]: x for x in data(root / "routes.csv.gz")}
    packets = {digest(x[8]): x[8] for x in archive.run.plans()}
    require(
        len(lookup) == len(packets) == 3712
        and lookup.keys() == packets.keys()
        and sha((root / archive.TAPE).read_bytes())
        == json.loads((root / "evidence.json").read_bytes())["tape"],
        "unmatched parent",
    )
    with lzma.open(root / archive.TAPE) as f:
        for _, cid, v in map(json.loads, f):
            row = lookup.pop(cid)
            packet = packets[cid]
            if row["stop"] == "route observation":
                continue
            require(
                row["stop"] == v["route"]["why"]
                and row["stop"] in STOPS
                and v["at"] == int(row["at"])
                and not v["rankEligible"]
                and not v["award"]["handoff"]
                and v["storage"]["contact"]["who"] == GUEST
                and v["gate"]["briefed"]
                and v["gate"]["peered"],
                "invalid prior stage",
            )
            yield row, v, packet["expedition"]
    require(not lookup, "missing prior")


def admitted(row, v):
    # Correct the route decision at the first observation that established
    # the shortfall. Never borrow an action that happened after the fork.
    log = v["storage"]["response"]["journal"]
    leave = row["stop"] == "visible armor"
    if leave:
        require(
            v["storage"]["at"]["holder"] == GUEST
            and v["dead"]["status"] == "asked-to-leave"
            and log[-1]["event"] == "suit-visible"
            and not log[-1]["accepted"],
            "missing refusal",
        )
        return v["at"]
    ready = [
        x["at"]
        for x in log
        if x["event"] == "clearance"
        and x["actor"] == GUEST
        and x["busy"]
        and x["at"] + 66 >= end
    ]
    require(ready and ready[0] >= int(row["admission"]) + 6, "no positive observation")
    if row["stop"] == "V15":
        require(
            [x[0] for x in v["responseLog"] if x[2] == "change-shelter"]
            == [ready[0] + 60],
            "changed earlier route",
        )
    return ready[0]


def prepare(data, agent, delay):
    # Only the agent's own pre-combat actions are reusable. No battle
    # event or old delivery can cross this boundary.
    plan = data["prep"]
    require(
        plan["agent"] == agent
        and plan["runner"] == GUEST
        and plan["status"] == "open"
        and plan["actions"][0][0] == end + 6
        and plan["actions"][-1][0] == plan["at"]
        and plan["actions"][-1][1] == "prop"
        and plan["resources"]["kit"]
        and plan["resources"]["spent"] + data["night"]["cost"]
        <= plan["resources"]["cash"],
        "unknown apparatus",
    )
    route = [x for x in data["night"]["steps"] if x[1] == agent]
    require(
        route
        and route[0][0] == plan["at"] + 6
        and route[-1][2:4] == ["move", "street"]
        and [x[3] for x in route if x[2] == "lower"] == [95]
        and all(
            x[0] < PLAY and x[2] in ("unpack", "knot", "lower", "move") for x in route
        )
        and all(a[0] < b[0] for a, b in pairwise(route)),
        "unobserved descent",
    )
    return (
        plan["at"] + delay,
        next(x[0] for x in route if x[2] == "lower") + delay,
        route[-1][0] + delay,
    )


def resume(row, prior, packet, plan, exchange, *, urgent=False):
    subject = row["arm"]
    grid = row["grid"]
    storage = prior["storage"]
    runner = storage["at"]
    owner = runner["holder"]
    holder = packet["prep"]["agent"]
    persons = {k: (p, hp, slots) for k, p, hp, slots in prior["body"]}
    require(
        len(persons) == 4
        and persons[GUEST][1:] == (12, [2, 0, 0, 0, 0])
        and persons[holder][1] > 0
        and runner["id"] == ARMOR
        and not storage["fitted"]
        and storage["armor"] == (16 if subject == "ward" else 13)
        and prior["gate"]["rope"]["holder"] == "loan-bag"
        and prior["gate"]["hook"]["holder"] == "loan-bag",
        "unearned equipment",
    )
    action = admitted(row, prior)
    released = int(row["admission"])
    # If the previous minute is no longer available, a guest may act
    # on the time shown instead of spending another action at the door.
    if urgent and row["stop"] != "visible armor" and released + 60 >= end:
        require(action == released + 6, "not the first look")
        action = released
    exclude = row["stop"] == "visible armor"
    arrival = advance(action, grid, plan, exclude)
    if persons[holder][0] == "V15":
        [held] = [
            t
            for t, p, k, events in prior["responseLog"]
            if p == holder
            and k == "take-post"
            and ["loan-bag", "V15", holder] in events
            and (owner != "loan-bag" or [ARMOR, "V15", "loan-bag"] in events)
        ]
        require(held - 60 <= action and held < end, "unexpected schedule")
    else:
        require(
            exclude
            and persons[holder][0] == "gallery"
            and prior["gate"]["hook"]["at"] == "gallery"
            and storage["contact"]["who"] != holder
            and prior["route"]["opener"] == holder,
            "not free",
        )
        # This branch assumes only the guest with the armor is asked
        # to leave and an independently briefed opener sticks to the job.
        held = action + 60
    require(held < end and holder != GUEST, "opener could not enter")
    wear = bool(
        exchange
        and owner == "loan-bag"
        and not exclude
        and arrival
        and subject != "ward"
    )
    # Separate stalls. Meet outside them after the sweep. One round to
    # emerge, then the agent's paid retrieval and physical transfer.
    delay = 18 if wear else 0
    ready = end + delay + 60 if wear else None
    door, line, ground = prepare(packet, holder, delay)
    ac = 15 if wear else storage["armor"]
    return {
        "id": row["id"],
        "grid": grid,
        "seed": row["seed"],
        "arm": subject,
        "source": row["stop"],
        "visit": row["case"],
        "watch": row["look"],
        "policy": plan,
        "exchange": int(exchange),
        "decision": action,
        "early": int(urgent),
        "arrival": arrival,
        "stall": int(bool(arrival and not exclude)),
        "departed": int(bool(arrival and exclude)),
        "open": int(arrival is None),
        "guide": held,
        "owner": owner or "bay",
        "handover": end + delay if wear else None,
        "worn": ready,
        "ac": ac,
        "pane": door,
        "line": line,
        "ground": ground,
        "ready": int(ground < PLAY),
        "rankEligible": False,
    }
