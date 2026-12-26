"""Replay from the lip of V12. The objective is evaluated only after the physical replay."""

from . import grid_policy as grid
from . import museum_lane as lane
from . import night_grid as g
from . import support_aisle as aisle
from . import watchhouse_board as board
from .chain_catalog import require
from .museum_floor import die
from .watchhouse_rules import Contact, melee


def run(seed, n, alt, source, plan, cards, p):
    cut, event = aisle.boundary(source)
    start = event[0] + 6
    begin = event[3]
    team = aisle.reserve.response(seed, n, alt, rounds=3)
    lead = team["central"]
    when = (start - 7506) // 6
    post = lead["guard"] if lead and lead["arrival"] < when else None
    shifts = board.assignment(seed, n, alt, post, p.delay)
    path = aisle.course(bool(post))
    end = next(j + 1 for j, e in enumerate(path) if e.to == g.EDGE)
    hero = cards["Ranger"]
    require(
        "Cure Wounds" in hero["known"]
        and hero["slots"][0] == 2
        and hero["speed"] == 30,
        "loadout",
    )
    t = start
    step = 0
    idx = begin
    slots = 0
    hp = hero["hp"]
    prior = any(x[1] == "inspire" for x in source["events"][: cut + 1])
    gift = None
    resisted = False
    witnesses = set()
    attacks = dict.fromkeys(board.NAMES, 0)
    fallen = False
    ready = begin == 8
    tailidx = None
    post_used = False
    lantern = True
    attempts = 0
    free = 0
    holds = set()
    seen = set()
    rush = [0, 0]
    fatigue = [0, 0]
    loc = {"tail": (-2, 6 if ready else 2, 0)}
    if post:
        loc["post"] = g.POST
    log = []

    def at():
        return path[idx - 1].to

    def near(who):
        return 0 < lane.span(loc[who], at(), alt) <= 5

    def finish(stop):
        return {
            "spot": post,
            "arrival": lead["arrival"] if lead else None,
            "when": when,
            "spentV13": prior,
            "spent": gift,
            "attempts": attempts,
            "escaped": free,
            "reached": stop == "edge",
            "stop": stop,
            "steps": log,
            "end": t,
            "hp": hp,
            "at": at(),
            "start": start,
            "begin": begin,
            "holders": sorted(holds),
            "loc": loc,
            "heals": slots,
            "shifts": shifts,
            "idx": idx,
            "guards": team["count"],
        }

    def attempt(label, mod):
        nonlocal gift
        score = mod - 2 * fatigue[0]
        face = die(seed, n, label)
        ok = face + score >= 11
        if not ok and plan == "grasp" and not prior and not gift and t < 9006:
            d = die(seed, n, "night/bardic/three", 6)
            ok = face + score + d >= 11
            gift = [t, "inspire", label, face, score, 11, d, ok]
            log.append(gift)
        return face, ok

    def dash(k):
        rush[k] += 1
        if rush[k] > 3 + (1 if k else hero["con"]):
            r = die(seed, n, f"aid/chase/{k}/con/{rush[k]}")
            fatigue[k] += int(r + (1 if k else hero["conSave"]) - 2 * fatigue[k] < 10)
            log.append([t, "wear", k, r, fatigue[k]])

    def grab(who, trigger):
        nonlocal post_used
        grid.consistent(near(who) and who not in holds, "grab outside reach")
        key = trigger
        if who == "post" and not post_used:
            key = "new-guard/" + post + "/opportunity"
            post_used = True
        if who == "corner" and who not in seen:
            key = "watch/V11-1/first"
        seen.add(who)
        face, saved = attempt(key, max(hero["saves"]))
        if not saved:
            holds.add(who)
        log.append([t, "grab", who, key, face, saved, loc[who], at(), trigger])

    def subdue(who):
        nonlocal hp, fallen, lantern
        grid.consistent(near(who), "contact lost")
        require(resisted and holds, "no grounds for force")
        # A free hand stays available for the next grapple. Only the
        # lantern carrier is unshielded. Kicks need no free hand.
        armed = p.armed and who == "tail" and idx >= 10
        if armed and lantern:
            lantern = False
            log.append([t, "set-lantern", who, loc[who]])
        attacks[who] += 1
        event = f"count/{attacks[who]}" if p.ordinal else step
        face = die(seed, n, f"aid/{who}/unarmed/{event}")
        damage = 0
        if face + 3 >= p.ac:
            damage = (
                (
                    1
                    + sum(
                        die(seed, n, f"aid/tail/spear/{event}/{j}", 6)
                        for j in range(1 + (face == 20))
                    )
                )
                if armed
                else 2
            )
        hp, fallen = melee(hp, damage, nonlethal=True)
        log.append(
            [t, "strike", who, face, p.ac, hp, fallen, armed, damage, loc[who], at()]
        )

    def duty(who, label):
        if not near(who):
            return
        what = Contact(
            True,
            who not in holds,
            who in holds,
            bool(holds - {who}),
            who in witnesses if p.personal else resisted,
        ).decide(force=p.force, assist=p.assist)
        if what == "subdue":
            subdue(who)
        elif what == "grapple":
            grab(who, label)
        else:
            log.append([t, "cover", who])

    def follow():
        nonlocal tailidx
        if "tail" in holds:
            return True
        if fatigue[1] >= 5:
            return False
        pace = 30 - 5 * fatigue[1]
        first = loc["tail"]
        fee = 0
        if tailidx is None:
            entry = 10 if begin == 8 else 14
            if entry < idx:
                tailidx = entry
                loc["tail"] = path[entry - 1].to
                fee = lane.span(first, loc["tail"], alt)
                grid.consistent(fee == 5, "bad join")
        if tailidx is not None:
            parity = False
            while tailidx + 1 < idx:
                edge = path[tailidx]
                cost, odd = edge.debit(loc["tail"], parity, alt)
                if cost + fee > pace * 2:
                    break
                fee += cost
                parity = odd
                tailidx += 1
                loc["tail"] = edge.to
        log.append([t, "follow", first, loc["tail"], fee, pace])
        if fee > pace:
            dash(1)
        return fee <= pace

    def player():
        nonlocal resisted, attempts, free, hp, slots
        if not holds:
            avoid = (
                p.disengage
                and idx >= 10
                and any(
                    w in loc and lane.span(loc[w], at(), alt) <= 30 and idx < limit
                    for w, limit in (("post", 15), ("corner", 18))
                )
            )
            return "disengage" if avoid else "dash"
        if p.yield_bloodied and 2 * hp <= hero["hp"]:
            return "yield"
        if (
            p.healing
            and 2 * hp <= hero["hp"]
            and slots < hero["slots"][0]
            and idx >= 10
        ):
            # One hand carries the egg, the other provides S. The holder
            # has not imposed the Incapacitated condition.
            dice = [die(seed, n, f"watch/cure/{slots}/{j}", 8) for j in range(2)]
            slots += 1
            new = min(hero["hp"], hp + sum(dice) + 3)
            log.append([t, "heal", hp, new, dice, slots])
            hp = new
            return "heal"
        resisted = True
        witnesses.update(w for w in loc if near(w))
        attempts += 1
        holder = next(w for w in ("post", "corner", "tail") if w in holds)
        face, ok = attempt(f"aid/free/{holder}/{attempts}", hero["escape"])
        log.append([t, "escape", holder, face, ok])
        if ok:
            free += 1
            holds.remove(holder)
        return "escape"

    def move(main):
        nonlocal idx, ready
        budget = 0 if holds else (30 - 5 * fatigue[0]) * (2 if main == "dash" else 1)
        feet = 0
        first = idx
        parity = False
        while idx < end:
            edge = path[idx]
            cost, odd = edge.debit(at(), parity, alt)
            if feet + cost > budget:
                break
            if main != "disengage":
                for w in ("post", "corner"):
                    if w in loc and near(w) and lane.span(loc[w], edge.to, alt) > 5:
                        # Only fixed sentries can react, never the pursuing runner.
                        label = (
                            (
                                f"aid/{post}/opp/{step}"
                                if post_used
                                else "new-guard/" + str(post) + "/opportunity"
                            )
                            if w == "post"
                            else f"watch/V11/opp/{step}"
                        )
                        grab(w, label)
                if holds:
                    break
            grid.consistent(edge.to not in loc.values(), "occupied passage")
            feet += cost
            parity = odd
            idx += 1
            if ready and idx == 9:
                ready = False
                grab("tail", "V12/ready")
                if holds:
                    break
        log.append([t, "move", first, idx, budget, feet, at(), main])
        if main == "dash":
            dash(0)

    while t < 21600:
        step += 1
        # The watch moves AFTER this runner. Only a completed previous
        # guard turn permits a stationary departure reaction.
        if (
            p.north
            and "corner" not in loc
            and "V11-1" in shifts
            and shifts["V11-1"]["arrive"] < t
        ):
            loc["corner"] = board.NORTH
            log.append([t, "watch", "corner", shifts["V11-1"]["arrive"]])
        main = player()
        if main == "yield":
            return finish("yielded")
        move(main)
        if idx == end:
            t += 6
            return finish("edge")
        if fatigue[0] >= 5:
            return finish("exhausted")
        if idx >= 10 and post:
            duty(
                "post",
                f"aid/{post}/act/{step}"
                if post_used
                else "new-guard/" + post + "/action",
            )
        if not fallen and (idx >= 10 and follow() or idx == 9 and "tail" in holds):
            duty("tail", f"chase/action/{step}")
        if not fallen and "corner" in loc:
            duty("corner", f"watch/V11/act/{step}")
        grid.consistent(
            len(set(loc.values()) | {at()}) == len(loc) + 1
            and all(near(w) for w in holds),
            "lost position",
        )
        if fallen:
            return finish("knocked-out")
        t += 6
    return finish("deadline")
