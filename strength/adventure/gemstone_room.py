"""Recover V13 from actual contacts: hands, reaction refresh, action used and last paid cell."""

from dataclasses import dataclass

from . import grid_policy as ruler
from . import museum_lane as lane
from . import night_contact as reinforcements
from . import night_grid as grid
from . import support_aisle as corridor
from .chain_catalog import require
from .museum_floor import die
from .watchhouse_rules import melee
from .wing_turn import SOUTH

POSTS = {"west": (5, 3, 0), "east": (5, 5, 0)}
WALL = {"west": (2, 6, 0), "east": (2, 7, 0)}
LIP = (1, 7, 0)
NAMES = {"west": "wing-guard", "east": "wing-partner"}
PATH = corridor.course(False)


@dataclass(frozen=True)
class Tactic:
    force: bool = True
    armed: bool = True
    opportunity: bool = True
    press: bool = True
    access: str = "reserve"
    ac: int = 13


PLANS = {
    "ordinary": Tactic(),
    "no-strike": Tactic(force=False),
    "kicks": Tactic(armed=False),
    "pursuit": Tactic(opportunity=False),
    "two": Tactic(press=False),
    "lock": Tactic(access="early"),
    "force": Tactic(access="force"),
    "pass": Tactic(access="designated"),
}


def point(index):
    return PATH[index - 1].to if index else grid.STAND


def walk(a, b, alt):
    fee = 0
    odd = False
    for j in range(a, b):
        effort, odd = PATH[j].debit(point(j), odd, alt)
        fee += effort
    return fee


def inherit(source):
    why = source["stop"]
    log = source["events"]
    if why == "at-wall":
        return set(), True, None
    if why in ("held-at-door", "caught-again"):
        last = next(z for z in reversed(log) if z[1] in ("grapple", "new-reaction"))
        i = 2 if last[1] == "new-reaction" or last[3] == "leaving" else 1
        return {"west"}, True, i
    if why in ("wall-hold", "wall-holds"):
        hits = [z for z in log if z[1] == "wall-grab"][-2:]
        held = {e[2] for e in hits if e[3]}
    elif why in ("caught-leaving", "caught-on-wall"):
        held = {log[-1][2]}
    else:
        require(why in ("double-hold", "held-with-egg"), "unreviewed contact")
        held = {e[2] for e in log if e[1] == "grab" and e[3]}
        if any(
            e[1] == "east-ready"
            and e[2]
            or e[1] == "grapple"
            and e[2] == "east"
            and not e[-1]
            for e in log
        ):
            held.add("east")
    require(
        len(held) == (2 if why in ("double-hold", "wall-holds") else 1),
        "lost controller",
    )
    return held, len(held) == 1, None


def resume(seed, n, alt, plan, source, policy):
    history = list(source["events"])
    held, used, door = inherit(source)
    idx = source["index"]
    start = source["at"]
    t = start
    hp = 12
    egg = 7506 if source["hasEgg"] else None
    spent = any(z[1] == "inspire" for z in history)
    staged = source["stop"] == "at-wall"
    joined = "runnerFirst" in source
    first = source.get("runnerFirst", False)
    here = POSTS.copy() if idx < 4 or staged else WALL.copy()
    if door:
        here["west"] = LIP
    attempts = source["attempts"]
    resists = any(e[1] == "escape" for e in history) if staged else used
    armed = set()
    log = []
    shots = dict.fromkeys((*POSTS, "relief"), 0)
    incoming = (
        reinforcements.response(seed, n, alt, rounds=12)["service"]
        if policy.access != "reserve"
        else None
    )
    entrance = (2, 7, 0)
    forced = False

    def door_help():
        nonlocal forced
        if not incoming:
            return False
        who = incoming["guard"]
        arrival = 7506 + 6 * incoming["arrival"]
        if t < arrival:
            return False
        entered = "relief" in here
        if not entered:
            if egg and policy.access == "early":
                return False
            if egg and policy.access == "force" and not forced:
                # The first shift is committed to approaching and trying
                # the door. No second action on the same initiative.
                if t <= arrival:
                    return False
                face = die(seed, n, "gem/door/" + who + "/" + str((t - arrival) // 6))
                forced = face + 1 >= 20
                log.append([t, "force", who, arrival, face, forced])
                if not forced:
                    return False
            if pos() == entrance:
                return False
            # The V9 sentry pays for both doors and the full cross.
            # If it must wait in the passage, it takes the last step
            # only after the obstruction leaves. Never stack with V13.
            charge = incoming["feet"] if t == arrival else 5
            if door:
                dest = entrance
            else:
                dest = LIP
                charge += 5
            if charge > 30 or dest in here.values():
                return False
            here["relief"] = dest
            log.append([t, "arrival", who, arrival, dest, charge, bool(egg)])
            if t == arrival or egg:
                return False
        elif here["relief"] == entrance and not door and LIP not in here.values():
            here["relief"] = LIP
            log.append([t, "shift", who, LIP])
        if not adjacent("relief"):
            return False
        if held:
            if resists:
                return strike("relief")
        else:
            armed.discard("relief")
            grab("relief", "action")
        return False

    draws = {}
    recorded = max(
        [e[3] for e in history if e[1] == "move" and type(e[2]) is int], default=0
    )
    if recorded != idx:
        require(
            source["stop"] in ("caught-on-wall", "caught-leaving") and recorded < idx,
            "missing paid step",
        )
        history.append(
            [t, "move", recorded, idx, 30, walk(recorded, idx, alt), point(idx)]
        )

    def pos():
        return (*SOUTH[door], 0) if door else point(idx)

    def adjacent(w):
        return 0 < lane.span(pos(), here[w], alt) <= 5

    def finish(stop):
        return {
            "start": start,
            "stop": stop,
            "hp": hp,
            "at": t,
            "owner": egg,
            "actors": here,
            "arms": sorted(armed),
            "remaining": sorted(held),
            "prior": source["stop"],
            "index": idx,
            "events": history,
            "log": log,
            "attempts": attempts,
        }

    def check(kind, mod, dc):
        nonlocal spent
        j = draws.get(kind, 0)
        draws[kind] = j + 1
        label = f"gem/{kind}/{j}"
        if joined and kind == "climb":
            label = "vent/climb" if attempts == 1 else f"vent/climb/{attempts}"
        if staged and j == 0:
            if kind in ("west/action", "east/action") and idx >= 4:
                label = "vent/wall/" + kind.split("/")[0]
            if kind in ("west/reaction", "east/reaction") and idx == 5:
                label = "vent/last/" + kind.split("/")[0]
            if kind.startswith("escape/") and t == start + 6:
                label = "vent/wall-release"
        face = die(seed, n, label)
        passed = face + mod >= dc
        if (
            not passed
            and not spent
            and plan == "grasp"
            and t < 9006
            and kind != "climb"
        ):
            spent = True
            extra = die(seed, n, "night/bardic/three", 6)
            passed = face + mod + extra >= dc
            history.append([t, "inspire", label, face, mod, dc, extra, passed])
        log.append([t, "test", label, face, mod, dc, passed])
        return passed

    def grab(w, kind):
        require(w not in armed and w not in held, "hand already in use")
        ruler.consistent(adjacent(w), "remote grab")
        fail = not check(w + "/" + kind, 5, 11)
        if fail:
            held.add(w)
        log.append([t, "grab", w, kind, here[w], pos(), fail])

    def strike(w):
        nonlocal hp
        require(held and resists and adjacent(w), "unjustified strike")
        spear = policy.armed and w not in held
        if spear:
            armed.add(w)
        shots[w] += 1
        prefix = f"gem/{w}/strike/{shots[w]}"
        face = die(seed, n, prefix)
        damage = 0
        if face + 3 >= policy.ac:
            damage = (
                1
                + sum(die(seed, n, f"{prefix}/{j}", 6) for j in range(1 + (face == 20)))
                if spear
                else 2
            )
        hp, out = melee(hp, damage, nonlethal=True)
        log.append([t, "strike", w, here[w], pos(), face, damage, spear, hp, out])
        return out

    def release():
        nonlocal resists
        resists = True
        who = next(w for w in here if w in held)
        if check("escape/" + who, 3, 11):
            held.remove(who)
        log.append([t, "escape", who, sorted(held)])

    def guards():
        # Arrest is tested only after a real incapacitation. One guard
        # maintains a grip; a second may use the free hand for a spear.
        for w, post in POSTS.items():
            if door and w == "east":
                continue
            if not door and not adjacent(w):
                if idx >= 4:
                    route = (
                        [(5, 3, 0), (4, 4, 0), (3, 5, 0), WALL[w]]
                        if w == "west"
                        else [(5, 5, 0), (5, 6, 0), (4, 6, 0), (3, 6, 0), WALL[w]]
                    )
                else:
                    require(w == "west" and here[w] == LIP, "lost approach")
                    route = [LIP, (2, 6, 0), (3, 5, 0), (4, 4, 0), post]
                fee = grid.cost(tuple(route), alt)
                ruler.consistent(
                    here[w] == route[0]
                    and fee <= 30
                    and pos() not in route
                    and not (set(route[1:]) & set(here.values())),
                    "obstructed approach",
                )
                log.append([t, "close", w, route, fee])
                here[w] = route[-1]
            ruler.consistent(adjacent(w), "lost distance")
            if w in held or (held and policy.press):
                if resists and policy.force and strike(w):
                    return True
            else:
                armed.discard(w)
                grab(w, "action")
        return door_help()

    def march(avoid):
        nonlocal idx, attempts
        begin = idx
        while idx < 8 and walk(begin, idx + 1, alt) <= 30:
            if idx == 4:
                attempts += 1
                if not check("climb", 0, 10):
                    break
            # Standing posts act just before the quarry leaves their
            # reach. A guard with spear and shield has no free hand.
            if not avoid and policy.opportunity:
                for w in here:
                    if (
                        adjacent(w)
                        and lane.span(point(idx + 1), here[w], alt) > 5
                        and w not in armed
                    ):
                        grab(w, "reaction")
                        if held:
                            break
                if held:
                    break
            idx += 1
        history.append([t, "move", begin, idx, 30, walk(begin, idx, alt), point(idx)])

    ruler.consistent(all(adjacent(w) for w in held), "invalid handoff")
    if joined and not first and start == 7512 and incoming:
        # V10 can reach the door on the guard turn preceding this
        # move. The two door interactions have spent that action.
        require(not door_help(), "premature strike")
    while t < 21600:
        # A failed test has spent this turn. Double holds at the top
        # of a turn still allow a first attempt, against one holder.
        if not used:
            avoid = not held
            if held:
                release()
            if not held:
                if door:
                    walked = 0
                    if door == 1:
                        walked = 5
                        door = 2
                        log.append([t, "step-in", walked])
                    if policy.opportunity and "west" not in armed:
                        grab("west", "leaving")
                    if not held and "relief" in here and "relief" not in armed:
                        grab("relief", "leaving")
                    if not held:
                        path = tuple((*v, 0) for v in SOUTH[door:])
                        fee = grid.cost(path, alt) + walked
                        ruler.consistent(
                            fee <= 30 and path[-1] == grid.STAND, "door budget"
                        )
                        log.append([t, "entry", door, fee])
                        door = None
                        egg = t
                        grab("east", "ready")
                else:
                    march(avoid)
                    if idx in (6, 8):
                        return finish("through")
        used = False
        hero_time = t
        if not first:
            t += 6
        if guards():
            return finish("knocked-out")
        t = hero_time + 6
    return finish("time")
