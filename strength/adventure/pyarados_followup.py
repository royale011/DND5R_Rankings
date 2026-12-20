"""Inspect the same escaped characters after a proven friendly victory. Never summon a patron."""

import csv
import gzip
import json
import sys
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

from strength.storage import ROOT

from . import sortie_report as origin
from . import sortie_return as travel
from . import sortie_snapshot as snap
from . import sortie_trials as runs
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import sha
from .station_trials import dispatch
from .validation import digest

SOURCE = origin.PUBLIC
PUBLIC = SOURCE / "contact"


def eligible():
    origin.public()
    with gzip.open(SOURCE / "events.csv.gz", "rt", encoding="utf-8-sig") as f:
        return {
            (int(v["seed"]), v["identity"], v["variant"], v["mode"]): v
            for v in csv.DictReader(f)
            if v["sample"] == "roster"
            and v["plan"] == "wait"
            and v["travel"] == "1"
            and v["stop"] == "cleared"
        }


def delayed(split):
    """A separate feasibility bound after a safe rest. No new preparations or second scroll."""
    result = {
        "restCast": 0,
        "restBy": -1,
        "restRank": 0,
        "stoneHandoff": 0,
        "dayCarrier": -1,
        "place": "none",
        "hit": 0,
        "walk": 0,
        "reached": 0,
        "handed": 0,
        "clearRoute": 0,
        "delay": 0,
    }
    f = deepcopy(split.home)
    # Hold the original sheet fixed. Only consider sources proven on the returned sheet.
    candidates = [
        i
        for i in f.passengers
        if f.party[i].awake
        and not f.party[i].silenced
        and not f.party[i].rage
        and "Teleport" in f.party[i].available
        and any(f.party[i].slots0[6:])
    ]
    if not candidates:
        return result
    origin = f.tick
    # A full 16 hours *after* return before resting is a conservative sufficient gap.
    f.tick += 16 * 600
    eligible = []
    for i in f.passengers:
        p = f.party[i]
        if p.life.dead:
            continue
        if p.life.stable:
            p.life.heal(1)
        require(p.hp > 0, "unqualified Long Rest")
        p.life.maximum = p.aid.hand.hp
        p.life.hp = p.life.maximum
        p.life.prone = False
        p.focus = None
        p.temp = 0
        if i in candidates:
            p.slots = list(p.slots0)
            p.used = []
            p.refilled = []
            p.check()
            eligible.append(i)
    f.tick += 8 * 600
    ready = replace(split, home=f, data={**split.data, "available": 1})
    actor, method = travel.choose(ready)
    require(actor in eligible and method == "slot" and f.logbook["spentScroll"], "unverified daily source")
    carrier = f.courier
    if carrier in f.passengers and not f.party[carrier].awake:
        require(f.sight_at(f.party[actor].pos, 1, f.party[carrier].pos, 1, 5), "inaccessible pack")
        carrier = actor
        f.tick += 1
        result["stoneHandoff"] = 1
    # This branch does not borrow the outcome of the earlier fight to choose whether to leave.
    # It is only reported for the stratum with a separately verified clearance.
    field = travel.clock.continue_field(split)
    travel.after_clear(field)
    require(field.finished == "cleared", "battle not over")

    def complete(knowledge):
        g = deepcopy(field)
        visit = travel.Arrival(ready, knowledge=knowledge, direct=False)
        x = visit.payment
        require(x.actor == actor and x.kind == "slot" and x.rank == 7, "daily action not paid")
        if not visit.pending or any(not visit.home.party[j].awake for j in x.who):
            return x, 0, 0, 0, 0
        g.tick = max(x.when + travel.walk_time(), g.tick)
        visit.put(g, late=True)
        met = travel.delivered(g, carrier) if visit.arrived else 0
        return x, int(visit.arrived), met, g.record["stoneRecovered"], g.tick - origin

    x, reached, handed, transfer, delay = complete("once")
    upper = complete("linked")
    result.update(
        restCast=1,
        restBy=actor,
        restRank=x.rank,
        dayCarrier=carrier,
        place=x.result,
        hit=sum(x.losses),
        walk=travel.walk_time() if reached else 0,
        reached=reached,
        handed=handed,
        clearRoute=upper[2],
        delay=delay,
        stoneHandoff=result["stoneHandoff"] + transfer,
    )
    return result


def assess(split, record):
    f = split.home
    require(
        not split.data["available"]
        and record["origin"] == split.origin
        and int(record["courier"]) == f.courier,
        "not the original passenger list",
    )
    group = [
        f.party[i]
        for i in f.passengers
        if f.party[i].awake and not f.party[i].rage and not f.party[i].silenced
    ]
    current = [p for p in group if p.aid.hand.entry.seat.sending]
    slots = [p for p in current if any(p.slots[2:])]
    div = [p for p in group if p.level("Cleric") >= 10 and p.divine]
    known = [p for p in group if "Teleport" in p.available]
    windy = [p for p in group if "Wind Walk" in p.available and any(p.slots[5:])]
    prior = set(split.field.passengers)
    # A sending is a conditional communication channel. Even a reply
    # would not deliver the actual stone to Nor.
    return {
        **delayed(split),
        "awake": len(group),
        "stoneAtHome": int(f.courier in prior),
        "stoneWithSpeaker": int(any(p.i == f.courier for p in group)),
        "otherPCsLeft": sum(not p.active and p.awake is False and p.hp > 0 for p in split.field.party[:4]),
        "knownSending": len(current),
        "possibleSending": len(slots),
        "divine": len(div),
        "message": int(bool(slots or div)),
        "wind": len(windy),
        "recall": sum("Word of Recall" in p.available and any(p.slots[5:]) for p in group),
        "planeShift": sum("Plane Shift" in p.available and any(p.slots[6:]) for p in group),
        "preparedTeleport": len(known),
        "afterRestSlot": sum(any(p.slots0[6:]) for p in known),
        "otherSlots": sum(sum(p.slots[6:]) for p in group),
        "norHP": int(record["norHP"]),
        "who": "/".join(str(p.i) for p in group),
        "knownBy": "/".join(str(p.i) for p in known),
    }


def part(args):
    *paths, health, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, options, panels, cost = snap.bank.trial.load(paths, health, "whole")
    choices = {(key[0], key[2]): deck for key, deck in jobs}
    cases = {s: (seats, trio) for s, seats, trio in snap.bank.trial.cases("whole")}
    data = []
    for (s, name, tag, m), v in sorted(eligible().items())[i::n]:
        order, trio = cases[s]
        hero = order.index(0)
        rng = snap.bank.trial.base.Stream(s)
        crew = [rng.hand(options[trio[k - 1]], j) if k else None for j, k in enumerate(order)]
        forms = [""] * 4
        h = crew[hero] = rng.hand(choices[name, tag], hero)
        extra = name in snap.bank.trial.more.PACKAGES
        forms[hero] = snap.bank.trial.more.prepared(name, h) if extra else snap.bank.trial.choose(name, h)
        scene = snap.recover((tuple(crew), tuple(forms), hero, s, m, panels[m], cost), "hold", extra=extra)
        result = runs.experiment(scene)[-1]["wait"]
        require(
            result["stop"] == "cleared" and result["norHP"] == int(v["norHP"]) and not result["met"],
            "unmatched victory",
        )
        data.append([s, name, tag, m, assess(scene, v)])
    (out / f"{i}.json").write_text(json.dumps(data, separators=(",", ":")))


def build(source, output):
    require(not output.exists() and not output.resolve().is_relative_to(ROOT), "outside repository")
    raw = json.loads((source / "sums.json").read_bytes())
    valid = eligible()
    totals = {}
    rows = []
    for s, name, tag, m, result in raw:
        valid.pop((s, name, tag, m))
        rows.append({"seed": s, "identity": name, "variant": tag, "mode": m, **result})
        z = totals.setdefault(m, Counter())
        z.update({k: int(x > 0) for k, x in result.items() if type(x) is int})
    require(not valid, "missing ending")
    output.mkdir()
    note = {
        "source": sha((SOURCE / "audit.json").read_bytes()),
        "script": sha(Path(__file__).read_bytes()),
        "shares": dict(totals),
        "rankEligible": False,
        "raw": digest(raw),
        "table": save(output, "contact", rows),
        "sources": [
            [f, q, digest(read(f, q))]
            for f, q in (
                ("items.json", "/item/2043"),
                ("variantrules.json", "/variantrule/147"),
                ("adventure/adventure-aud.json", "/adventureData/0/data/4/entries/14"),
                ("spells/spells-xphb.json", "/spell/300"),
                ("spells/spells-xphb.json", "/spell/382"),
                ("spells/spells-xphb.json", "/spell/387"),
                ("spells/spells-xphb.json", "/spell/261"),
                ("class/class-cleric.json", "/classFeature/39"),
            )
        ],
    }
    (output / "audit.json").write_text(json.dumps(note, indent=2, sort_keys=True) + "\n")
    print(len(rows), dict(totals))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    elif sys.argv[1] == "report":
        build(*map(Path, sys.argv[2:]))
    else:
        dispatch("pyarados_followup", sys.argv[1:-1], int(sys.argv[-1]))
