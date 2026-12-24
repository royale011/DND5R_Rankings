"""Resume the common V12 entrance. Keep the same terrain cost in both grid modes."""

from dataclasses import dataclass
from functools import lru_cache

from . import grid_policy as grid
from . import museum_flight as prior
from . import museum_lane as lane
from . import night_contact as reserve
from . import night_grid as g
from .chain_catalog import require
from .museum_floor import die


@lru_cache(None)
def course(blocked):
    # Use the same edges as on the main route. Crossing INTO a narrow
    # square while crawling costs three times the normal step, once.
    edges = list(prior.path(False, False))
    if blocked:
        require(edges[12].to == g.POST, "lost aisle post")
        edges[12] = lane.Edge((-2, 3, 0), "east aisle")
    return tuple(edges)


def audit(mode, key, path):
    alt = mode == "alternating"
    lane.verify(path, alt, False)
    grid.consistent(
        [x.factor for x in path[6:10]] == [3, 1, 2, 2], "charged the exit twice"
    )
    for start in (6, 8):
        total = 0
        prev = path[start - 1].to
        parity = False
        for idx in range(start, 16):
            cost, parity = path[idx].debit(prev, parity, alt)
            total += cost
            prev = path[idx].to
        expected = (70 if start == 6 else 50) + 5 * int(key and alt)
        grid.consistent(total == expected, "aperture, descent or detour")
    if key:
        require(g.POST not in [e.to for e in path], "occupied square")


def check_grid():
    return grid.choose(
        {mode: {z: course(z) for z in (False, True)} for mode in grid.MODES}, audit
    )


def boundary(v):
    # End of the runner's own turn. Arrival at a near or far lip is
    # public information. Do not skip ordinary failures on the descent.
    for j, e in enumerate(v["events"]):
        if e[1] == "move" and type(e[2]) is int and e[3] in (6, 8):
            return j, e
    return None


@dataclass(frozen=True)
class Tactic:
    waves: int = 3
    offset: int = 0
    knows: bool = True
    reserveDie: bool = True
    pace: str = "dash"
    stationed: bool = True
    limit: int = 3
    match: bool = True
    strike: bool = False
    armed: bool = False
    ac: int = 13
    take: int = 0

    def __post_init__(self):
        require(
            self.waves in (0, 1, 3)
            and self.offset in (0, 1)
            and self.pace in ("dash", "avoid")
            and self.limit in (1, 3, 6, 12)
            and self.ac in (13, 14)
            and self.take in (0, 10, 13),
            "undeclared tactic",
        )


TACTICS = {
    "spear": Tactic(limit=12, strike=True, armed=True),
    "spear-short": Tactic(limit=3, strike=True, armed=True),
    "spear-lift": Tactic(limit=12, strike=True, armed=True, take=10),
    "lift": Tactic(take=10),
    "nimble": Tactic(take=13),
    "press-lift": Tactic(take=10, strike=True, limit=12),
    "pressed": Tactic(limit=12, strike=True),
    "armored": Tactic(limit=12, strike=True, ac=14),
    "quiet": Tactic(waves=0),
    "fixed": Tactic(reserveDie=False),
    "working": Tactic(),
    "clock": Tactic(match=False),
    "once": Tactic(limit=1),
    "six": Tactic(limit=6),
    "twelve": Tactic(limit=12),
    "late": Tactic(offset=1),
    "public": Tactic(knows=False),
    "single": Tactic(waves=1),
    "avoid": Tactic(pace="avoid"),
    "no-repeat": Tactic(stationed=False),
}


def support(seed, n, alt, tape, plan, cards, policy):
    v = boundary(tape)
    require(v is not None and plan in ("none", "grasp"), "no entry to continue")
    prefix, arrival = v
    t = arrival[0] + 6
    idx = arrival[3]
    witnessed = idx == 8
    activation = (t - 7506) // 6
    wave = reserve.response(
        seed, n, alt, secret=policy.knows, rounds=policy.waves, delay=policy.offset
    )
    lead = wave["central"]
    active = bool(lead and lead["arrival"] < activation)
    guard = lead["guard"] if active else None
    edges = course(active)
    end = next(k + 1 for k, e in enumerate(edges) if e.to == g.EDGE)
    hero = cards["Ranger"]
    log = []
    held = set()
    seen = False
    reaction = False
    leaderReady = witnessed
    # The normal V12 guard follows the person who actually emerges. The
    # second guard has a fixed post, not a duplicate copy in the chase.
    tail = [-2, 6 if witnessed else 2, 0]
    tail_idx = None
    rounds = 0
    dashes = [0, 0]
    exhaustion = [0, 0]
    attempted = 0
    slipped = 0
    used = any(e[1] == "inspire" for e in tape["events"][: prefix + 1])
    original = used
    seized = None
    tried = False
    roll = None
    hp = hero["hp"]
    first = None
    firstFailed = False
    reached = False
    t0 = t

    def finish(why):
        return dict(
            spot=guard,
            arrival=lead["arrival"] if lead else None,
            when=activation,
            first=first,
            initial=firstFailed,
            spentV13=original,
            spent=roll,
            attempts=attempted,
            escaped=slipped,
            reached=reached,
            stop=why,
            steps=log,
            end=t,
            start=t0,
            hp=hp,
            at=edges[idx - 1].to,
            begin=arrival[3],
            holders=sorted(held),
            guards=wave["count"],
        )

    def test(label, mod, dc):
        nonlocal used, roll
        x = die(seed, n, label)
        score = x + mod - 2 * exhaustion[0]
        if (
            score < dc
            and plan == "grasp"
            and policy.reserveDie
            and not used
            and t < 9006
        ):
            d = die(seed, n, "night/bardic/three", 6)
            used = True
            roll = [
                t,
                "inspire",
                label,
                x,
                mod - 2 * exhaustion[0],
                dc,
                d,
                score + d >= dc,
            ]
            log.append(roll)
            score += d
        return x, score >= dc

    def grab(who, label, src):
        nonlocal first, firstFailed
        point = edges[idx - 1].to
        grid.consistent(0 < lane.span(src, point, alt) <= 5, "out of reach")
        origin = label
        if who == "post" and first is None:
            first = label.rsplit("/", 1)[-1]
            # Pair the first attack from this actual post by guard and
            # target. Use a separate arm for timing-addressed rolls.
            if policy.match:
                label = "new-guard/" + guard + "/opportunity"
        x, saved = test(label, max(hero["saves"]), 11)
        if who == "post" and origin.startswith("new-guard/"):
            firstFailed = x + max(hero["saves"]) - 2 * exhaustion[0] < 11
        if not saved:
            held.add(who)
        log.append([t, "grab", who, label, x, saved, list(src), point, origin])

    def subdue(guard):
        nonlocal hp
        # Only someone already holding a resisting runner can spend
        # their action striking. No free damage on the turn they grab.
        face = die(seed, n, f"aid/{guard}/unarmed/{rounds}")
        hit = face + 3 >= policy.ac
        # Only the V12 pursuer has no shield equipped and can set down
        # a hooded lantern and draw its weapon on the Attack action.
        armed = policy.armed and guard == "tail" and idx >= 10 and tuple(tail)[2] == 0
        if armed and not any(x[1] == "set-lantern" for x in log):
            log.append([t, "set-lantern", guard, list(tail)])
        damage = 0
        if hit:
            damage = (
                (
                    1
                    + sum(
                        die(seed, n, f"aid/tail/spear/{rounds}/{j}", 6)
                        for j in range(1 + int(face == 20))
                    )
                )
                if armed
                else 2
            )
        out = hp <= damage
        hp = max(1, hp - damage)
        log.append([t, "strike", guard, face, policy.ac, hit, hp, out, armed, damage])
        return out

    def contest(who, src):
        nonlocal tried, seized
        # The free guard has a hand, is adjacent and can spend a main
        # action. A readied grab is not itself a transfer. Compare
        # equal improvised-action permissions once per side, in reach.
        if not policy.take or tried or not held or who in held:
            return False
        require(
            lane.span(src, edges[idx - 1].to, alt) <= 5, "no physical object access"
        )
        tried = True
        r = die(seed, n, "museum/reach/guard")
        if r + 1 >= policy.take:
            seized = who
        log.append([t, "take", who, r, policy.take, seized is not None])
        return True

    def dash(who):
        dashes[who] += 1
        mod = 1 if who else hero["con"]
        if dashes[who] > 3 + mod:
            r = die(seed, n, f"aid/chase/{who}/con/{dashes[who]}")
            exhaustion[who] += int(
                r + (1 if who else hero["conSave"]) - 2 * exhaustion[who] < 10
            )
            log.append([t, "wear", who, r, exhaustion[who]])

    while rounds < 30:
        rounds += 1
        previous = idx
        # Do not treat a readied grab or a failed save as surrender.
        if seized:
            # The taker stays to guard that post. Get one attempt back,
            # using the now free hand. No escape or Dash on this turn.
            src = g.POST if seized == "post" else tail
            require(held and lane.span(src, edges[idx - 1].to, alt) <= 5, "lost reach")
            face = die(seed, n, "museum/reach/runner")
            success = face + hero["athletics"] - 2 * exhaustion[0] >= 11
            log.append([t, "reclaim", seized, face, 11, success])
            if not success:
                return finish("guard-carry")
            seized = None
            # The first guard maintains the hold. Re-evaluate the free
            # guard below. Both have already tried to take the object.
            main = "reclaim"
        elif held and attempted >= policy.limit:
            return finish("two-holds" if len(held) > 1 else "held")
        elif held:
            holder = "post" if "post" in held else "tail"
            attempted += 1
            r, ok = test(
                f"aid/free/{holder}/{attempted}",
                max(hero["athletics"], hero["acrobatics"]),
                11,
            )
            log.append([t, "escape", holder, r, ok])
            if ok:
                held.remove(holder)
                slipped += 1
            main = "escape"
        else:
            # No special knowledge beyond the visible aisle and the
            # remaining movement on this turn.
            avoid = (
                active and policy.pace == "avoid" and idx < 15 and (idx >= 8 or seen)
            )
            main = "disengage" if avoid else "dash"
        allowance = (30 - 5 * exhaustion[0]) * (2 if main == "dash" else 1)
        if held:
            allowance = 0
        begin = idx
        spent = 0
        odd = False
        while idx < end:
            a = edges[idx - 1].to
            edge = edges[idx]
            fee, newodd = edge.debit(a, odd, alt)
            if fee + spent > allowance:
                break
            if leaderReady and idx == 8:
                leaderReady = False
                idx += 1
                spent += fee
                odd = newodd
                grab("tail", "V12/ready", tail)
                if held:
                    break
                continue
            if active and idx >= 8:
                seen = True
            if (
                active
                and not reaction
                and main != "disengage"
                and lane.span(a, g.POST, alt) <= 5 < lane.span(edge.to, g.POST, alt)
            ):
                reaction = True
                # A separate control withholds any further departure attacks.
                if policy.stationed or first is None:
                    label = (
                        "new-guard/" + guard + "/opportunity"
                        if first is None
                        else f"aid/{guard}/opp/{rounds}"
                    )
                    grab("post", label, g.POST)
                    if held:
                        break
            idx += 1
            spent += fee
            odd = newodd
        log.append([t, "move", begin, idx, allowance, spent, edges[idx - 1].to, main])
        if main == "dash":
            dash(0)
        if idx == end:
            reached = True
            t += 6
            return finish("edge")
        if exhaustion[0] >= 5:
            return finish("exhausted")
        if policy.strike and attempted > 0:
            for w in sorted(held):
                if subdue(w):
                    return finish("knocked-out")
        if idx < 10 and held:
            # On the wall, the sentry's real turn has arrived. Its
            # reaction renews, but it cannot use that to grab twice.
            t += 6
            continue
        if idx < 10:
            t += 6
            continue
        if active:
            reaction = False
            if "post" not in held and lane.span(g.POST, edges[idx - 1].to, alt) <= 5:
                label = (
                    "new-guard/" + guard + "/action"
                    if first is None
                    else f"aid/{guard}/act/{rounds}"
                )
                if not contest("post", g.POST):
                    grab("post", label, g.POST)
        if "tail" not in held and exhaustion[1] < 5:
            # First move laterally into the aisle, then pursue by the
            # witnessed bends. Do not step onto the carrier or post.
            pace = 30 - 5 * exhaustion[1]
            cost = 0
            start = list(tail)
            if tail_idx is None:
                target = 10 if witnessed else 14
                if target < idx:
                    dest = edges[target - 1].to
                    cost = lane.span(tail, dest, alt)
                    grid.consistent(cost == 5, "wrong sentry start")
                    tail_idx = target
                    tail = list(dest)
            if tail_idx is not None:
                parity = False
                while tail_idx + 1 < idx:
                    e = edges[tail_idx]
                    debit, parity2 = e.debit(tail, parity, alt)
                    if cost + debit > 2 * pace:
                        break
                    tail_idx += 1
                    cost += debit
                    parity = parity2
                    tail = list(e.to)
            log.append([t, "follow", start, list(tail), cost, pace])
            if cost <= pace and lane.span(tail, edges[idx - 1].to, alt) <= 5:
                if not contest("tail", tail):
                    grab("tail", f"chase/action/{rounds}", tail)
            if cost > pace:
                dash(1)
        require(idx > previous or held, "unsettled collision")
        t += 6
    raise ValueError("unresolved episode at artificial bound")
