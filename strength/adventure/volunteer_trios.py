"""Re-run the two L13 assignments with each base class in the rotating seat."""

import json
import sys
from collections import Counter
from contextlib import nullcontext
from pathlib import Path
from unittest.mock import patch

if __package__:
    from . import volunteer_packs as kits
else:
    import volunteer_packs as kits

from strength.adventure import choice_continue as end
from strength.adventure import choice_people as groups
from strength.adventure import choice_station as post
from strength.adventure import lane_trios as tr
from strength.adventure import timely_trials as timing
from strength.adventure.chain_catalog import require
from strength.adventure.secure_people import Status
from strength.adventure.validation import digest
from strength.physical_workers import Job, run_jobs
from strength.storage import ROOT

DETAIL = (
    "patrol",
    "arrived",
    "clear",
    "home",
    "den",
    "mouth",
    "acquired",
    "task",
    "safe",
    "dead",
    "open",
    "slots",
    "confirmed",
    "loss",
    "wait",
    "paid",
    "portal",
    "secondDay",
    "departed",
    "jet",
    "held",
    "short",
    "late",
    "reach",
    "ready",
    "signal",
)


def expedition(party, hero, seed, mode, board, cost, paths, day, forms=None):
    if day == "station":
        game, route = timing.path(
            party, forms or [""] * 4, hero, seed, mode, board, cost, False
        )
        v = post.finish(game, party, hero, seed, board, route, "ordinary")
        state = Status.reconcile(15, v["safe"], v["dead"])
        return Counter(
            patrol=v["patrol"],
            arrived=v["arrived"],
            clear=v["clear"],
            home=v["home"],
            task=v["delivery"],
            safe=state.safe.bit_count(),
            dead=state.dead.bit_count(),
            open=state.open.bit_count(),
            slots=v["slots"],
            confirmed=state.safe,
            loss=state.dead,
            paid=v["slot"] + v["spentScroll"],
            portal=v["home"],
            departed=v["courier"],
            reach=v["alliance"],
            ready=v["direct"],
            signal=v["pickup"],
        )
    e = end.Remainder(party, cost, mode, seed, paths, hero, "ordinary")
    ledger = Counter()
    if not e.enter() and e.steps["mouth"]:
        e.restart(ledger)
    v = dict(zip(end.full.METRICS, end.full.finish(e), strict=True))
    secured = 0
    if v["delivered"]:
        living = (
            [p.i for p in e.party if p.awake] if e.stats["arrived"] else sorted(e.out)
        )
        require(
            len(living) == v["crossed"] and {e.holding, e.second} <= set(living),
            "missing handoff",
        )
        secured = sum(1 << i for i in living)
    lost = sum(1 << p.i for p in e.party if p.life.dead)
    return Counter(
        den=v["den"],
        mouth=v["mouth"],
        acquired=v["acquired"],
        task=v["delivered"],
        safe=v["crossed"],
        dead=v["dead"],
        open=v["pending"],
        slots=v["totalSlots"],
        confirmed=secured,
        loss=lost,
        wait=ledger["hoursWaited"],
        paid=v["paid"],
        portal=v["arrived"],
        secondDay=v["secondDay"],
        departed=v["pieceOut"],
        jet=v["jet"],
        held=v["takenBy"],
        short=ledger["short"],
        late=v["missingStores"],
        reach=v["atDoor"],
        ready=v["engine"],
        signal=v["handoff"],
    )


def prepare(src):
    jobs, opt, panels, cost = timing.load(
        [src / n for n in tr.NAMES], src / "health", "whole"
    )
    cards = {k[0]: h for k, h in jobs if k[0] in opt}
    paths, report = end.full.verify_geometry()
    require(
        len(cards) == 14
        and set(cards) == set(opt)
        and all(cards[k] == opt[k] for k in cards),
        "changed basic hands",
    )
    require(
        not report["quarantined"] and set(panels) == set(paths) == set(tr.MODES),
        "geometry",
    )
    return cards, opt, panels, cost, paths


def run(case, cards, opt, panels, cost, paths):
    seed = case[0]
    team, hero = groups.crew(case, opt)
    results = []
    for label, hands in cards.items():
        h = team[hero] = timing.base.Stream(seed).hand(hands, hero)
        idx = next(n for n, (card, _) in enumerate(hands) if card == h)
        cargo = kits.provision(tuple(kits.kit(h) for h in team))
        names = tuple(p.name for p in cargo.equipment)
        try:
            kits.climb.loadout(names)
        except ValueError as e:
            require(str(e) == "no carrier", "different failure")
            blocked = True
        else:
            blocked = False
        for day in tr.DAYS:
            arm = "area" if day == "colossus" else "space"
            for mode in tr.MODES:
                try:
                    variants = []
                    for method in ("extra", "stock", "paid"):
                        if method == "extra" and day == "colossus" and blocked:
                            variants.append(None)
                            continue
                        if (method == "stock" and day == "station") or (
                            method == "paid" and "Sorcerer" not in names
                        ):
                            variants.append(variants[-1])
                            continue
                        stats = Counter()
                        with (
                            tr.policy(arm, seed, stats),
                            kits.travel(cargo)
                            if day == "colossus" and method != "extra"
                            else nullcontext(),
                            patch.object(kits.fort_units.Body, "__init__", kits.prepaid)
                            if method == "paid"
                            else nullcontext(),
                        ):
                            v = expedition(
                                tuple(team),
                                hero,
                                seed,
                                mode,
                                panels[mode],
                                cost,
                                paths[mode],
                                day,
                            )
                        state = Status.reconcile(15, v["confirmed"], v["loss"])
                        require(
                            [
                                i.bit_count()
                                for i in (state.safe, state.dead, state.open)
                            ]
                            == [v["safe"], v["dead"], v["open"]],
                            "invalid persons",
                        )
                        variants.append(
                            [v[k] for k in DETAIL] + [stats[k] for k in tr.OBSERVED]
                        )
                    results.append([label, idx, day, mode, variants])
                except Exception as err:
                    raise ValueError((case, label, day, mode)) from err
    return [seed, results]


def part(src, out, i, n, limit):
    cfg = prepare(src)
    for case in groups.cases("fresh")[:limit][i::n]:
        target = out / (str(case[0]) + ".json")
        row = run(case, *cfg)
        scratch = target.with_suffix(".part")
        scratch.write_text(json.dumps(row, separators=(",", ":")))
        scratch.rename(target)


def execute(src, out, n, limit=572):
    require(
        not out.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16
        and limit in (16, 572),
        "wrong setup",
    )
    out.mkdir()
    jobs = [
        Job(
            str(i),
            (
                sys.executable,
                "-B",
                __file__,
                "part",
                str(src),
                str(out),
                str(i),
                str(n),
                str(limit),
            ),
            timeout=3600,
        )
        for i in range(n)
    ]
    for row in run_jobs(jobs, n):
        require(row.exitcode == 0, str(row.stderr[-1950:]))
    rows = [
        json.loads((out / (str(c[0]) + ".json")).read_bytes())
        for c in groups.cases("fresh")[:limit]
    ]
    print(len(rows), digest(rows))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        part(Path(sys.argv[2]), Path(sys.argv[3]), *map(int, sys.argv[4:]))
    else:
        execute(Path(sys.argv[1]), Path(sys.argv[2]), *map(int, sys.argv[3:]))
