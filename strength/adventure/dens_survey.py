"""Rebuild each decision to stop. Never count a glimpse as a successful report."""

import itertools

from . import dens_grid as grid
from . import treasury_sight as old
from .field_profiles import require
from .grasp_audit import dice
from .grid_policy import consistent

POSTS = [(52, 53), (52, 54), (53, 54), (54, 54), (54, 53), (55, 53), (54, 52)]
ENTRY = (160, 90, 0)


def point(i, bird):
    return [*grid.TRACK[i][:2], 5 if bird and i < 51 else 0]


def listen(m, seed, plan, bird, dc, i, p):
    if i > grid.WEST:
        x, y, _ = p
        post = "B1" if x >= 270 else "B2" if y >= 290 else None
        if not post or post == "B1" or dc > 15:
            return None, None
        d = old.lane.distance(m, grid.COVE - i, "Pirate Captain")
        radius = 5 * sum(old.old.die(seed, "approach/B2/in", n, 6) for n in (1, 2))
        return ("B2" if d <= radius else None), None
    if i >= 51:
        radius = 5 * sum(dice(seed, "inbound/hear/" + str(i), n, 6) for n in (1, 2))
        for j, (x, y) in enumerate(POSTS):
            t = (5 * x, 5 * y, 0)
            heard = grid.span(m, t, p) <= radius
            watching = plan == "lookout" and j == 6
            if grid.segment(t, tuple(p)) and (
                watching or ((bird or heard) and dc <= [11, 11, 11, 11, 14, 14, 16][j])
            ):
                return "B6", {
                    "i": i,
                    "j": j,
                    "heard": heard,
                    "watching": watching,
                    "radius": radius,
                }
        if i == 51 and not bird:
            return "no-light", None
    return None, None


def crossing(m, seed, plan, r):
    bird = plan != "invisible"
    t0 = r["reported"]["cast"]["at"] + 18
    dc = None
    for j in (1, 2):
        d = dice(seed, "inbound/cover", j, 20)
        mod = 5 if bird else 10
        dc = d + mod if d + mod >= 15 else None
        t0 += 6
        key = r["actions"][7 + j]
        require(
            key[2] == "dens-cover"
            and key[0] == t0
            and r["hides"][j - 1] == [key[1], t0, d, mod, dc],
            "unknown failure rerolled",
        )
        if dc:
            break
    require(len(r["hides"]) == j and r["dc"] == dc, "cover")
    actions = iter(r["actions"][8 + j :])
    legs = iter(r["legs"])
    turns = iter(r["turns"])
    i = grid.COVE
    stop = None if dc else "declined"
    signal = join = bomb = None
    hp = 73
    while not stop:
        t0 += 6
        t, origin, end, paid, limit = next(turns)
        require((t, origin) == (t0, i) and 0 <= end < i, "lost own turn")
        budget = 60 if bird else 30
        spent = odd = 0
        while not stop:
            p = point(i - 1, bird)
            cost, carry = grid.price(m, point(i, bird), p, odd)
            if i <= grid.WEST:
                consistent(
                    all(not grid.wall(c) for c in grid.sweep(point(i, bird), p)),
                    "inbound corner",
                )
            if cost + spent > budget:
                if budget == 120 or not bird and budget == 60:
                    break
                a = next(actions)
                require(a[0] == t and a[2:] == ["dash", None], "free dash")
                budget *= 2
            odd = carry
            i -= 1
            spent += cost
            a = next(actions)
            consistent(
                a[0] == t
                and a[2:] == ["dens-explore", grid.ZONES[i]]
                and next(legs) == [i, t, a[1], cost, carry, spent],
                "flight budget",
            )
            stop, signal = listen(m, seed, plan, bird, dc, i, p)
            if i <= grid.END and not join:
                seen = [
                    k
                    for k, (x, y) in enumerate(grid.MAP["sentries"])
                    if grid.visible(m, (5 * x, 5 * y, 0), 2, p, 60)
                ]
                if seen:
                    faces = [dice(seed, "inbound/hero", n, 20) for n in (1, 2)]
                    enemy = dice(seed, "inbound/foe", 1, 20)
                    hero = 1 + (min(faces) if plan == "surprise" else faces[0])
                    join = {
                        "faces": faces,
                        "enemy": enemy,
                        "at": t,
                        "i": i,
                        "seen": seen,
                        "hero": hero,
                        "foe": enemy + 4,
                        "first": hero > enemy + 4,
                    }
                    if not join["first"]:
                        t0 += 6
                        save = dice(seed, "inbound/save", 1, 20)
                        damage = [
                            dice(seed, "inbound/damage", z, 6) for z in range(1, 9)
                        ]
                        value = sum(damage) // (1 if save < 16 else 2)
                        bomb = {
                            "at": t0,
                            "i": i,
                            "who": seen[0],
                            "save": save,
                            "damage": damage,
                            "value": value,
                            "before": hp,
                            "poison": save < 16,
                        }
                        hp -= value - 1
                        stop = "reverted"
                    break
            if i < grid.END and grid.visible(m, p, 1, ENTRY, 120):
                stop = "view"
        consistent([spent, budget, i] == [paid, limit, end], "turn boundary")
    require(
        not any(next(seq, None) is not None for seq in (legs, turns, actions)),
        "excess continuation",
    )
    require(
        (r["signal"], r["join"], r["bomb"]) == (signal, join, bomb)
        and (r["outcome"], r["at"], r["i"], r["where"]) == (stop, t0, i, grid.ZONES[i])
        and r["hp"] == hp
        and r["temp"] == int(bird and not bomb)
        and r["con"] == (None if bomb else r["reported"]["cast"]["spell"]),
        "unearned survival or sight",
    )


def check(m, key, q, r, before):
    _, seat, _, _, plan, seed = key
    first = r.get("first", r.get("prior"))
    require(
        first["initial"]["roster"][2] == "Bard"
        and first["initial"]["roster"][0] == seat
        and "packet" not in q["world"]["situation"]
        and not first["faults"]
        and first["stop"] == before["stop"]
        and (first["stop"] == "returned") == ("probe" in r),
        "borrowed mission",
    )
    if "probe" not in r:
        return
    z = r["probe"]
    e = z["actions"]
    states = z["reported"]
    bird = plan != "invisible"
    slots = first["after"][:]
    slots[3 if bird else 1] -= 1
    require(
        len({x[1] for x in e}) == len(e)
        and not z["rankEligible"]
        and z["before"] == first["after"]
        and slots == z["after"]
        and min(slots) >= 0,
        "wrong charge",
    )
    told = e[0][0]
    ladder = list(old.POINTS)
    require(
        told >= first["end"] + 6
        and e[0][2:] == ["show-approach", "warlock"]
        and states["told"]
        == {"who": "rogue", "to": "warlock", "at": told, "id": e[0][1]}
        and first["gem"]["holder"] == "rogue"
        and first["log"]["opened"],
        "missing report",
    )
    require(
        [x[2:] for x in e[1:8]]
        == [["move", v] for v in ladder[1:]]
        + [["prepare-reconnaissance", None]]
        + [["move", v] for v in ladder[-2::-1]]
        and [x[0] for x in e[1:8]] == list(range(told, told + 42, 6)),
        "no time to prepare",
    )
    require(
        states["cast"]
        == {
            "spell": "Polymorph" if bird else "Invisibility",
            "form": "Owl" if bird else None,
            "id": e[4][1],
            "at": told + 18,
            "until": told + 3618,
        }
        and z["heard"] == old.sound(m, seed, ladder[-1], "probe")
        and not z["heard"]["heard"]
        and z["at"] < min(first["night"], states["cast"]["until"]),
        "no spell",
    )
    crossing(m, seed, plan, z)


def central(i):
    # The line between the two *centres* stays in open cells, including
    # every touched corner. Step at exact x and y grid crossings.
    from fractions import Fraction
    from itertools import pairwise

    a = point(i, True)
    b = ENTRY
    cuts = [0, 1]
    for start, end in zip(a[:2], b[:2], strict=True):
        for q in range(2 * min(start, end) + 5, 2 * max(start, end), 10):
            cuts.append(Fraction(q - 2 * start, 2 * (end - start)))

    def cell(f):
        values = [x + (y - x) * f for x, y in zip(a, b, strict=True)]
        return tuple(5 * ((2 * x + 5) // 10) for x in values[:2]) + (values[-1],)

    for u, v in pairwise(sorted(cuts)):
        if grid.wall(cell((u + v) / 2)):
            return False
        if u == v and any(
            grid.wall(t)
            for t in grid.sweep(
                cell(u - Fraction(1, 1000)), cell(u + Fraction(1, 1000))
            )
        ):
            return False
    return True


def match_scout(full):
    # Extra look is paid inside the same turn, between arrival and the
    # scheduled response. Compare all other actions to the original run.
    z = full["probe"]
    moves = full["retreat"]["moves"]
    if not moves:
        return z
    t, start, end, paid, budget = z["turns"][-1]
    require(
        len(moves) == 2
        and start == 30
        and end == 17
        and t == z["at"]
        and paid <= budget,
        "unpaid glance",
    )
    for j, (v, a) in enumerate(zip(moves, z["actions"][-2:], strict=True)):
        require(
            v == [17 - j, 16 + j, t, a[1], paid - 5 * (1 - j), budget]
            and a == [t, v[3], "dens-glance", grid.ZONES[16 + j]],
            "unexpected step",
        )
    return {
        **z,
        "actions": z["actions"][:-2],
        "turns": z["turns"][:-1] + [[t, start, end, paid - 10, budget]],
    }


def home(m, key, r):
    _, _, _, _, policy, seed = key
    z = match_scout(r)
    now = z["at"]
    seen = z["outcome"] == "view"
    out = r["retreat"]
    require(
        not out["rankEligible"]
        and z["join"]
        and out["seen"] == seen
        and seen == z["join"]["first"]
        and bool(out["moves"]) == (seen and policy == "look"),
        "incomplete retreat",
    )
    src = z["i"]
    guards = [[5 * x, 5 * y, 0] for x, y in grid.MAP["sentries"]]
    hp = z["hp"]
    temp = z["temp"]
    events = iter(out["log"])
    if seen:
        consistent(
            not central(17)
            and central(16)
            and grid.visible(m, point(16, True), 1, ENTRY, 120)
            and not any(
                grid.visible(m, g, 2, point(i, True), 60)
                for g in guards
                for i in [16, 17]
            ),
            "unverified look",
        )
        for k, g in enumerate(guards):
            if not hp:
                break
            log = next(events)
            last = next(
                i for i in range(src, 31) if grid.visible(m, g, 2, point(i, True), 60)
            )
            require(
                log["k"] == k and log["at"] == now and log["last"] == last,
                "unobserved chase",
            )
            f = log["trail"]
            if policy == "stay":
                require(f is None, "left the chamber")
            else:
                cells = f["cells"]
                consistent(
                    cells[0] == g
                    and grid.travel(m, cells, 2) == (f["feet"], f["carry"])
                    and f["feet"] <= f["budget"] == 40
                    and not f["cut"],
                    "extra movement",
                )
                occupied = grid.squares(guards[1 - k], 2)
                for u, v in itertools.pairwise(cells):
                    consistent(
                        not any(
                            grid.water(w) or w in occupied
                            for t in grid.sweep(u, v)
                            for w in grid.squares(t, 2)
                        ),
                        "invalid pursuit",
                    )
                guards[k] = cells[-1]
            p = point(src, bool(temp))
            hit = log["hit"]
            consistent(
                p == log["p"] and grid.visible(m, guards[k], 2, p, 60) == bool(hit),
                "unseen bomb",
            )
            if not hit:
                continue
            roll = dice(seed, f"owl/reply/{k}/save", 1, 20)
            ds = [dice(seed, f"owl/reply/{k}/damage", j, 6) for j in range(1, 9)]
            mod = -1 if temp else 2
            poison = roll + mod < 15
            amount = sum(ds) // (1 if poison else 2)
            before = hp
            hp = max(0, hp + temp - amount)
            require(
                hit
                == {
                    "d": roll,
                    "ds": ds,
                    "before": before,
                    "after": hp,
                    "temp": temp,
                    "amount": amount,
                    "mod": mod,
                    "poison": poison,
                },
                "missed reversion",
            )
            temp = 0
    require(
        next(events, None) is None
        and hp == out["hp"]
        and bool(out["jump"]) == bool(hp),
        "missed interruption",
    )
    slots = z["after"][:]
    if hp:
        jump = out["jump"]
        slots[3] -= 1
        t = now + 6 * int(seen)
        require(
            jump["at"] == out["at"] == t < r["first"]["night"]
            and jump["rank"] == 4
            and slots[3] >= 0
            and jump["id"] not in {v[1] for v in z["actions"]}
            and out["where"] == "cove",
            "free return",
        )
        consistent(
            jump["start"] == grid.TRACK[src]
            and jump["to"] == grid.TRACK[-1]
            and grid.span(m, jump["start"], jump["to"]) == jump["feet"] <= 500,
            "out of range",
        )
    else:
        require(out["at"] == now and out["where"] == z["where"], "unearned rescue")
    require(out["after"] == slots, "incorrect spell cost")
