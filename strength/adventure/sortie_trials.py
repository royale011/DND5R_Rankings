"""Replay unselected, observed and triggered routes separately. Keep the same initial hands."""

import json
import sys
from pathlib import Path

from . import patrol_review
from . import sortie_clock as clock
from . import sortie_return as return_trip
from . import sortie_snapshot as snapshot
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest

bank = snapshot.bank
PLANS = {
    "wait": None,
    "fork": {"direct": False},
    "gate": {},
    "clearGate": {"knowledge": "linked"},
    "treat": {"care": True},
    "treatClear": {"care": True, "knowledge": "linked"},
}
CONTROLS = {"south": {"placement": "south"}, "quiver": {"ammo": 20}, "concentration": {"hold": True}}


def tally(g, split, visitor, met):
    report = clock.outcome(g)
    payment = visitor.payment if visitor else None
    who = payment.who if payment else ()
    active = visitor and visitor.arrived
    details = visitor.treatment if visitor else []
    old = dict(zip(bank.fight.FIELDS, split.previous, strict=True))
    safe = dead = 0
    for i in range(4):
        if not split.evacuated and g.party[i].active:
            p = g.party[i]
            if p.life.dead:
                dead |= 1 << i
            elif g.finished == "cleared" and not p.burn and (p.hp or p.life.stable):
                safe |= 1 << i
        elif i in who:
            p = g.party[i] if active else visitor.home.party[i]
            if p.life.dead:
                dead |= 1 << i
            elif active and g.finished == "cleared" and not p.burn and (p.hp or p.life.stable):
                safe |= 1 << i
        else:
            safe |= old["safe"] & (1 << i)
            dead |= old["dead"] & (1 << i)
    require(not safe & dead and dead & old["dead"] == old["dead"], "restored casualty")
    require(
        not met
        or (
            (active or not split.evacuated)
            and g.finished == "cleared"
            and safe
            and report["norHP"]
            and not report["remaining"]
            and not g.room.gate.blocked
        ),
        "unverified alliance",
    )
    require(not payment or payment.kind != "scroll" or not old["laterScroll"], "reused scroll")
    report.update(
        safe=safe,
        dead=dead,
        met=met,
        method=payment.kind if payment else "none",
        payer=payment.actor if payment else -1,
        rank=payment.rank if payment else 0,
        when=payment.when if payment else 0,
        travellers=sum(1 << i for i in who),
        target=payment.target if payment else None,
        location=payment.result if payment else "none",
        miles=payment.miles if payment else 0,
        direction=payment.direction if payment else 0,
        mishaps=payment.losses if payment else (),
        treatments=details,
        waited=int(bool(payment and not visitor.direct)) * return_trip.walk_time(),
        back=int(bool(active)),
        blocked=int(bool(visitor and visitor.blocked)),
        feet=visitor.landing if active else (),
        rounds=g.battle_end - g.beginning,
        force=int(g.keep_barrier),
        intact=int(all(t.hp or t.stable for t in g.soldiers)),
        otherAlive=sum(int(bool(t.hp or t.stable)) for t in g.soldiers[1:]),
        courier=split.field.courier,
        deliveredBy=g.record["recipient"] - 1,
        metNor=g.record["audience"],
        woke=g.record["woke"],
        recovered=g.record["stoneRecovered"],
        paidDoor=g.record["arcaneDoor"],
    )
    if not payment and split.evacuated:
        require((safe, dead) == (old["safe"], old["dead"]), "absent casualty")
    return report


def experiment(split, *, controls=False):
    play = {}
    for label, how in PLANS.items():
        if label == "wait":
            g = clock.continue_field(split)
            g.battle_end = g.tick
            return_trip.after_clear(g)
            met = return_trip.delivered(g, return_trip.keeper(split)) if not split.evacuated else 0
            play[label] = tally(g, split, None, met)
        elif split.evacuated and split.data["available"]:
            g, v, met = return_trip.run(split, **how)
            require(v.payment is not None, "missing return budget")
            play[label] = tally(g, split, v, met)
    if split.field.force and split.evacuated:
        g = clock.continue_field(split, hold=True, limit=145)
        g.battle_end = g.tick
        return_trip.after_clear(g)
        play["concentration"] = tally(g, split, None, 0)
    if controls:
        for tag, kw in CONTROLS.items():
            if tag == "concentration" and tag in play:
                continue
            if tag == "concentration" and not split.field.force:
                play[tag] = play["wait"]
                continue
            g = clock.continue_field(split, **kw)
            g.battle_end = g.tick
            return_trip.after_clear(g)
            play[tag] = tally(g, split, None, 0)
    require(snapshot.mark(split.field) == split.origin, "crossed branches")
    return [
        split.origin,
        split.previous,
        split.data,
        split.field.tick,
        split.home.tick if split.evacuated else 0,
        [p.hp for p in split.field.soldiers],
        sorted(split.field.station.defeated),
        play,
    ]


def pilot(files, source, i, n, complete):
    for key, split in snapshot.samples(files, source, i, n, missing=complete):
        try:
            yield [*key, experiment(split, controls=split.evacuated)]
        except Exception as exc:
            raise ValueError(key) from exc


def roster(files, folder, i, n, complete=False):
    *paths, health = files
    jobs, options, panels, cost = bank.trial.load(paths, health, "whole")
    full = json.loads((folder / "sums.json").read_bytes())
    require(digest(full) == patrol_review.public()["roster"], "wrong station trials")
    for (seed, order, trio), (s, entries) in list(zip(sorted(bank.trial.cases("whole")), full, strict=True))[
        i::n
    ]:
        require(seed == s, "unmatched opening")
        hero = order.index(0)
        rng = bank.trial.base.Stream(s)
        crew = [rng.hand(options[trio[k - 1]], j) if k else None for j, k in enumerate(order)]
        forms = [""] * 4
        memo = {}
        for j, mode, _, _, outcomes in entries:
            previous = outcomes[2]
            paid = any(previous[bank.fight.FIELDS.index(k)] for k in ("laterSlot", "laterScroll"))
            if not paid and (not complete or previous[bank.fight.FIELDS.index("joined")]):
                continue
            key, deck = jobs[j]
            name = key[0]
            h = crew[hero] = rng.hand(deck, hero)
            extra = name in bank.trial.more.PACKAGES
            forms[hero] = bank.trial.more.prepared(name, h) if extra else bank.trial.choose(name, h)
            marker = bank.trial.base.hand_group(h, cost, forms[hero]), extra, mode
            if marker in memo and seed not in bank.trial.base.SAMPLE:
                data = memo[marker]
            else:
                try:
                    split = snapshot.recover(
                        (tuple(crew), tuple(forms), hero, s, mode, panels[mode], cost), "hold", extra=extra
                    )
                    require(split.evacuated == paid and previous == split.previous, "different origin")
                    if not paid and split.field.finished == "cleared":
                        data = [split.origin, split.previous, split.data, split.field.tick, 0, [], [], {}]
                    else:
                        data = experiment(split)
                    require(memo.setdefault(marker, data) == data, "invalid shared receipt")
                except Exception as exc:
                    raise ValueError((s, key, mode)) from exc
            require(previous == data[1], "reused dissimilar result")
            yield [s, key, mode, "hold", data]


def part(args):
    study = args[0]
    *files, source, out = map(Path, args[1:-2])
    i, n = map(int, args[-2:])
    require(study in ("pilot", "missing", "roster", "all"), "unknown cohort")
    rows = (
        roster(files, source, i, n, study == "all")
        if study in ("roster", "all")
        else pilot(files, source, i, n, study == "missing")
    )
    records = []
    for row in rows:
        records.append(row)
        if not len(records) % 100:
            (out / f"{i}.count").write_text(str(len(records)))
    (out / f"{i}.json").write_text(json.dumps(records, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(sys.argv[2:])
    else:
        dispatch("sortie_trials", sys.argv[1:-1], int(sys.argv[-1]))
