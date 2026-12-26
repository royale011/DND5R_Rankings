"""One scheduled opportunity from the privies. A blind interval is an assumption, not a die roll."""

import sys
from collections import defaultdict
from functools import lru_cache
from itertools import pairwise
from pathlib import Path

from strength.adventure import artwing_detour as detour
from strength.adventure import gala_complete as day
from strength.adventure import museum_floor, night_watch
from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.convoy_edition import change
from strength.adventure.live_pilot import ROOT
from strength.adventure.validation import digest

if __package__:
    from . import gala_refuge as fork
else:
    import gala_refuge as fork

HERE = Path(__file__).parent
floor = fork.night_grid
grid = fork.grid_policy
prior = fork.archive.run
STAGE = (0, -1, 0)
START = 7488
REPS = 8


@lru_cache(None)
def legs(mode):
    alt = mode == "alternating"
    checked = detour.via_stair(mode)
    detour.audit(mode, "detour", checked)
    points = tuple((v["x"], v["y"], v["z"]) for v in checked if v["tight"])
    corridor = points[points.index(STAGE) :]
    first = corridor.index((-1, 6, 0))
    hatch = corridor.index(floor.lane.VENT)
    lower = corridor.index((1, 6, 0))
    target = corridor.index(floor.STAND)
    paths = [
        corridor[: first + 1],
        corridor[first:hatch],
        corridor[hatch - 1 : lower + 1],
        corridor[lower : target + 1],
    ]
    prices = []
    for j, steps in enumerate(paths):
        charge = 0
        odd = False
        for a, b in pairwise(steps):
            cost, odd = floor.lane.next_cost(a, b, odd, alt)
            charge += cost * (2 if a[2] != b[2] else 3 if b == floor.lane.VENT else 1)
        prices.append(charge)
    grid.consistent(
        prices == [40, 20, 40, 25 if alt else 20]
        and fork.DOOR not in corridor
        and corridor[-1] == floor.STAND
        and corridor.count(floor.lane.VENT) == 1,
        "broken return",
    )
    return corridor, tuple(prices)


def checked(mode, key, record):
    path, price = record
    alt = mode == "alternating"
    grid.consistent(
        price[-1] == day.room.walk(0, 4, alt)
        and tuple(reversed(path[-5:])) == tuple(day.room.point(i) for i in range(5))
        and all(
            p not in night_watch.START.values()
            for p in path[: path.index(floor.lane.VENT)]
        )
        and not set(day.room.POSTS.values()) & set(path)
        and sum(price) == (125 if alt else 120),
        "new approach",
    )
    grid.consistent(
        floor.cost(floor.steps(fork.WC, (4, -1, 0), STAGE), alt) == 25, "staging"
    )


def attempt(seed, n, stage, *, hidden=True, attempts=2):
    require(0 <= n < REPS and attempts in (1, 2), "unknown checks")
    # Up to two checks made from behind the return to the wall. Only
    # retry a visible failure. No patron knows the guards' future actions.
    hide = []
    if hidden:
        for j in range(attempts):
            face = museum_floor.die(seed, n, "privies/hide/" + str(j))
            hide.append(face)
            if face + 5 >= 15:
                break
        if hide[-1] + 5 < 15:
            return [hide, [], [], "not-hidden"]
    if not stage:
        return [hide, [], [], "hold"]
    require(stage in (1, 2, 3), "unknown watch")
    climb = []
    costs = []
    for j in range(min(2, stage)):
        face = museum_floor.die(seed, n, "privies/climb/" + str(j))
        climb.append(face)
        costs.append((40 if not j else 0) + (20 if face >= 10 else 0))
        if face >= 10:
            break
    if climb[-1] < 10:
        return [hide, climb, costs, "at-wall"]
    if stage == 1:
        return [hide, climb, costs, "lip"]
    if len(costs) == 1:
        costs.append(0)
    costs[1] += 40
    require(max(costs) <= 60, "unpaid dash")
    if stage == 2:
        return [hide, climb, costs, "gallery-entry"]
    # Third turn only. Both measurements leave an action for the pickup.
    return [hide, climb, costs, "stand"]


def setups():
    sheets = day.gem.earlier.party()
    agent = sheets["Ranger"]
    require(
        (
            agent["hp"],
            agent["stealth"],
            agent["athletics"],
            agent["speed"],
            agent["slots"][0],
        )
        == (12, 5, 0, 30, 2),
        "different scout",
    )
    q = {}
    for (seed, n, grid, plan), packet, _ in day.ward.starts(sheets):
        if n == 0:
            q[seed, grid, plan] = packet
    require(len(q) == 32, "missing guest start")
    return sheets, q


def condition(row, data, packet):
    evidence = fork.resume(row, data, packet, "timed", True, urgent=True)
    require(
        evidence["stall"]
        and evidence["ground"] <= 7470
        and (evidence["worn"] or 0) <= 7470
        and evidence["ac"] in (13, 15, 16),
        "lost schedule",
    )
    return evidence


def opportunity(row, data, packet, choice, n, menu, *, evidence=False):
    sheet, earlier = menu
    seed, mode, plan = int(row["seed"]), row["grid"], row["plan"]
    hide, climb, fees, stop = attempt(seed, n, 3)
    if stop != "stand":
        return None
    # Last proactive approach on the agreed clock. Until the final
    # action this control assumes a gap at both posts. Never transfer
    # the old bay departure's handoff or bonus roll.
    check = choice["ac"]
    role = row["arm"].split("-")[0]
    source = {
        "stop": "at-wall",
        "events": [[fork.PLAY, "snatch", 0, False]],
        "index": 0,
        "at": fork.PLAY,
        "hasEgg": True,
        "attempts": 0,
        "runnerFirst": True,
    }
    key = seed, n, mode, plan
    h, v, r, q = day.route(
        key, earlier[seed, mode, plan], source, role, sheet, leather=check == 15
    )
    e = q["expedition"]
    require(
        all(
            x in ("at", "actions") or v == packet["prep"][x]
            for x, v in e["prep"].items()
        )
        and e["path"][:2] == [[7506, "launch", "gallery"], [7506, "take", "gallery"]],
        "mismatched stake",
    )
    storage = packet["storage"]
    name = prior.base.parent.tag(plan, "relief" in e, role == "ward")
    q = prior.base.ed.prior.packet(
        q, storage["method"], storage["visit"], storage["notice"]
    )
    e = q["expedition"]
    hand = choice["handover"]
    delay = hand - fork.end if hand else 0
    prep = packet["prep"]
    require(
        prep["at"] + delay == choice["pane"] and check == e["actualArmor"],
        "unpriced clock",
    )
    # Keep the recorded preparation checks. Only the opener pays the time
    # for the handover. No pre-observed outcomes govern whether to do it.
    e["prep"] = prep | {
        "at": choice["pane"],
        "actions": [[v[0] + delay, *v[1:]] for v in prep["actions"]],
    }
    late = e["night"]
    from_actual = [v for v in packet["night"]["steps"] if v[1] == prep["agent"]]
    rest = [v for v in late["steps"] if v[1] != prep["agent"]]
    require(
        all(v[0] + delay < 7470 for v in from_actual)
        and all(v[0] >= fork.PLAY for v in rest)
        and from_actual[-1][2:] == ["move", "street"]
        and late["line"] == packet["night"]["line"],
        "crossed actors",
    )
    e["night"] = late | {
        "steps": [
            [v[0] + delay, *v[1:]] if v[1] == prep["agent"] else v
            for v in from_actual + rest
        ],
        "trace": digest([packet["night"]["trace"], late["trace"], delay, rest]),
    }
    e.update(
        responseToStaff="comply",
        oversight=packet["oversight"],
        detour={
            "id": row["id"],
            "hide": hide,
            "climb": climb,
            "budget": [*fees, legs(mode)[1][-1]],
            "duration": choice["arrival"] - choice["decision"],
            "trade": delay,
            "draw": n,
            "window": "open-for-three",
            "decision": choice["decision"],
        },
    )
    return (name, q, (key, source, h, v, r)) if evidence else (name, q)


def active():
    for row, prior_event, ticket in fork.starts():
        if row["look"] == "close":
            yield row, prior_event, ticket, condition(row, prior_event, ticket)


def build(root, name):
    original = prior.build(root, name)
    payload = opened(original)
    rules = (HERE / "privy_steps.js.inc").read_text()
    change(
        payload,
        "museum.mjs",
        [
            ("  const staffProof=", rules + "\n  const staffProof="),
            (
                "action('change-shelter',60,",
                "action('change-shelter',rr.detour.duration,",
            ),
            (
                "briefed&&peered&&o.now+60<close",
                "briefed&&peered&&o.now+rr.detour.duration<close",
            ),
            (
                "staging.actions[rig-1][0]:close)",
                "staging.actions[rig-1][0]:close+rr.detour.trade)",
            ),
            (
                "at(traveler)==='bay'&&able(traveler)&&actualDoor(traveler),'no route to stand'",
                "at(traveler)==='vent'&&able(traveler)&&rr.detour.window==='open-for-three'&&gateSteps===4,'incomplete alternate path'",
            ),
            (
                "['gallery','vent'],",
                "['gallery','vent'],['vent','gallery'],['V15','north-turn'],['north-turn','inner-wall'],['inner-wall','vent'],",
            ),
            (
                "storage:storage(),",
                "privy,storage:storage(),",
            ),
        ],
    )
    return seal(root / "museum-code", payload)


def driver(name):
    script = prior.driver(name)
    a = script.index("    if(p.now()+60<close&&take(p,traveler,'change-shelter'))")
    b = script.index("  let sent=false;", a)
    script = (
        script[:a]
        + """    assert.ok(take(p,traveler,'change-shelter'));
    p.wait(close);return 'V15';
  };
"""
        + script[b:]
    )
    a = script.index("      if(!take(p,traveler,'accept-escort'))")
    b = script.index("\n", a)
    script = script[:b] + "\n      if(p.now()+60>=close)return backup();" + script[b:]
    a = script.index("  if(status)return finish(status);")
    b = script.index("  p.wait(x.expedition.cut);", a)
    script = script[:a] + (HERE / "privy_guest.js.inc").read_text() + "\n" + script[b:]
    return script.replace(
        "const packet={q,responseLog,", "const packet={q,privy:r.privy,responseLog,"
    )


def tag(name):
    return "shelter-" + name.split("-", 1)[1]


def run(root, n, small):
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external")
    roster = setups()
    jobs = defaultdict(list)
    for row, v, rr, ready in active():
        for rep in range(REPS):
            token = opportunity(row, v, rr, ready, rep, roster)
            if token is None:
                continue
            label, q = token
            if not small or len(jobs[label]) < 2:
                jobs[label].append(q)
    for label, batch in sorted(jobs.items()):
        prior.base.museum_credit.execute(
            root, n, build(root, label), tag(label), driver(label), batch
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), len(sys.argv) > 3)
