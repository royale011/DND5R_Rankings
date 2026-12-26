"""Price the observers' turns from the scout's actual displacement and local evidence."""

import math
from fractions import Fraction
from functools import lru_cache
from itertools import pairwise, product

from . import bearing_defense as posts
from . import dens_grid as board
from . import grid_policy as grid
from . import treasury_audit as floor
from . import wing_staff as actors
from .field_profiles import require
from .grasp_audit import dice

EYES = "vault-assassin/0"
MAGE = "vault-mage/0"
ROOM = {k: v for k, v in posts.PROFILES.items() if k.startswith("vault")}
GUARDS = {f"{k}/{i}": pt for k, (pts, _) in ROOM.items() for i, pt in enumerate(pts)}
# The last lit cells by the western door. Deliberately no new diagonal
# opening on either side of the one-cell threshold.
FREE = board.FREE | {
    (x, y)
    for y, lo, hi in (
        (49, 42, 47),
        (50, 40, 47),
        (51, 39, 46),
        (52, 39, 44),
        (53, 38, 43),
    )
    for x in range(lo, hi + 1)
}


@lru_cache(maxsize=4000)
def ray(a, i):
    if not 51 <= i <= 74:
        return False
    b = board.TRACK[i]
    if i <= 66:
        return board.segment(a, tuple(b))
    for x, y in product((-25, 25), repeat=2):
        for dx, dy in [(0, 0), *product((-24, 24), repeat=2)]:
            coords = [(a[0] * 10 + x, b[0] * 10 + dx), (a[1] * 10 + y, b[1] * 10 + dy)]
            points = [0, 1]
            for u, v in coords:
                lo, hi = sorted((u, v))
                points.extend(
                    Fraction(c - u, v - u)
                    for c in range(lo // 50 * 50 - 25, hi, 50)
                    if lo < c < hi
                )
            for lo, hi in pairwise(sorted(points)):
                mid = Fraction(lo + hi, 2)
                q = [(u + (v - u) * mid) / 50 for u, v in coords]
                if tuple(math.floor(t + Fraction(1, 2)) for t in q) not in FREE:
                    break
                if lo == hi and any(
                    cell not in FREE
                    for cell in product(*[(math.floor(t), math.ceil(t)) for t in q])
                ):
                    break
            else:
                return True
    return False


def sees(pt, i):
    return ray(tuple(pt), i)


def order(seed):
    face = 1 + dice(seed, "bearing/alarm/hero", 1, 20)
    scores = [
        [k, v[1][0] + dice(seed, "dens/join/" + k, 1, 20)] for k, v in ROOM.items()
    ]
    turn = sorted(scores, key=lambda z: (z[1] >= face, -z[1]))
    ring = [f"{k}/{i}" for k, _ in turn for i in range(len(ROOM[k][0]))]
    return {"target": face, "scores": scores, "ring": ring}


def staff(m, first, proof, cfg):
    visit = first["visit"]
    inspect = next(
        (
            r
            for r in visit["turns"]
            if r["phase"] == "out"
            and r["action"] == "search"
            and r["cells"][-1] == [305, 230, 0]
        ),
        None,
    )
    prior = bool(
        inspect and visit["cue"] and first["log"]["opened"] and not visit["alarm"]
    )
    moves = []
    ready = 0
    for job in visit["assignments"]:
        due = job["due"]
        ready = max(ready, due)
        if job["state"] == "home":
            continue
        require(job["state"] == "back", "guard still on duty elsewhere")
        pts = next(v["cells"] for v in reversed(visit["turns"]) if v["id"] == job["id"])
        here = floor.cells(pts[-1])
        dest = floor.cells(job["origin"])
        other = [floor.cells(x) for x in GUARDS.values() if x != job["origin"]]
        while here != dest:
            path = floor.path(m, here, dest, "around")
            walk, feet = floor.advance(m, path, 30, "around", other)
            grid.consistent(
                feet > 0 and len(moves) < 8 and due <= first["end"],
                "missed return to post",
            )
            here = walk[-1]
            moves.append(
                {
                    "at": due,
                    "who": job["id"],
                    "cells": [floor.p(x) for x in walk],
                    "feet": feet,
                }
            )
            ready = max(ready, due)
            due += 6
    grid.consistent(proof["home"] == moves, "displaced sentry")
    cast = None
    if cfg["prep"] == "always":
        cast = first["end"] // 600 * 600
    elif cfg["prep"] == "door" and prior:
        cast = ready + 12
    require(
        proof["at"] == first["end"]
        and proof["prior"] == prior
        and proof["inspect"] == ([inspect["id"], inspect["at"]] if inspect else None)
        and proof["cast"] == cast,
        "foreknowledge of scout",
    )
    return cast + 600 if cast is not None else None


@lru_cache(maxsize=128)
def distances(m, start):
    path = [floor.p(x) for x in floor.path(m, floor.cells(start), floor.WEST, "around")]
    result = []
    for role, (pts, _) in posts.PROFILES.items():
        if not role.startswith("cave"):
            continue
        for j, pt in enumerate(pts):
            choices = []
            for i in range(80, 102):
                if not posts.lane(pt, board.TRACK[i]):
                    continue
                route = path + board.TRACK[67 : i + 1]
                # A single sound distance, not a turn's movement debt.
                lengths = [
                    sorted(
                        (abs(x - y) // 5 for x, y in zip(a, b, strict=True)),
                        reverse=True,
                    )
                    for a, b in pairwise([*route, pt])
                ]
                cost = sum(v[0] for v in lengths)
                if m == "alternating":
                    cost += sum(v[1] for v in lengths) // 2
                choices.append((5 * cost, i))
            feet, at = min(choices)
            result.append([f"{role}/{j}", at, feet])
    return path, result


def sound(m, seed, mode, pos):
    path, listeners = distances(m, tuple(pos))
    ds = [dice(seed, "lookout/call", j, 6) for j in (1, 2)]
    radius = sum(ds) * {"local": 0, "voice": 10, "shout": 50}[mode]
    return {
        "ds": ds,
        "radius": radius,
        "from": pos,
        "path": path,
        "listeners": [[*row, row[2] <= radius] for row in listeners],
    }


def follow(m, points, id_, known, adjacent):
    origin = points[id_]
    goal = board.TRACK[min(66, max(56, known))]
    obstacles = tuple(floor.cells(x) for k, x in points.items() if k != id_)
    trace = floor.path(
        m, floor.cells(origin), floor.cells(goal), "around", obstacles=obstacles
    )
    if not trace and adjacent and floor.cells(goal) == floor.WEST:
        for target in [(49, 49), (50, 49)]:
            trace = floor.path(
                m, floor.cells(origin), target, "around", obstacles=obstacles
            )
            if trace:
                break
    if not trace:
        return None
    took, feet = floor.advance(m, trace, 30, "around", obstacles)
    points[id_] = floor.p(took[-1])
    return {"cells": [floor.p(x) for x in took], "feet": feet}


def sightings(route, bard):
    signals = []
    seen = set()
    prior = 132
    hides = route["hides"]
    outside = (
        route.get("cave")
        if bard
        else next(
            (q for q in route["noticed"] if q["post"] == "B2" and q["dir"] == -1), None
        )
    )
    for i, t, *_ in route["legs"]:
        d = 1 if i > prior else -1
        prior = i
        if not 51 <= i <= 74 or d in seen:
            continue
        scores = [] if bard else [k["dc"] for k in hides if k["at"] <= t and k["dc"]]
        dc = route["dc"] if bard else scores[-1]
        if d == -1 and outside:
            dc = 0
        if dc <= 16 and sees(GUARDS[EYES], i):
            signals.append((i, d, t, dc))
            seen.add(d)
    return signals


def windows(m, job, first, f, bard=False, adjacent=False):
    seat, _, _, q = job
    seed = q["world"]["seed"]
    cfg = q["world"]["situation"]["lookout"]
    w = f["lookout"]
    init = order(seed)
    require(init == w["order"], "changed initiative")
    deadline = staff(m, first, w["initial"], cfg)
    previous = None
    trigger = None
    actions = sightings(f, bard)
    require(len(actions) == len(w["windows"]), "unobserved contact")
    for (i, d, t, dc), rec in zip(actions, w["windows"], strict=True):
        require(
            trigger is None
            and dc == rec["dc"]
            and d == rec["dir"]
            and rec["i"] == i
            and rec["at"] == t
            and rec["observer"] == EYES,
            "different observer",
        )
        turn = next(row for row in f["turns"] if row[0] == t)
        end = turn[2]
        trail = [j for j in range(i, end + d, d) if sees(GUARDS[EYES], j)]
        direct = [j for j in trail if dc <= 14 and sees(GUARDS[MAGE], j)]
        grid.consistent(
            rec["turnEnd"] == end
            and rec["trail"] == trail
            and rec["direct"] == (direct[-1] if direct else None),
            "mistaken line of sight",
        )
        dark = i == 51 and trail[1:2] == [52]
        repeat = bool(
            previous
            and dark
            and previous[0] >= 66
            and previous[1] < 66
            and t - previous[2] <= 600
        )
        require(
            rec["fromDark"] == dark
            and rec["repeat"] == repeat
            and rec["before"] == deadline,
            "shared memory or unearned focus",
        )
        if previous:
            require(t >= previous[-1], "free post reset")
        signal = None
        points = GUARDS.copy()
        back = 0
        actual = iter(rec["turns"])
        for n, who in enumerate(init["ring"]):
            r = next(actual)
            pos = points[who]
            at = t + 6 * int(dict(init["scores"])[who.split("/")[0]] >= init["target"])
            require(
                r["id"] == who and r["at"] == at and r["from"] == pos, "borrowed turn"
            )
            active = who == EYES or signal is not None or bool(who == MAGE and direct)
            source = (
                trail[-1]
                if who == EYES
                else signal
                if signal is not None
                else direct[-1]
                if direct
                else None
            )
            known = (end if sees(pos, end) else source) if active else None
            if who == EYES:
                signal = known
            require(
                r["known"] == known and r["aid"] == (known if who == EYES else None),
                "omniscient pursuit",
            )
            motion = None
            view = False
            feet = None
            expected = None
            reason = None
            if active and who in (EYES, MAGE):
                if cfg["mobile"] and (
                    not sees(pos, end)
                    or who == MAGE
                    and board.span(m, pos, board.TRACK[end]) > 30
                ):
                    motion = follow(m, points, who, known, adjacent)
                view = sees(points[who], end)
                if view:
                    feet = board.span(m, points[who], board.TRACK[end])
                if who == EYES:
                    expected = "search" if view else "look-at-opening"
                    if view and (
                        cfg["infer"] == "positive"
                        or cfg["infer"] == "repeat"
                        and repeat
                    ):
                        reason = "repeat" if repeat else "behaviour-control"
                elif deadline is None or at >= deadline:
                    expected = "cast"
                    deadline = at + 600
                elif view and feet <= 30:
                    expected = "aura"
                    present = (
                        seat == actors.AU
                        or bard
                        or (
                            q["world"]["situation"]["wing"]["quiet"]
                            if d < 0
                            else f["focus"] == "Pass without Trace"
                        )
                    )
                    if cfg["detect"] == "inclusive" or present:
                        reason = "visible-aura"
                else:
                    expected = "watch"
            back = max(back, at + 6 * int(bool(motion)))
            grid.consistent(
                (r["motion"], r["see"], r["feet"]) == (motion, view, feet),
                "guard movement or range",
            )
            require(
                (r["action"], r.get("reason")) == (expected, reason),
                "free search or aura",
            )
            if reason:
                trigger = {
                    "id": who,
                    "at": at,
                    "reason": reason,
                    "positions": points,
                    "remaining": init["ring"][n + 1 :],
                    "call": sound(m, seed, cfg["sound"], points[who]),
                }
                break
        require(
            next(actual, None) is None and rec["after"] == deadline,
            "extra check or altered concentration",
        )
        previous = (i, trail[-1], t, back)
    grid.consistent(w["alarm"] == trigger, "unjustified warning or range")
    return trigger


def initiative_table():
    """Independent, exact order opportunities. No creature is guaranteed to see or decide."""
    out = []
    for face in range(1, 21):
        continuous = fresh = before = ties = 0
        actor = face + 1
        for witness, mage in product(range(11, 31), range(3, 23)):
            # A tie between guards uses the published team list (mage first).
            tiers = sorted(
                [("scout", actor), ("mage", mage), ("assassin", witness)],
                key=lambda row: (
                    -row[1],
                    {"mage": 0, "assassin": 1, "scout": 2}[row[0]],
                ),
            )
            order = [v[0] for v in tiers]
            first = order.index("scout")
            ring = order[first + 1 :] + order[:first]
            continuous += ring == ["assassin", "mage"]
            fresh += order == ["assassin", "mage", "scout"]
            before += order.index("assassin") < first
            ties += witness == mage
        out.append(
            {
                "owlRoll": face,
                "owlInitiative": actor,
                "possibilities": 400,
                "ongoing": continuous,
                "fresh": fresh,
                "witnessBeforeOwl": before,
                "tiedGuards": ties,
            }
        )
    return out
