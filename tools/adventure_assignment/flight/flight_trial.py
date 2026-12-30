"""Paid approaches and actual carriers. Existing observations are never ranked by outcome."""

import gzip
import hashlib
import json
import os
import resource
import sys
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from time import perf_counter_ns as tick
from unittest.mock import patch

from compare import physical
from decisions import frozen, meeting, visible
from execute import forbid, old
from lift import Flight, Limit, funding, run_one
from source import GRIDS, inputs

from strength.adventure import (
    assignment_entry,
    choice_giant,
    choice_passage,
    roles_flight,
)
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.storage import ROOT

D = ROOT / "docs/work-notes"
SUBSET = D / "discovery-20261230"


def read(f):
    return json.loads(f.read_bytes())


def supplies(actor, bag):
    kit = old.ledger.kits
    require(kit.kit(actor) == bag, "changed load")
    possible = []
    for pos in (0, 4, 8, 12):
        if (
            tuple((n - 10) // 2 for n in kit.gear.attributes("Artificer", 13, pos))
            != actor.stats
        ):
            continue
        items = kit.gear.kit("Artificer", 13, feat_at=pos)["items"]
        possible.append(
            {n for n, k, w in items if k and n in ("Thieves' Tools", "Tinker's Tools")}
        )
    require(possible and set.intersection(*possible), "casting focus")
    return sorted(set.intersection(*possible))[0]


def enroll(team):
    casters = []
    fighters = []
    for i, c in enumerate(team):
        if c.training == (("Fighter", 13),):
            fighters.append(i)
        if c.training == (("Artificer", 13),) and "Fly" in set(c.spells) | set(
            c.kit.apply().hand.spells
        ):
            casters.append(i)
    return casters, fighters


def find(case, i, config):
    deck, heroes, opt, _, _ = config
    team, slot = old.base.groups.crew(case, opt)
    key, n, shipment = list(old.ledger.assigned(case, deck))[i]
    team[slot] = heroes[key][n][0]
    return tuple(team), slot, key, n, shipment


def candidates(config, original, stage):
    chosen = dict(read(SUBSET / "coverage.json")["sampled"])
    for j, case, trials in inputs(original):
        if (
            stage == "example"
            and j != 238
            or stage == "repeat"
            and (j not in chosen or j == 238)
            or stage == "other"
            and j in chosen
        ):
            continue
        by = {(a[0], a[1]): a for a in trials}
        indexes = (
            [chosen[j]]
            if j in chosen
            else sorted(range(41), key=lambda i: digest(["joint cast", case[0], i]))
        )
        if not {"Artificer", "Fighter"} & set(case[2]):
            # A single added seat cannot fill two distinct single-class positions.
            continue
        for i in indexes:
            legs = [by[i, g] for g in GRIDS]
            if not all(r[-2] for r in legs):
                continue
            people = legs[0][-2]["resources"]
            if not {"Artificer", "Fighter"} <= {x[0] for x in people}:
                continue
            team, slot, key, n, bag = find(case, i, config)
            casters, fighters = enroll(team)
            if not casters or not fighters:
                continue
            require(all(r[2] == n for r in legs), "different loadout")
            owner = legs[0][-2]["key"]
            require(owner == legs[1][-2]["key"], "unstable carrier")
            provider = min(casters)
            runner = min(fighters, key=lambda x: (x != owner, x))
            yield j, i, case, legs, team, slot, key, n, bag, provider, runner
            break


def costs(scene, provider, payer):
    p = scene.party[provider]
    options = [3, 4]
    valid = [n for n in options if funding(p, n, payer)]
    return valid


def service(entry, plan, pin, history, targets, rope=True, impact=True):
    try:
        return run_one(entry, plan, pin, history, targets, rope, impact)
    except Limit as exc:
        return {"unsettled": str(exc)}


def attempt(c, record, team, slot, key, shipment, provider, runner, config):
    _, _, _, cost, boards = config
    i, g, num, start, at, pin, view, archive = record
    forms = [""] * 4
    hero = team[slot]
    forms[slot] = old.ledger.roles_loadout.choose(key[0], hero)
    short = hero.far and hero.far.name in old.draw.firing.FOCUS
    with (
        old.draw.firing.stop_short(slot, hero, Counter()) if short else nullcontext(),
        old.ledger.crew.configure(key, hero, forms, slot, "live", Counter()),
        old.base.kits.travel(shipment),
        old.base.tr.policy("area", c[0], Counter()),
    ):
        entry = Flight(team, cost, g, c[0], boards[g], slot, "ordinary")
        entry.ledger = []
        history = Counter()
        if not entry.enter() and entry.steps["mouth"]:
            entry.restart(history)
        require(
            entry.steps["engine"]
            and not entry.absent
            and assignment_entry.entrance(entry) == start
            and entry.tick == at,
            "not the same approach",
        )
        ordered = roles_flight.Departure.arrange(entry)
        entry.backups = [p.i for p in ordered]
        require(
            frozen(entry) == pin
            and digest(visible(entry, ordered, shipment)[0]) == digest(view),
            "unequal departure",
        )
        entry.rendezvous = meeting(entry, shipment)
        entry.provider = provider
        entry.payer = view["payer"]
        entry.tool = supplies(team[provider], shipment.equipment[provider])
        caster = entry.party[provider]
        receiver = entry.party[runner]
        require(
            caster.awake
            and not caster.focus
            and not caster.rage
            and not caster.silenced
            and not caster.spent
            and "Fly" in caster.available
            and entry.source is None
            and receiver.awake
            and all(not h.flying for h in entry.party),
            "source busy",
        )
        require(
            entry.second == runner or entry.rendezvous[2][runner] >= 400, "carry weight"
        )
        card = dict(
            grid=g,
            provider=provider,
            runner=runner,
            hero=slot,
            clock=entry.tick,
            owner=entry.second,
            entrance=start,
            order=entry.backups,
            quick=view["quick"],
            route=[v["costs"] for v in entry.shaft],
            muscles=[t.h.entry.seat.actor["Athletics"].modifier for t in entry.party],
            climbing=[bool(t.h.climbing) for t in entry.party],
            walls=[bool(t.h.running) for t in entry.party],
            dash=[bool(t.h.entry.seat.swift) for t in entry.party],
            slots=[t.slots[:] for t in entry.party],
            hp=[t.hp for t in entry.party],
            maxHP=[t.life.maximum for t in entry.party],
            roles=[t.card.training for t in entry.party],
            ac=[t.ac for t in entry.party],
            speed=[t.speed for t in entry.party],
            casterCon=caster.saves[2] - caster.aura,
            auras=[q.aura for q in entry.party],
            advantage=bool(caster.card.mind),
            flash=caster.stock["flash"],
            bonus=caster.aid.flash,
            gear=entry.tool,
            spare=entry.rendezvous[2],
            feather=["Feather Fall" in t.available for t in entry.party],
            spent=[len(t.used) for t in entry.party],
            priorInspiration=[
                bool(t.inspired and entry.moment() < t.inspired[1]) for t in entry.party
            ],
            priorReaction=[bool(t.react) for t in entry.party],
            previous=pin,
            at=at,
            payer=entry.payer,
            knot=entry.knot,
            positions=entry.rendezvous[:2],
        )
        fast = view["quick"]
        quick = [fast, fast, int(fast != entry.second)]
        both = [runner, runner, int(runner != entry.second)]
        branches = {}
        for kind, plan in [("fast", quick), ("ground", both)]:
            result = service(entry, plan, pin, history, ())
            if kind == "fast":
                require(
                    physical(result["receipt"]) == physical(archive["fast"]),
                    "baseline mismatch",
                )
            branches[kind] = result
        card["affordable"] = costs(entry, provider, entry.payer)
        for tag, participants in (
            ("lift", [runner]),
            ("self", [provider]),
            ("dual", [provider, runner]),
        ):
            if 2 + len(participants) not in card["affordable"]:
                continue
            flight = service(entry, both, pin, history, participants)
            branches[tag] = flight
            if "unsettled" not in flight:
                if any(e[2] == "contact" for e in flight["log"]):
                    branches[tag + "Plain"] = service(
                        entry, both, pin, history, participants, impact=False
                    )
                event = next((ev for ev in flight["log"] if ev[2] == "start"), None)
                if event and event[-3] != event[-2]:
                    branches[tag + "PriorLine"] = service(
                        entry, both, pin, history, participants, False
                    )
        require(frozen(entry) == pin, "mutated state")
    return [card, branches]


def build(roles, original, stage, output):
    t = tick()
    require(stage in ("example", "repeat", "other"), "scope")
    output.mkdir()
    deck, _, (heroes, opt, _, cost) = old.ledger.prepare(roles)
    boards, geo = choice_giant.verify_geometry()
    require(not geo["quarantined"], "quarantine")
    config = old.ledger.bundles(deck), heroes, opt, cost, boards
    cases = old.draw.fresh()
    manifest = []
    with (
        patch.object(choice_passage.Journey, "arrange", forbid),
        patch.object(old.FinalRoom, "arrange", forbid),
    ):
        for j, i, c, legs, team, slot, key, n, bag, provider, runner in candidates(
            config, original, stage
        ):
            require(digest(cases[j]) == digest(c), "replaced position")
            out = [j, i, n, c]
            for r in legs:
                try:
                    out.append(
                        attempt(c, r, team, slot, key, bag, provider, runner, config)
                    )
                except Exception:
                    print("inspect", j, i, r[1], flush=True)
                    raise
            data = encode(out)
            location = output / f"{j}.gz"
            with location.open("xb") as f:
                f.write(gzip.compress(data, mtime=0))
                f.flush()
                os.fsync(f.fileno())
            require(gzip.decompress(location.read_bytes()) == data, "write")
            manifest.append([j, i, digest(out)])
    facts = dict(
        eligible=False,
        stage=stage,
        records=manifest,
        checks={
            k: hashlib.sha256(Path(__file__).with_name(k).read_bytes()).hexdigest()
            for k in ("lift.py", "plan.md", "flight_trial.py")
        },
    )
    (output / "signed.json").write_bytes(encode(facts))
    print(
        stage,
        len(manifest),
        digest(facts),
        tick() - t,
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]))
