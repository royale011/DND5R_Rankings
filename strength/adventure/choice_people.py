"""Bind the chosen L13 preparation to the same paid body and skill sheet."""

import json

from . import choice_catalog as catalogue
from . import fort_cards as arms
from . import inquiry_cards as body
from . import militia_hands as recovery
from . import station_cards as fort
from . import tier_three_cards as casting
from . import timely_trials as trial
from . import trail_cards as defense
from .chain_catalog import require
from .landro_return import Stream
from .roles_loadout import Member
from .validation import digest

REF = "Ref"
FOCUS = ("Bard", "Wizard")


def rebuild(original, p):
    h = original.kit.apply().hand
    require(
        p["level"] == 13
        and h.cls == p["cls"] in FOCUS
        and not p["short"]
        and not p["evocation"]
        and h.hp == p["hp"]
        and original.stats == tuple(p["stat"])
        and original.saves == tuple(p["save"])
        and h.slots == tuple(p["slots"])
        and not h.gear
        and not p["gear"]
        and h.armor == p["ac"]
        and len(p["known"]) == len(set(p["known"])) == 17
        and not any(p[k] for k in ("free", "mastery", "arcanum")),
        "different body or preparation",
    )
    sending, special, stored, dispel, invisible, wis, escape = body.spells(p, p["save"][4])
    seat = h.entry.seat._replace(
        sending=sending,
        special=special,
        stored=stored,
        dispel=dispel,
        invisible=invisible,
        wis_save=wis,
        escape=(tuple(escape[0]), tuple(escape[1]), escape[2]),
    )
    entry = casting.Entry(seat, *casting.direct(p))
    selection = tuple(sorted(p["known"]))
    hand = h._replace(entry=entry, spells=selection)
    aid = recovery.Aid(hand, *recovery.ordinary(p))
    stock, adv, boost = defense.stock(p)
    supply = defense.Supply(aid, tuple(map(tuple, stock)), adv, boost)
    strength, adept, controls = fort.stock(p)
    kit = fort.Kit(supply, strength, tuple(map(tuple, controls)), adept)
    next_card = original._replace(kit=kit, spells=tuple(sorted(set(p["known"]) & arms.SPELLS)))
    require(set(next_card.kit.apply().hand.spells) == set(p["known"]), "unearned access")
    return next_card


def load(folders, health, books):
    jobs, opts, panels, price = trial.load(folders, health, "new")
    first = {key[0]: max(weights, key=lambda x: x[1])[0] for key, weights in jobs if key[0] in (*FOCUS, REF)}
    require(set(first) == {*FOCUS, REF}, "base group")
    growth = json.loads((books / "13.json").read_bytes())
    choices = {REF: first[REF]}
    for k in catalogue.careers():
        name = "/".join(k)
        r = growth[name]
        require(
            digest(r["profile"]) == r["active"] and r["request"] == catalogue.request(k, 13),
            "unmatched history",
        )
        hero = rebuild(first[k[0]], r["profile"])
        subject = Member(0, (0, 0), hero, price[trial.base.profile.key(hero)], "")
        require(
            subject.available - set(r["profile"]["known"]) == {hero.trick}
            and bool(subject.used) == (k[0] == "Wizard")
            and (not subject.used or subject.used == [("Mage Armor", 1)]),
            "recheck paid or free spells",
        )
        choices[name] = hero
    return choices, opts, panels, price


def crew(case, options):
    seed, seats, trio = case
    hero = seats.index(0)
    rng = Stream(seed)
    team = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    return team, hero


def cases(which):
    if which == "all":
        return trial.cases("old") + trial.cases("new")
    if which == "check":
        return [x for x in cases("all") if x[0] % 10000 in (0, 1, 44, 63, 137, 243)]
    if which == "fresh":
        t = trial.base.trials
        rows = []
        for b in (947531, 947561):
            for j, trio in enumerate(t.cycle.sequence(b)):
                if j % 24 == 0:
                    seats = t.cycle.panels.cycle(t.teams.POSITIONS, b, f"delivery/{j}")
                rows.append((b * 10000 + j, seats[j % 24], trio))
        return rows
    raise ValueError("unregistered sample")
