"""Recreate the paid approach once, then use the same declared party and dice in each branch."""

import gzip
import json
import os
import resource
import sys
from collections import Counter
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
from time import perf_counter_ns
from unittest.mock import patch

from compare import physical
from decisions import frozen, meeting
from execute import forbid, old
from flight_trial import find, supplies
from inspect_plans import selected
from lift import run_one
from source import GRIDS, inputs
from wall import ATTEMPTS, Exit, inventory, nominate, supported_movement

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


def read(file):
    return json.loads(
        gzip.decompress(file.read_bytes())
        if file.suffix == ".gz"
        else file.read_bytes()
    )


def select(archive, phase):
    count = Counter()
    first = []
    previous = read(D / "discovery-20261230/coverage.json")["sampled"]
    if phase == "flight":
        goals = {r[1]: r[2] for r in read(D / "flight-20261230/events.json.gz")}
    for j, case, trial in inputs(archive):
        if phase == "flight":
            if j not in goals:
                continue
            i = goals.pop(j)
        else:
            i = next(k for k in range(41) if selected(j, k))
        pairs = {x[1]: x for x in trial if x[0] == i and x[-2]}
        if len(pairs) != 2:
            continue
        count[j // 286, i] += 1
        n = count[j // 286, i]
        if phase != "flight":
            if n == 1:
                first.append([j, i])
            if n > 2 or (phase == "pilot" and j != 238):
                continue
        yield (
            j,
            i,
            case,
            pairs,
            ("flight" if phase == "flight" else "first" if n == 1 else "second"),
        )
    require(not goals if phase == "flight" else first == previous, "sample drift")


def episode(case, source, team, seat, role, cost, boards, bag, phase, flying):
    i, mode, number, entry, at, pin, view, previous = source
    hero = team[seat]
    short = hero.far and hero.far.name in old.draw.firing.FOCUS
    forms = [""] * 4
    forms[seat] = old.ledger.roles_loadout.choose(role[0], hero)
    with (
        old.draw.firing.stop_short(seat, hero, Counter()) if short else nullcontext(),
        old.ledger.crew.configure(role, hero, forms, seat, "live", Counter()),
        old.base.kits.travel(bag),
        old.base.tr.policy("area", case[0], Counter()),
    ):
        g = Exit(team, cost, mode, case[0], boards[mode], seat, "ordinary")
        g.ledger = []
        history = Counter()
        if not g.enter() and g.steps["mouth"]:
            g.restart(history)
        require(
            g.tick == at and assignment_entry.entrance(g) == entry, "starting state"
        )
        start = [p.stock["inspire"] for p in g.party]
        prior_dice = [inventory(p) for p in g.party]
        g.backups = [p.i for p in roles_flight.Departure.arrange(g)]
        g.rendezvous = meeting(g, bag)
        require(
            g.backups == view["base"] and g.tick == view["at"] and frozen(g) == pin,
            "changed preparation",
        )
        recipient = view["quick"]
        if flying:
            origin = flying[0]
            require(
                origin["grid"] == mode and origin["previous"] == pin, "flight basis"
            )
            recipient = origin["runner"]
            g.provider = origin["provider"]
            g.payer = view["payer"]
            g.tool = supplies(team[g.provider], bag.equipment[g.provider])
        plan = [recipient, recipient, int(recipient != g.second)]
        profile, (choice, reason) = nominate(g, recipient)
        data = dict(
            assigned=plan,
            cards=profile,
            gear=[p.card.training for p in g.party],
            basis=pin,
            lead=choice,
            reason=reason,
            at=g.tick,
            knot=g.knot,
            actor=seat,
            grantsBefore=start,
            priorDice=prior_dice,
            grantsAfter=[p.stock["inspire"] for p in g.party],
            opening=[inventory(p) for p in g.party],
            flashes=[p.aid.flash for p in g.party],
        )

        def once(tag, kind, aid, targets):
            g.directive = {"ordinary": None, "carrier": recipient, "field": choice}[
                kind
            ]
            g.method_check = aid
            t = run_one(g, plan, pin, history, targets)
            require(frozen(g) == pin, "reused mutated state")
            t["extra"] = [a for a in t["log"] if a[2] == "line"]
            t["log"] = [a for a in t["log"] if a[2] != "line"]
            t["test"] = [kind, aid, list(targets)]
            return t

        outcomes = {}
        if phase == "flight":
            for initial in ("ground", "lift"):
                part = [] if initial == "ground" else [recipient]
                for aid in (
                    "none",
                    "flashFirst",
                    "team",
                    "teamBard",
                    "teamOnce",
                    "teamExtra",
                ):
                    name = initial + "-" + aid
                    row = once(name, "ordinary", aid, part)
                    if aid == "none":
                        require(
                            all(
                                row[k] == flying[1][initial][k]
                                for k in ("receipt", "log", "terminal")
                            ),
                            "crossed control",
                        )
                    outcomes[name] = row
            return data, outcomes
        tests = (
            [("ordinary", tag) for tag in ATTEMPTS]
            if phase in ("pilot", "support")
            else [
                (a, b)
                for a in ("ordinary", "carrier", "field")
                for b in ("none", "flashFirst", "team")
            ]
        )
        for kind, aid in tests:
            tag = kind + "-" + aid
            row = once(tag, kind, aid, ())
            if kind == "ordinary" and aid == "none":
                require(
                    physical(row["receipt"]) == physical(previous["fast"]),
                    "other control",
                )
            outcomes[tag] = row
        return data, outcomes


def run(roles, archive, phase, out):
    t = perf_counter_ns()
    require(phase in ("pilot", "support", "rope", "flight"), "phase")
    out.mkdir()
    deck, _, (heroes, opt, _, cost) = old.ledger.prepare(roles)
    boards, geo = choice_giant.verify_geometry()
    require(not geo["quarantined"], "grid")
    config = old.ledger.bundles(deck), heroes, opt, cost, boards
    lineage = old.draw.fresh()
    manifest = []
    flights = {}
    if phase == "flight":
        flights = {
            j: (a, b)
            for s, j, i, n, c, a, b in read(D / "flight-20261230/events.json.gz")
        }
    with (
        patch.object(choice_passage.Journey, "arrange", forbid),
        patch.object(old.FinalRoom, "arrange", forbid),
        patch.object(choice_passage.Journey, "move", supported_movement()),
    ):
        for j, i, case, records, batch in select(archive, phase):
            require(digest(case) == digest(lineage[j]), "old campaign")
            team, seat, role, num, bag = find(lineage[j], i, config)
            doc = [j, i, num, batch, case]
            for ix, g in enumerate(GRIDS):
                require(records[g][2] == num, "hand")
                try:
                    doc.append(
                        episode(
                            case,
                            records[g],
                            team,
                            seat,
                            role,
                            cost,
                            boards,
                            bag,
                            phase,
                            flights[j][ix] if flights else None,
                        )
                    )
                except Exception:
                    print(j, i, g, flush=True)
                    raise
            raw = encode(doc)
            p = out / f"{j}.gz"
            with p.open("xb") as f:
                f.write(gzip.compress(raw, mtime=0))
                f.flush()
                os.fsync(f.fileno())
            require(gzip.decompress(p.read_bytes()) == raw, "readback")
            manifest.append([j, i, digest(doc)])
    meta = dict(
        eligible=False,
        phase=phase,
        records=manifest,
        shared=sha256(
            (Path(__file__).parent.parent / "flash.py").read_bytes()
        ).hexdigest(),
        program={
            k: sha256(Path(__file__).with_name(k).read_bytes()).hexdigest()
            for k in ("run_wall.py", "recipient.py", "wall.py", "plan.md")
        },
    )
    (out / "signed.json").write_bytes(encode(meta))
    print(
        phase,
        len(manifest),
        digest(meta),
        perf_counter_ns() - t,
        resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3], Path(sys.argv[4]))
