"""Preserve the two simultaneous locations at the moment of a paid escape."""

import json
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass
from unittest.mock import patch

from . import interpret_bank as bank
from . import patrol_call, patrol_return, patrol_review
from . import secure_portal as portal
from .chain_catalog import require
from .station_hall import Battle
from .validation import digest

ATTACH = portal.Retreat.attach
LAND = portal.Retreat.landing
FIRE = Battle.answer
FRAME = portal.frame


@dataclass
class Split:
    field: object
    home: object
    data: dict
    origin: str
    previous: list

    @property
    def evacuated(self):
        return self.home is not None


def mark(g):
    return digest(
        [
            g.tick,
            g.start,
            g.owner,
            g.order,
            g.station.elapsed,
            g.station.aid_at,
            g.courier,
            g.room.turn,
            g.room.position,
            g.room.gate.hp,
            sorted(g.station.defeated),
            g.pending,
            [
                [
                    p.i,
                    p.pos,
                    p.hp,
                    p.life.stable,
                    p.life.dead,
                    p.life.failed,
                    p.life.passed,
                    p.active,
                    p.react,
                    p.stun,
                    p.focus,
                    p.stock,
                    p.slots,
                ]
                for p in (*g.party, *g.enemy.values())
            ],
            [[t.hp, t.stable, t.dead, t.passed, t.failed] for t in g.soldiers],
            sorted([str(k), t] for k, t in g.clock.acted),
        ]
    )


def recover(context, plan, prior=None, *, extra=False):
    flights = []
    stops = []

    def watch(room, j, *args):
        if not hasattr(room, "shots"):
            room.shots = Counter()
        start = room.bolts
        r = FIRE(room, j, *args)
        room.shots[j] += room.bolts - start
        return r

    def record(g, game, departure, order, flight):
        require(
            departure.ready
            and departure.courier in departure.walking
            and departure.handoff == int(departure.courier != 0),
            "no stone on the march",
        )
        g.courier = departure.courier
        return ATTACH(g, game, departure, order, flight)

    def leave(g):
        saved = deepcopy(g)
        require(saved.committed_trip and saved.owner in saved.passengers, "unpaid trip")
        route = LAND(g)
        require(route == "home", "changed destination")
        flights.append((saved, g))
        return route

    def frame(f, g, arrived=False):
        if f is not None and not arrived:
            stops.append(f)
        return FRAME(f, g, arrived)

    with (
        patch.object(portal.Retreat, "attach", record),
        patch.object(portal.Retreat, "landing", leave),
        patch.object(Battle, "answer", watch),
        patch.object(portal, "frame", frame),
    ):
        fields, observed = patrol_call.trial(context, extra, plan)
    if prior is not None:
        require(prior == observed, "earlier choices changed")
    require(len(flights) + len(stops) == 1, "missing last turn")
    if flights:
        ((field, home),) = flights
        require(
            field.tick <= home.tick and field.logbook["spentScroll"] + field.logbook["slot"] == 1,
            "arrival budget",
        )
        observed = {**observed, **patrol_return.landing(home)}
    else:
        field, home = stops[0], None
        require(
            field.finished in ("offsite", "dead", "incapacitated", "window", "cleared"), "unhandled status"
        )
    if not hasattr(field.room, "shots"):
        field.room.shots = Counter()
    require(sum(field.room.shots.values()) == field.room.bolts, "earlier ammo")
    observed.update(
        courier=field.courier,
        reader=field.owner_scroll if field.owner_scroll is not None else -1,
        passengers=sum(1 << i for i in field.passengers) if flights else 0,
    )
    return Split(field, home, observed, mark(field), fields)


def samples(files, source, part=0, count=1, *, plans=("inspect",), missing=False):
    *folders, health = files
    jobs, options, panels, cost = bank.trial.load(folders, health, "whole")
    cards = {k[0]: v for k, v in jobs if k[0] in bank.trial.study.CANDIDATES}
    ledger = json.loads((patrol_review.PUBLIC / "look/audit.json").read_bytes())
    raw = json.loads((source / "sums.json").read_bytes())
    require(len(cards) == 15 and digest(raw) == ledger["raw"], "wrong cohort")
    for (s, seats, trio), (seed, lines) in list(zip(sorted(bank.trial.cases("whole")), raw, strict=True))[
        part::count
    ]:
        require(s == seed, "wrong seed")
        hero = seats.index(0)
        rng = bank.trial.base.Stream(s)
        crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
        forms = [""] * 4
        for name, m, plan, previous, _ in lines:
            if (
                plan not in plans
                or previous["stop"] != "home"
                and not (missing and previous["stop"] in ("offsite", "dead", "incapacitated"))
            ):
                continue
            h = crew[hero] = rng.hand(cards[name], hero)
            forms[hero] = bank.trial.choose(name, h)
            yield (
                (seed, name, m, plan),
                recover((tuple(crew), tuple(forms), hero, s, m, panels[m], cost), plan, previous),
            )
