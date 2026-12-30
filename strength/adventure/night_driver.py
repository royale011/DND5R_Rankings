"""Create native exit requests only for branches with an already proven receipt."""

import json
from functools import lru_cache

from . import museum_credit as credit
from . import museum_flight as leg
from . import museum_outfit as gear
from . import night_edition as ed
from . import night_grid as grid
from . import night_pursuit as hunt
from . import night_rope as rope
from . import ruling_seat as seat
from .captive_report import data
from .chain_catalog import require
from .ruling_report import PUBLIC
from .validation import digest


@lru_cache(None)
def delivered():
    return {
        (
            x["seat"],
            x["kind"] == "seat",
            int(x["seed"]),
            int(x["repeat"]),
            x["mode"] == "alternating",
        )
        for x in data(PUBLIC / "cases.csv.gz")
        if x["kind"] in ("walk", "seat") and x["receipt"] == "75"
    }


def guide_steps(guide, rig, alt):
    steps = []
    for t, key, *a in rig["actions"]:
        if key == "step-out":
            steps.append([t, guide, "move", "roof"])
        elif key == "lay":
            steps.append([t, guide, "move", "rim"])
        else:
            steps.append([t, guide, key, *a])
    down = list(rope.descent(rig["at"], alt, guide))
    require(down[-1][0] <= 7506, "unavailable descent")
    steps.append([down[0][0], guide, "move", "line"])
    steps.append([down[-1][0], guide, "move", "street"])
    return steps


def tail_steps(x, bird, segment, release):
    # Exact cells sit in the motion log. Only crossings enter the
    # custody ledger; the first leg is inherited from the encounter.
    g = "predators-guard"
    steps = []
    if not bird:
        course = leg.path(False, False)
        entered = []
        for t, verb, *a in segment["events"]:
            if verb != "chase":
                continue
            for dest, name in [
                (grid.TURN, "upper-hall"),
                (grid.STAIR, "stair"),
                (grid.lane.TOP, "loft"),
            ]:
                place = next(i + 1 for i, e in enumerate(course) if e.to == dest)
                if a[1] >= place and name not in entered:
                    steps.append([t, g, "move", name])
                    entered.append(name)
        require(entered == ["upper-hall", "stair", "loft"], "unseen corner")
    for t, name, *a in x["moves"]:
        if name != "guard":
            continue
        start, end = a[:2]
        # Patrol starts one step to the left or one step south of (-1,2).
        for i, zone in (
            (4, "upper-hall"),
            (12, "stair"),
            (18, "loft"),
            (27, "pane"),
            (28, "roof"),
            (34, "rim"),
            (35, "line"),
            (53, "street"),
            (54, "side"),
        ):
            if start < i <= end:
                steps.append([t if bird else max(t, release), g, "move", zone])
    return steps


def plan(q, cards, *, segment=None, **opts):
    e = q["expedition"]
    b = e["bird"]
    p = e["prep"]
    who = p["runner"]
    worker = gear.roster(q)[who]
    seed = q["seed"]
    n = q["repeat"]
    alt = q["alternate"]
    rig = rope.rope(q, n, cards, p)
    require(rig["status"] == "ready" and e["stop"] == "street", "not an exit witness")
    if b:
        require(
            grid.VENT.resolve("fly")[0] is None and worker == "Wizard", "wrong entry"
        )
        t = next(t for t, key, to in e["path"] if key == "take")
        segment = t
    else:
        if not segment:
            segment = leg.contest(q, n, cards, "avoid", alt)
        require(e["trace"] == digest(segment) and worker == "Ranger", "lost chase")
    x = hunt.rooftop(
        seed,
        n,
        who,
        alt,
        e["cut"],
        segment,
        cards[worker],
        bird=b,
        fast=q["method"] == "warn-both",
        **opts,
    )
    return x, rig, segment


def request(q, cards, *, tape=None, **opts):
    e = q["expedition"]
    b = e["bird"]
    p = e["prep"]
    x, rig, segment = plan(q, cards, segment=tape, **opts)
    alt = q["alternate"]
    steps = guide_steps(p["agent"], rig, alt)
    steps.extend([t, actor, "move", zone] for t, actor, zone in x["ticks"])
    steps.extend(tail_steps(x, b, segment, e["cut"]))
    if x["stop"] == "submitted":
        steps.append([x["end"], p["runner"], "give-up", None])
    steps.sort(key=lambda a: a[0])
    address = rope.threshold(q["seed"], q["repeat"], "Wizard", alt) if b else None
    w = dict(
        steps=steps,
        until=max(x["end"], steps[-1][0]),
        response=x["stop"],
        trace=digest([rig, x]),
        cost=rig["paid"],
        line=rig["spans"] * (rig["length"] - rig["allowance"]),
        feet=address["range"] if b else None,
        vacant=b,
    )
    return q | dict(expedition=e | dict(night=w), exitPolicy=opts)


def packets(cards, spell):
    for q in seat.packets(cards, spell):
        key = (
            q["subject"],
            q["expedition"]["bird"],
            q["seed"],
            q["repeat"],
            q["alternate"],
        )
        if key in delivered():
            req = request(q, cards)
            yield req
            if req["expedition"]["night"]["response"] == "contested":
                yield request(q, cards, commit="surrender")


def run(root, workers, small=False):
    cards = gear.profiles(root)
    spell = json.loads((root / "wizard.json").read_bytes())
    options = {True: [], False: []}
    seen = set()
    for q in packets(cards, spell):
        b = q["expedition"]["bird"]
        k = q["subject"], b, q["alternate"], q["expedition"]["night"]["response"]
        if small and k in seen:
            continue
        options[b].append(q)
        seen.add(k)
    for b, tag in [(True, "nearby"), (False, "escort")]:
        credit.execute(root, workers, ed.build(root, b), tag, ed.driver(b), options[b])
