"""Restore the original approach only. End at the pre-handoff observation boundary."""

import json
import sys
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

from decisions import frozen, meeting
from inspect_plans import ensure
from isolate import seal
from source import GRIDS

from strength.adventure import (
    assignment_entry,
    choice_continue,
    choice_giant,
    choice_passage,
    roles_flight,
)
from strength.adventure import volunteer_exit as old
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT

PUBLIC = ROOT / "docs/work-notes/discovery-20261230"


def read(path):
    return json.loads(path.read_bytes())


def unavailable(*args, **kwargs):
    raise AssertionError("went past the decision")


def capture(case, key, team, seat, cost, boards, mode, bag, request):
    hero = team[seat]
    forms = [""] * 4
    forms[seat] = old.ledger.roles_loadout.choose(key[0], hero)
    short = hero.far and hero.far.name in old.draw.firing.FOCUS
    with (
        old.draw.firing.stop_short(seat, hero, Counter()) if short else nullcontext(),
        old.ledger.crew.configure(key, hero, forms, seat, "live", Counter()),
        old.base.kits.travel(bag),
        old.base.tr.policy("area", case[0], Counter()),
    ):
        g = choice_continue.Remainder(
            team, cost, mode, case[0], boards[mode], seat, "ordinary"
        )
        if not g.enter() and g.steps["mouth"]:
            g.restart(Counter())
        require(g.steps["engine"] and not g.absent, "no common decision")
        entry = assignment_entry.entrance(g)
        order = roles_flight.Departure.arrange(g)
        start, contact, room = meeting(g, bag)
        options, pin = request
        scene = [
            g.second,
            mode == "alternating",
            [
                [
                    i,
                    start[i],
                    contact[i],
                    p.speed,
                    room[i],
                    bool(p.awake and p.can_move),
                    bool(p.awake and p in order),
                ]
                for i, p in enumerate(g.party)
            ],
        ]
        require(digest_line(scene) == pin, "not the previous legal scene")
        ensure(scene, options)
        # Only the price of the planned cast. Do not roll it.
        bids = [
            (p.slot(3), -p.h.entry.casting, p.i)
            for p in g.party
            if "Dispel Magic" in p.available
            and p.h.entry.casting is not None
            and p.slot(3)
        ]
        slot, _, operator = min(bids) if bids else (0, 0, -1)
        actors = []
        extra = []
        for p, path in zip(g.party, g.shaft, strict=True):
            skill = p.h.entry.seat.actor["Athletics"]
            depth = p.pos[2]
            require(
                depth == 85
                and p.pos == path["start"]
                and p.pos[1] in (5, 10)
                and p.active
                and not p.life.prone,
                "route",
            )
            remaining = sum(p.slots[6:]) - int(operator == p.i and slot >= 7)
            can_send = bool(
                "Teleport" in p.available
                and remaining > 0
                and p.awake
                and not p.silenced
                and not p.rage
                and all(g.sight(p, t, 10) for t in g.party)
            )
            actors.append(
                [
                    p.i,
                    dict(
                        hp=p.hp,
                        maximum=p.life.maximum,
                        speed=p.speed,
                        bonus_dash=bool(p.h.entry.seat.swift),
                        climb=bool(p.h.climbing),
                        wall=bool(p.h.running),
                        inspired=bool(p.inspired and g.moment() < p.inspired[1]),
                        reroll=bool(p.stock["reroll"]),
                        athletics=skill.modifier,
                        armor=p.ac,
                        transport=can_send,
                        approach=p.pos[1],
                        side=p.pos[0],
                    ),
                ]
            )
            extra.append(
                dict(
                    name=p.name,
                    # Reporting only. These fields never enter the paid-in-advance choice.
                    wind=p.stock["wind"],
                    surge=p.stock["surge"],
                    casting_flight="Fly" in p.available,
                    silenced=bool(p.silenced),
                    rage=bool(p.rage),
                    word="Healing Word" in p.available and p.aid.heal is not None,
                    cure="Cure Wounds" in p.available,
                    training=p.card.training,
                    flashes=p.stock["flash"],
                    rerolls=p.stock["reroll"],
                    reaction=p.react,
                    flashBonus=p.aid.flash,
                    wisdom=p.saves[4] - p.aura + g.aura(p),
                    floor=skill.floor,
                    slots=p.slots,
                    shield="Shield" in p.available,
                    feather="Feather Fall" in p.available,
                    dispel="Dispel Magic" in p.available,
                    casting=p.h.entry.casting,
                )
            )
        return dict(
            people=actors,
            rope=bool(g.knot),
            depth=depth,
            current=g.second,
            offers=options,
        ), dict(
            payer=[operator, slot],
            entry=entry,
            frozen=frozen(g),
            at=g.tick,
            details=extra,
        )


def digest_line(scene):
    import hashlib

    return hashlib.sha256(encode(scene) + b"\n").hexdigest()


def build(cards, requests, out):
    selection = read(requests)
    require(
        digest(selection) == read(PUBLIC / "coverage.json")["scenes"], "changed panel"
    )
    deck, _, (heroes, opt, _, cost) = old.ledger.prepare(cards)
    roster = old.ledger.bundles(deck)
    boards, status = choice_giant.verify_geometry()
    require(not status["quarantined"], "unsafe grid")
    cases = old.draw.fresh()
    details = []
    observations = []
    with (
        patch.object(choice_passage.Journey, "arrange", unavailable),
        patch.object(choice_giant, "finish", unavailable),
        patch.object(old.FinalRoom, "arrange", unavailable),
    ):
        for j, index, picks in selection:
            case = cases[j]
            team, seat = old.base.groups.crew(case, opt)
            role, num, bag = list(old.ledger.assigned(case, roster))[index]
            team[seat] = heroes[role][num][0]
            for mode in GRIDS:
                scene, evidence = capture(
                    case, role, tuple(team), seat, cost, boards, mode, bag, picks[mode]
                )
                observations.append(scene)
                details.append([j, index, num, mode, evidence])
    require(
        len(observations) == 156 and len(set(x[0] for x in details)) == 78, "coverage"
    )
    out.mkdir()
    (out / "seen.json").write_bytes(encode(observations))
    (out / "source.json").write_bytes(encode(details))
    print(len(observations), seal(out / "seen.json"), digest(details))


if __name__ == "__main__":
    build(*(Path(x) for x in sys.argv[1:]))
