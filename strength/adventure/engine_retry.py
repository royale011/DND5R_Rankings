"""Bounded pre-removal recovery at L28. The pending party keeps the exact first approach."""

import json
import lzma
import sys
from contextlib import contextmanager, nullcontext
from copy import deepcopy
from itertools import pairwise, permutations
from pathlib import Path
from unittest.mock import patch

from strength.adventure import (
    assignment_entry,
    choice_giant,
    exit_masks,
    landro,
    origin_results,
    same_origin,
    style_report,
    watch_carry,
)
from strength.adventure import style_trials as pilot
from strength.adventure.chain_catalog import read, require
from strength.adventure.ironrot_grid import gap
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

game = pilot.test.bridge.site.engine
ESCAPE = choice_giant.finish
ORDER = ("touch", "dispel")
MODES = ("same", "fast")
FIELDS = (
    "engine",
    "acquired",
    "pieceOut",
    "atDoor",
    "delivered",
    "crossed",
    "dead",
    "paid",
    "arrived",
    "blast",
    "totalSlots",
)
CHAPTER = "adventure/adventure-veor.json"
POINT = "/adventureData/0/data/4/entries/8/entries/"


def stamp():
    points = [
        read(CHAPTER, POINT + k)
        for k in ("5/entries/29/entries/3", "5/entries/29/entries/4", "6/entries/8")
    ]
    require(
        [p["id"] for p in points[:2]] == ["20c", "20d"]
        and "{@dc 15}" in str(points[1])
        and "{@dc 14}" in str(points[1])
        and "1 minute" in str(points[1])
        and "One minute" in str(points[2]),
        "reread the engine",
    )
    require(
        "rest" in read(CHAPTER, POINT + "2/entries/1")
        and "sentinels" in read(CHAPTER, POINT + "6/entries/6/entries/0"),
        "recheck watch",
    )
    return {
        "waiting": digest(
            [read(CHAPTER, POINT + "2"), read(CHAPTER, POINT + "6/entries/6")]
        ),
        "code": sha(Path(__file__).read_bytes()),
        "source": digest(points),
        "arms": ORDER,
        "upstream": [
            sha((m.PUBLIC / "evidence.json").read_bytes())
            for m in (style_report, origin_results)
        ],
        "continuation": {
            t.__name__: sha(Path(t.__file__).read_bytes())
            for t in (game, landro, choice_giant, watch_carry, exit_masks)
        },
    }


def snapshot(g):
    return [
        g.tick,
        g.second,
        sorted(g.absent),
        [list(watch_carry.ledger(p)) for p in g.party],
        [list(p.pos) for p in g.party],
    ]


def care(g, tag):
    """One actual aid window, not a rest or a teleport to an invented muster point."""
    active = [p for p in g.party if p.i not in g.absent]
    if all(p.awake for p in active):
        return True
    if any(p.life.dead for p in active):
        return False
    g.advance()
    for p in active:
        if not p.awake:
            continue
        g.owner = p.i
        p.main = p.bonus = True
        p.spent = False
        if any(not t.hp and not t.life.dead for t in active):
            g.raise_one(p)
    for p in active:
        if p.life.dying:
            p.life.death_save(g.roll(f"recovery/{tag}/death/{p.i}"), g.aura(p))
    return all(p.awake for p in active)


def sequence(g, arm, base, *, face=None, attempt=1):
    key = "recovery" if attempt == 1 else f"recovery/{attempt}"
    require(
        face is None or type(face) is int and 1 <= face <= 20 and arm == "dispel",
        "bad d20 intervention",
    )
    require(
        arm in ORDER and g.steps["engine"] and not g.picked and not g.steps["acquired"],
        "wrong branch",
    )
    clock = g.tick
    helped = care(g, "before")
    active = [p for p in g.party if p.i not in g.absent and p.awake]
    g.advance()
    state = landro.Engine(elapsed=g.tick)
    removal = None
    payer = chosen = -1
    roll = harm = 0
    hp = None
    stop = "needs-care"
    if helped:
        ready = [
            p
            for p in active
            if "Dispel Magic" in p.available
            and p.h.entry.casting is not None
            and 0 < p.slot(3) <= getattr(g, "retry_limit", 3)
        ]
        if arm == "dispel" and ready:
            h = min(ready, key=lambda p: (p.slot(3), -p.h.entry.casting, p.i))
            payer = h.i
            g.owner = payer
            rank = g.spell(h, "Dispel Magic", 3)
            require(3 <= rank <= getattr(g, "retry_limit", 3), "unpaid suppression")
            die = g.roll(f"recovery/dispel/{h.i}") if face is None else face
            roll = die + h.h.entry.casting
            state, _ = landro.act(state, g.tick, "dispel", slot=rank, check=roll)
            g.advance()
        safe = state.suppress_until is not None
        volunteers = [p for p in active if safe or p.hp * 2 > p.life.maximum]
        stop = "bloodied"
        if volunteers:
            # Keep the current physical key holder. A substitute can touch
            # the item but cannot inherit another person's possessions.
            h = max(
                volunteers, key=lambda p: (p.saves[4] - p.aura + g.aura(p), p.hp, -p.i)
            )
            chosen = h.i
            g.owner = h.i
            hp = h.hp
            if safe:
                state, _ = landro.act(state, g.tick, "touch")
            else:
                ok = g.save(h, 4, 15, f"{key}/touch/{h.i}", important=True)
                state, harm = landro.act(
                    state,
                    g.tick,
                    "touch",
                    check=15 if ok else 14,
                    damage=g.rng.dice(f"{key}/psychic/{h.i}", 2, 10),
                )
                g.wound(h, harm, f"{key}/shock/{h.i}", "psychic")
            stop = "failed"
            if state.held:
                require(
                    state.removed == g.tick and state.alert, "wrong detonation clock"
                )
                g.holding = h.i
                g.loose = not h.hp
                g.picked = True
                removal = g.tick
                stop = "removed"
    pickup = snapshot(g)
    require(
        pickup[1] == base[1] and pickup[2] == base[2] and pickup[4] == base[4],
        "invented handoff",
    )
    if removal is not None:
        # Reenter the actual escape with the paid state. Never repeat the approach.
        with patch.object(g, "release_piece", lambda: state):
            end = ESCAPE(g)
        metrics = dict(zip(choice_giant.METRICS, end, strict=True))
        require(
            metrics["acquired"] and metrics["delivered"] <= metrics["atDoor"],
            "unobserved third piece",
        )
        final = [metrics[k] for k in FIELDS] + [
            int(g.hero in g.out),
            int(g.party[g.hero].life.dead),
            g.hero,
            exit_masks.census(g, metrics),
        ]
    else:
        final = None
    return [arm, stop, clock, payer, roll, chosen, hp, harm, removal, pickup, final]


def aid_path(g, p, victim):
    """Round trip on confirmed floor cells only, never across an enemy or onto an ally."""
    if g.sight(p, victim, 5):
        return [list(p.pos)], 0
    if not (p.awake and p.active and victim.active and not p.life.prone):
        return None
    start = tuple(p.pos)
    floor = {tuple(t["start"]) for t in g.shaft}
    blocked = {tuple(t.pos) for t in g.party if t.i not in g.absent and t.i != p.i}
    require(
        start in floor and tuple(victim.pos) in floor and len(floor) == 4,
        "unknown upper floor",
    )
    choices = []
    for size in range(1, len(floor)):
        for moves in permutations(sorted(floor - {start} - blocked), size):
            if gap(g.mode, moves[-1], victim.pos) > 5:
                continue
            out = (start, *moves)
            route = out + out[-2::-1]
            if any(gap(g.mode, a, b) != 5 for a, b in pairwise(route)):
                continue
            diagonal = sum(a[0] != b[0] and a[1] != b[1] for a, b in pairwise(route))
            cost = 5 * (
                len(route) - 1 + (diagonal // 2 if g.mode == "alternating" else 0)
            )
            if cost <= p.speed:
                choices.append((cost, route))
    if not choices:
        return None
    feet, path = min(choices)
    return [list(t) for t in path], feet


@contextmanager
def at_patient(g, p, q, path):
    before = p.pos
    try:
        p.pos = path[len(path) // 2]
        require(g.sight(p, q, 5), "remote aid")
        yield
    finally:
        p.pos = before


def settle(g, assist):
    # The prior intervention already spent one round. Do not charge it twice.
    require(not care(g, "before"), "unnecessary natural recovery")
    present = [p for p in g.party if p.i not in g.absent]
    victims = [p for p in present if not p.hp]
    require(len(victims) == 1 and victims[0].life.dying, "changed casualty")
    victim = victims[0]
    allies = [p for p in present if p.awake]
    paths = {p.i: aid_path(g, p, victim) for p in allies}
    witnesses = [
        p for p in allies if paths[p.i] and (assist == "step" or not paths[p.i][1])
    ]
    rolls = []
    for j in range(1, 6):
        if not victim.life.dying:
            break
        g.advance()
        if assist != "natural":
            for p in sorted(
                witnesses,
                key=lambda p: (-p.h.entry.seat.actor["Medicine"].modifier, p.i),
            ):
                path, feet = paths[p.i]
                check = p.h.entry.seat.actor["Medicine"]
                require(not check.advantage, "review assisted check")
                g.owner = p.i
                with at_patient(g, p, victim, path):
                    face = g.roll(f"triage/{j}/medicine/{p.i}/{victim.i}")
                    score = max(check.floor, face) + check.modifier
                    rolls.append(
                        ["medicine", j, p.i, face, score, feet, path]
                        if assist == "step"
                        else ["medicine", j, p.i, face, score]
                    )
                    if score >= 10:
                        victim.life.stabilize()
                        break
        if victim.life.dying:
            g.owner = victim.i
            face = g.roll(f"triage/{j}/death/{victim.i}")
            bonus = g.aura(victim)
            victim.life.death_save(face, bonus)
            rolls.append(["death", j, victim.i, face, bonus])
    require(not victim.life.dying, "unsettled death saves")
    waited = 0
    if victim.life.stable:
        # A conditional quiet interval only. No automatic rest or new stock.
        waited = g.roll(f"triage/stable/{victim.i}", 4)
        g.tick += 600 * waited
        victim.life.heal(1)
        g.source = None
        for p in present:
            p.inspired = None
            p.flying = False
    expired = g.tick >= 4800 and any("Mage Armor" in dict(p.used) for p in present)
    reason = (
        "dead"
        if victim.life.dead
        else "expiry"
        if expired
        else "wait"
        if waited
        else "wake"
    )
    require(reason == "dead" or victim.hp == 1, "unsupported healing")
    return [
        victim.i,
        len(allies),
        [p.i for p in witnesses],
        rolls,
        waited,
        reason,
        snapshot(g),
    ]


def die_control(g, baseline):
    all_faces = []
    who = baseline[3]
    if who >= 0:
        ability = g.party[who].h.entry.casting
        for d in range(1, 21):
            entry = sequence(deepcopy(g), "dispel", snapshot(g), face=d)
            require(
                entry[3] == who and entry[4] == d + ability, "outcome-selected casting"
            )
            all_faces.append(entry)
        require(baseline in all_faces, "could not reproduce original check")
    return all_faces


def sustain(g, first, faces, with_care):
    # All failed Dispel rolls progress to the exact same touch state here.
    # Execute each d20 separately so that this equivalence can be checked.
    if first is None:
        return []
    rows = []
    for i, r in enumerate(faces or [first]):
        extra = []
        if r[1] == "failed":
            saved = deepcopy(g)
            if with_care:
                recovery = settle(saved, "step")
                require(recovery[5] in ("wake", "wait"), "cannot resume")
                stand_up(saved)
            again = sequence(
                saved, "dispel", snapshot(saved), face=i + 1 if faces else None
            )
            require(again == r, "earlier charge changed")
            hp = sum(t.hp for t in saved.party)
            while again[1] == "failed" and any(
                t.awake and t.hp * 2 > t.life.maximum
                for t in saved.party
                if t.i not in saved.absent
            ):
                require(
                    len(extra) <= hp // 2
                    and all(t.hp for t in saved.party if t.i not in saved.absent),
                    "review repeated contact",
                )
                before = snapshot(saved)
                again = sequence(saved, "touch", before, attempt=len(extra) + 2)
                extra.append(again)
                if again[1] == "failed":
                    require(
                        sum(t.hp for t in saved.party)
                        <= sum(t[0] for t in before[3]) - 2,
                        "nondecreasing attempt",
                    )
        rows.append(extra)
    return rows


def stand_up(g):
    g.advance()
    for p in g.party:
        if p.i not in g.absent:
            require(p.awake and p.speed > 0, "cannot stand")
            p.life.prone = False


def restore(g, assist):
    recovery = settle(g, assist)
    if recovery[5] in ("dead", "expiry") or assist == "natural":
        return [recovery, None, []]
    # Standing and orienting at the same spot precedes any new attempt.
    stand_up(g)
    one = sequence(deepcopy(g), "dispel", snapshot(g))
    return [recovery, one, die_control(g, one)]


@contextmanager
def observe(need):
    actual = game.base.end.full.finish
    cases = []

    def finish(g):
        label = g.condition
        proof = assignment_entry.entrance(g)
        z = actual(g)
        if label not in need:
            return z
        require(
            g.steps["engine"] and not g.steps["acquired"] and not g.picked,
            "entry changed",
        )
        frozen = snapshot(g)
        options = [sequence(deepcopy(g), a, frozen) for a in ORDER]
        all_faces = die_control(g, options[1])
        care_paths = []
        if options[0][1] == "needs-care":
            care_paths = [
                restore(deepcopy(g), assist)
                for assist in ("natural", "adjacent", "step")
            ]
        target, faces = care_paths[-1][1:] if care_paths else (options[1], all_faces)
        extra = sustain(g, target, faces, bool(care_paths))
        high = None
        if target and target[3] < 0:
            variant = deepcopy(g)
            variant.retry_limit = 5
            if care_paths:
                earlier, higher, detail = restore(deepcopy(variant), "step")
                require(earlier == care_paths[-1][0], "changed earlier recovery")
            else:
                higher = sequence(deepcopy(variant), "dispel", frozen)
                detail = die_control(variant, higher)
            if higher[3] >= 0:
                high = [
                    higher,
                    detail,
                    sustain(variant, higher, detail, bool(care_paths)),
                ]
            else:
                require(higher == target, "a missing slot changed earlier decisions")
        require(snapshot(g) == frozen, "mutated earlier path")
        cases.append(
            [label, proof, frozen, options, all_faces, care_paths, extra, high]
        )
        return z

    with patch.object(game.base.end.full, "finish", finish):
        yield cases


def select(x):
    return [
        m
        for m, p in zip(MODES, assignment_entry.outcomes(x), strict=True)
        if p["engine"] and not p["acquired"]
    ]


def needed(doc, kind):
    out = []
    for style, tag, i, load, runs in doc[2]:
        for g, _, paths, _, _, stamps in runs:
            modes = select(paths)
            if modes:
                out.append([kind, style, tag, g, i, load, paths, stamps, modes])
    return out


def inputs():
    with (
        lzma.open(style_report.PUBLIC / style_report.read.TAPE) as a,
        lzma.open(origin_results.PUBLIC / origin_results.TAPE) as b,
    ):
        for j, (case, p, q) in enumerate(zip(pilot.cases(), a, b, strict=True)):
            regular, alt = map(json.loads, (p, q))
            require(regular[:2] == alt[:2] == [case[0], case[1].index(0)], "match")
            yield j, case, needed(regular, "original") + needed(alt, "farmer")


def replay(cfg, case, todo):
    result = []
    if not todo:
        return result
    groups = {
        (kind, a, b): (i, key, crew, slot, plan)
        for kind, providers in (
            ("original", pilot.positions),
            ("farmer", same_origin.archers),
        )
        for a, b, i, key, crew, slot, plan in providers(cfg, case)
    }
    for kind, style, tag, g, i, load, paths, stamps, modes in todo:
        idx, key, crew, slot, plan = groups[kind, style, tag]
        require(
            i == idx and list(pilot.test.pilot.pack_info(plan)) == load,
            "different equipment",
        )
        scope = (
            pilot.try_role(style, slot, tag) if style != "reserve" else nullcontext()
        )
        with scope, pilot.test.pilot.supply.charges(), observe(modes) as views:
            replayed = game.scenario(
                case, i, key, crew, slot, cfg[0][3], cfg[1], g, plan, survey=True
            )
        require(
            replayed == paths
            and [v[0] for v in views] == modes
            and all(
                next(v[1] for v in stamps if v[0] == name) == seal
                for name, seal, *_ in views
            ),
            "wrong baseline",
        )
        result.append([kind, style, tag, g, views])
    return result


if __name__ == "__main__":
    src, out = map(Path, sys.argv[1:3])
    n = int(sys.argv[3])
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()), "external"
    )
    if len(sys.argv) == 4:
        out.mkdir()
        (out / "inputs.txt").write_bytes(encode(stamp()))
        jobs = [
            Job(
                str(i),
                [sys.executable, "-B", __file__, str(src), str(out), str(n), str(i)],
                timeout=5500,
            )
            for i in range(n)
        ]
        errors = [
            x.stderr.decode()[-1542:]
            for x in run_jobs(jobs, n)
            if x.exitcode or x.timed_out or x.error
        ]
        require(not errors, str(errors[:1]))
    else:
        cfg = pilot.test.bridge.setup(src)
        for j, case, items in inputs():
            if j % n == int(sys.argv[4]):
                (out / f"{j}.json").write_bytes(
                    encode([case[0], replay(cfg, case, items)])
                )
