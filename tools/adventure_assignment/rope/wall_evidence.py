"""Read-only second pass. Re-derive access from the recorded payment and turn boundary."""

from collections import Counter

from recipient import Profile, decide

from strength.adventure.chain_catalog import require
from strength.adventure.choice_passage import Turns
from strength.adventure.ironrot_grid import gap


def level(s, i, name):
    return dict(s["gear"][i]).get(name, 0)


def grant(s):
    p = s["cards"]
    require(len(p) == 4 and [a[0] for a in p] == list(range(4)), "roster")
    count = Counter()
    for i, (_, _, _, orig, _) in enumerate(s["opening"]):
        old = s["priorDice"][i][3]
        if orig:
            person, until = orig
            require(
                i != person
                and level(s, person, "Bard") >= 1
                and until <= s["at"] + 600,
                "wrong inspiration",
            )
            if old != orig:
                require(
                    not old and s["at"] <= until and until - 600 <= s["at"],
                    "replaced die",
                )
                count[person] += 1
        else:
            require(not old, "lost grant")
    require(
        all(
            a == b + count[i]
            for i, (a, b) in enumerate(
                zip(s["grantsBefore"], s["grantsAfter"], strict=True)
            )
        ),
        "unpaid grant",
    )
    require(
        list(decide([Profile(*r) for r in p], s["assigned"][1], 85))
        == [s["lead"], s["reason"]],
        "future data",
    )


def wall(s, e, rng, aid, flash, dice, stats, g):
    (
        at,
        rd,
        _,
        _,
        p,
        pos,
        owner,
        floor,
        mod,
        face,
        rolled,
        helpers,
        prior,
        events,
        after,
        end,
        success,
    ) = e
    key = f"climb/wall/{p}"
    require(
        1 <= rd <= 9
        and face == rng.number(key, 20)
        and [floor, mod] == s["cards"][p][8:10]
        and floor >= 1
        and pos[2] == 85
        and prior[3] == dice[p],
        "unbound wall roll",
    )
    stats["checks"] += 1
    active = bool(owner or aid.startswith("team"))
    if owner:
        stats["holderChecks"] += 1
    if max(floor, face) + mod < 12:
        stats["failures"] += 1
        if owner:
            stats["holderFailures"] += 1
    reroll = active and aid in ("extended", "teamExtra") and prior[4] and face <= 7
    terms = iter(events)
    expected = prior.copy()
    if reroll:
        fresh = rng.number(key + "/heroic", 20)
        require(
            next(terms, None) == ["reroll", p, face, fresh] and rolled == fresh,
            "heroic",
        )
        expected[4] = False
        stats["reroll"] += 1
    else:
        require(rolled == face, "extra attempt")
    total = max(floor, rolled) + mod
    started = total < 12
    providers = []
    require(
        [r[0] for r in helpers] == [k for k, n in enumerate(s["flashes"]) if n],
        "missing helpers",
    )
    for i, awake, react, stock, value, distance, seen, position in helpers:
        require(
            value == s["flashes"][i]
            and level(s, i, "Artificer") >= 7
            and stock == flash[i]
            and distance == gap(g, pos, position),
            "other supplier",
        )
        if i == p:
            require(seen and prior[1] == react and prior[0] == stock, "wrong self")
        if not (awake and react and stock and seen):
            if started and active and stock and awake and seen and not react:
                stats["reactionGone"] += 1
            continue
        require(
            distance <= 30
            and (
                pos[2] == position[2]
                or all(x[0] in (0, 5) and x[1] in (0, 5) for x in (pos, position))
            ),
            "no view",
        )
        providers.append((-stock, -value, distance, i))
    bard = dice[p] and at < dice[p][1]
    if started and active:
        stats["flashReady"] += int(bool(providers))
        stats["dieReady"] += int(bool(bard))
        stats["bothReady"] += int(bool(bard and providers))
    order = {
        "none": "",
        "flash": "f",
        "die": "b",
        "flashFirst": "fb",
        "dieFirst": "bf",
        "one": "bf",
        "extended": "fbt",
        "team": "fb",
        "teamBard": "bf",
        "teamOnce": "bf",
        "teamExtra": "fbt",
    }[aid]
    used = 0
    for opt in order:
        if not active or total >= 12 or (used and aid in ("one", "teamOnce")):
            break
        if opt == "f" and providers:
            neg, nvalue, dist, helper = min(providers)
            require(
                next(terms, None) == ["flash", helper, -neg, -neg - 1, -nvalue, dist],
                "reaction and Flash payment",
            )
            flash[helper] -= 1
            if helper == p:
                expected[0] -= 1
                expected[1] = False
            total -= nvalue
            used += 1
            stats["flash"] += 1
        elif opt == "b" and bard:
            giver, expiry = dice[p]
            lv = level(s, giver, "Bard")
            require(1 <= lv <= 13 and giver != p, "unknown die")
            size = 10 if lv >= 10 else 8 if lv >= 5 else 6
            value = rng.number(key + "/inspiration", size)
            require(
                next(terms, None) == ["bard", giver, size, value, expiry], "unpaid die"
            )
            total += value
            expected[3] = dice[p] = None
            stats["bard"] += 1
            used += 1
        elif opt == "t" and level(s, p, "Fighter") >= 2 and prior[2]:
            value = rng.number(key + "/mind", 10)
            total += value
            charge = int(total >= 12)
            require(next(terms, None) == ["mind", p, value, charge], "wind payment")
            expected[2] -= charge
            stats["mind"] += 1
            stats["wind"] += charge
            used += 1
    require(
        next(terms, None) is None
        and expected == after
        and end == total
        and success == (end >= 12),
        "unsupported rescue",
    )
    stats["turnarounds"] += int(started and success)
    stats["stacked"] += int(used > 1)


def details(s, row, seed, mode):
    kind, method, targets = row["test"]
    rng = Turns(seed)
    charges = [v[0] for v in s["opening"]]
    dice = [v[3] for v in s["opening"]]
    v = Counter()
    moves = iter(e for e in row["log"] if e[2] == "move")
    pre = next((e for e in row["log"] if e[2] == "start"), None)
    current = None
    in_use = False
    if pre is None:
        require(
            row["receipt"][0][1] == 0
            and row["log"][-1][2] == "notAcquired"
            and all(o[3] == "other" for o in row["extra"]),
            "unwitnessed exit",
        )
        return Counter(noDeparture=1)
    closed = False
    wall_event = None
    use_round = set()
    start = False
    f = s["assigned"][1]
    for e in row["extra"]:
        at, rd, _, k, *data = e
        rng.round = rd
        if k == "other":
            what, p, t, inv = data
            if what == "flash":
                require(
                    charges[p] and inv[:2] == [charges[p] - 1, False], "previous use"
                )
                charges[p] -= 1
                v["elseFlash"] += 1
            if what in ("inspireSave", "valor"):
                require(
                    dice[t] and dice[t][0] == p and at < dice[t][1],
                    "reused held inspiration",
                )
                dice[t] = None
                v["elseDie"] += 1
        elif k == "initial":
            old, current, secure, party, hold = data
            require(
                not start
                and pre
                and pre[0] == at
                and pre[-2] == old
                and pre[-1] == s["knot"] == secure
                and [r[0] for r in hold] == charges
                and [r[3] for r in hold] == dice,
                "missing initial position",
            )
            start = True
            target = {"ordinary": old, "field": s["lead"], "carrier": f}[kind]
            require(current == (target if secure else old), "wrong reservation")
            v["reassigned"] += int(current != old)
            v["reservedFast"] += int(secure and current == f)
            heights = [p[3][2] for p in party]
            in_use = False
        elif k == "wall":
            require(
                start and wall_event is None and (rd, e[4]) not in use_round,
                "repeated attempt",
            )
            wall_event = e[4]
            wall(s, e, rng, method, charges, dice, v, mode)
        elif k == "use":
            p, before, after, observed, path, running, flying = data
            step = next(moves, None)
            require(
                start
                and step
                and step[:2] == [at, rd]
                and step[3] == p
                and current == before
                and (rd, p) not in use_round
                and path == step[5][3],
                "turn",
            )
            use_round.add((rd, p))
            origin = step[4][0][2]
            height = step[5][0][2]
            for a in row["log"]:
                if a[2] == "fall" and a[0] <= at and a[3] == before:
                    heights[before] = 0
            if observed is not None:
                if current is not None and heights[current] == 0:
                    v["cleared"] += 1
                    current = None
                    in_use = False
                if s["knot"] and current is None and origin == 85 and not flying:
                    current = p
                require(
                    observed[:2] == [current, s["knot"] and current == p],
                    "premature handover",
                )
            require(
                current == after
                and (
                    wall_event is None
                    or wall_event == p
                    and not flying
                    and (not s["knot"] or current != p)
                ),
                "line and wall",
            )
            wall_event = None
            descending = origin > height and observed is not None
            if descending and current == p and s["knot"] and not flying and not running:
                if origin == 85:
                    v["onRope"] += 1
                    v["fastOnRope"] += int(p == f)
                in_use = True
                if height == 0:
                    v["bottom"] += 1
                    in_use = False
            if current == p and origin > height and height == 0 and running:
                v["runWithoutLine"] += 1
            heights[p] = height
        elif k == "after":
            require(
                not closed
                and [r[0] for r in data[0]] == charges
                and [r[3] for r in data[0]] == dice,
                "end inventory",
            )
            closed = True
        else:
            raise ValueError("unknown rope action")
    require(
        closed and next(moves, None) is None and wall_event is None,
        "incomplete receipt",
    )
    v["reservedNoUse"] = int(v["reservedFast"] and not v["fastOnRope"])
    v["stillDescending"] = int(in_use)
    v["heldFlash"] = sum(charges)
    v["unusedDie"] = sum(1 for r in dice if r and r[1] > row["receipt"][4])
    return v
