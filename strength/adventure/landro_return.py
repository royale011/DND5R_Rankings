"""L28 extraction and escape receipts after the approach. Never a full combat rating."""

from dataclasses import dataclass, replace
from hashlib import blake2b
from math import ceil

from .chain_catalog import require
from .landro import Engine, act, dispel_choice, paid
from .social_actions import assign, flags


class Stream:
    """Every roll has an event address. No shared cursor between parties or plans."""

    def __init__(self, seed):
        self.seed = str(seed).encode() + b"/"

    def number(self, key, faces):
        counter = 0
        while True:
            raw = blake2b(self.seed + key.encode() + b"/" + str(counter).encode(), digest_size=8).digest()
            n = int.from_bytes(raw, "little")
            if n < 2**64 - (2**64) % faces:
                return n % faces + 1
            counter += 1

    def dice(self, key, n, faces):
        return sum(self.number(f"{key}/{i}", faces) for i in range(n))

    def hand(self, amounts, index):
        target = self.number(f"opening/{index}", 10**12) - 1
        threshold = 0
        for card, mass in amounts:
            threshold += mass
            if target < threshold:
                return card
        raise ValueError("missing hand")


def weights(counter):
    total = 0
    result = []
    prev = 0
    for h, w in counter.items():
        total += w
        end = round(10**12 * total)
        require(end > prev, "lost branch")
        result.append((h, end - prev))
        prev = end
    require(total == 1 and prev == 10**12, "weights")
    return tuple(result)


class Player:
    def __init__(self, hand, hp):
        require(type(hp) is int and 0 < hp <= hand.hp, "unverified entry HP")
        self.h = hand
        self.hp = hp
        self.slots = list(hand.slots)
        self.pact = hand.pact
        self.reaction = True
        self.prone = False
        self.path = 0
        self.climbing = False
        self.floating = False
        self.flying = False
        self.boot = False
        self.ran = False
        self.end_drop = False
        self.lives = 9 if hand.nine_lives else 0
        self.uses = []
        self.ring = False
        self.carry = False

    def harm(self, amount):
        # No post-zero rescue or Death Save is inferred. Preserve a conscious
        # ally by using a remaining life only when not killed outright.
        require(self.hp > 0 and amount >= 0, "invalid damage")
        if amount >= self.hp and amount - self.hp < self.h.hp and self.lives:
            self.lives -= 1
            self.hp = 1
        else:
            self.hp = max(0, self.hp - amount)

    def fall(self, damage):
        # The roster contains only full Monks at this gate; the only named Monk has 2 levels.
        if self.h.cls == "Monk" and self.h.running and self.reaction and self.hp:
            self.reaction = False
            damage = max(0, damage - 65)
        if self.hp:
            self.harm(damage)
        self.prone = self.prone or damage > 0

    def price(self, rank):
        normal = next((i for i, n in enumerate(self.slots, 1) if i >= rank and n), None)
        return 5 if self.pact and rank <= 5 and (normal is None or normal > 5) else normal

    def spend(self, spell, rank, *, reaction=False):
        if not (self.hp > 0 and self.h.knows(spell)) or reaction and not self.reaction:
            return False
        slot = self.price(rank)
        if slot is None:
            return False
        if slot == 5 and self.pact:
            self.pact -= 1
        else:
            self.slots[slot - 1] -= 1
        if reaction:
            self.reaction = False
        self.uses.append((spell, slot))
        return True


@dataclass(frozen=True)
class Opening:
    # Conditions fixed before seeing a roll. The default is a known shaft
    # with two available ropes and one prepared anchor, not granted to all runs.
    tag: str = "prepared"
    warned: bool = True
    anchor: bool = True
    ropes: tuple = (50, 50)
    knot_allowance: int = 10
    short_drop: bool = False
    setup_actions: int = 6
    wall: bool = True
    ring_window: bool = False
    crystal: bool = False
    spell: bool = True
    health: int = 50
    exposure: int = 1
    turns: int = 9
    descent: str = "safe"
    armor: bool = True
    boost: bool = False
    reuse: bool = False
    exhausted: bool = False
    boots_ready: bool = True
    jet: str = "none"
    shock: bool = False
    discover: bool = False
    reaction_free: bool = True
    recover: bool = True
    reserve: bool = False
    used_lives: int = 0

    def __post_init__(self):
        flags(
            self.warned,
            self.anchor,
            self.wall,
            self.ring_window,
            self.crystal,
            self.spell,
            self.armor,
            self.boost,
            self.reuse,
            self.exhausted,
            self.discover,
            self.reaction_free,
            self.recover,
            self.boots_ready,
            self.shock,
            self.reserve,
            self.short_drop,
        )
        require(type(self.used_lives) is int and 0 <= self.used_lives <= 9, "invalid lives")
        require(
            not self.short_drop
            or (self.ropes == (50, 50) and self.knot_allowance == 10 and self.descent != "queue"),
            "unexpected partial rope",
        )
        require(self.jet in ("none", "lead", "all"), "unknown trap exposure")
        require(
            self.exposure in (0, 1) and not (self.boost and self.descent in ("feather", "drop")),
            "mixed exposure",
        )
        require(type(self.ropes) is tuple and all(type(x) is int and x > 0 for x in self.ropes), "rope")
        require(
            all(type(x) is int and x >= 0 for x in (self.setup_actions, self.knot_allowance, self.exposure))
            and 1 <= self.health <= 100
            and self.turns in (9, 10)
            and self.descent in ("safe", "queue", "drop", "feather"),
            "exposure controls",
        )


def tie(people, top, setup, rng):
    # One anchor knot, plus a join for each additional length. No time-free rerolls.
    if (
        not setup.warned
        or not setup.anchor
        or not setup.ropes
        or sum(setup.ropes) - setup.knot_allowance < top - (10 if setup.short_drop else 0)
    ):
        return False, 0
    team = tuple(p.h.entry.seat.actor for p in people)
    i, _ = assign(team, ("Sleight",))
    check = team[i]["Sleight"]
    knots = 0
    for j in range(setup.setup_actions):
        roll = rng.number(f"knot/{knots}/{j}", 20)
        if max(check.floor, roll) + check.modifier >= 10:
            knots += 1
        if knots == len(setup.ropes):
            return True, j + 1
    return False, setup.setup_actions


def feather_plan(people, *, paying=None):
    # One separate fall per traveler, except a wearer of the attuned ring.
    # An incapacitated traveler prevents this particular plan.
    if not all(p.hp for p in people):
        return None
    needed = sum(not p.ring for p in people)
    for i, p in enumerate(people):
        if p.h.knows("Feather Fall") and sum(p.slots) + p.pact - int(i == paying) >= needed:
            return i
    return None


def remaining_entry(p):
    # Keep qualification and ability from the signed card. Determine availability
    # and rank anew after each expenditure, before choosing between allies.
    e = p.h.entry
    rank = p.price(3)
    if e.casting is None or rank is None or not p.hp or not p.h.knows("Dispel Magic"):
        return e._replace(slot=None)
    return e._replace(slot=rank)


def acquire(people, setup, rng):
    team = tuple(remaining_entry(p) for p in people)
    state = Engine(has_crystal=setup.crystal, consent=setup.crystal)
    # The starting seats are within the active paladin's 10 ft aura.
    save = [
        team[i].seat.wis_save + (0 if q.h.aura else max(p.h.aura for p in people))
        for i, q in enumerate(people)
    ]
    strongest = sorted(range(4), key=lambda i: (-save[i], -people[i].hp))
    carrier = strongest[0]
    if setup.crystal:
        state, _ = act(state, 0, "transfer")
        # Collection is still owed. Activation, fall and attacks start first.
        return state, carrier, 0
    eligible = tuple(
        e
        if not setup.reserve or setup.descent != "feather" or feather_plan(people, paying=i) is not None
        else e._replace(slot=None)
        for i, e in enumerate(team)
    )
    caster = dispel_choice(eligible) if setup.spell else None
    actions = 0
    if caster is not None:
        p = people[caster]
        e = team[caster]
        paid(p.h.entry)
        if p.spend("Dispel Magic", 3):
            actions += 1
            state, _ = act(
                state, 0, "dispel", check=rng.number(f"dispel/{caster}", 20) + e.casting, slot=p.uses[-1][1]
            )
            if state.suppress_until is not None:
                state, _ = act(state, 1, "touch")
                return state, carrier, actions + 1
    # Bounded control: one declared try per willing adventurer. If a
    # volunteer drops, do not credit whoever might later recover the rod.
    for i in strongest:
        p = people[i]
        roll = rng.number(f"touch/{i}", 20) + save[i]
        state, harm = act(state, actions, "touch", check=roll, damage=rng.dice(f"psychic/{i}", 2, 10))
        actions += 1
        p.harm(harm)
        if p.hp == 0:
            return None, i, actions
        if state.held:
            return state, i, actions
    return None, carrier, actions


def volley(p, i, wave, rng, *, focus=False):
    """One adjacent Medium sentinel per entrant. Stop at 0 HP; no free reuse of Shield."""
    protected = False
    maintained = focus
    for hit in range(2):
        if p.hp == 0:
            break
        key = f"guardian/{wave}/{i}/{hit}"
        roll = max(rng.number(f"{key}/d/{n}", 20) for n in range(1 + int(p.prone)))
        armor = p.h.armor + 5 * protected
        if roll == 1 or (roll != 20 and roll + 7 < armor):
            continue
        # Cast on a declared hit, without reading the total or the damage die.
        if not protected and p.spend("Shield", 1, reaction=True):
            protected = True
            armor += 5
        if roll == 20 or roll + 7 >= armor:
            harm = 4 + rng.dice(key + "/damage", 4 if roll == 20 else 2, 6)
            p.harm(harm)
            if maintained and (
                not p.hp or rng.number(key + "/con", 20) + p.h.entry.seat.con_save < max(10, harm // 2)
            ):
                maintained = False
    return maintained


def leave(people, paths, setup, rng, secured, who, loose):
    """Use actual turns to descend. A blocked path loses movement rather than passing a teammate.

    Staged pressure, not open-ended pursuit: the specified adjacent volleys are
    followed by Disengage on departure. No extra attack rolls after the lip.
    """
    out = set()
    waiting = set()
    drop = setup.descent in ("drop", "feather")
    # Keep one joined line for one person. The other lane uses the wall or waits.
    rope = secured and not drop

    def below(i):
        return 0 < paths[i]["cells"][people[i].path][2] < paths[i]["start"][2]

    def needs_wall(i):
        return (
            paths[i]["cells"][people[i].path][2] == paths[i]["start"][2]
            and not people[i].flying
            and not people[i].h.running
            and not drop
            and not (rope and (setup.descent == "queue" or i == reserved))
        )

    reserved = min(
        range(4),
        key=lambda j: (
            not people[j].hp,
            people[j].flying or people[j].h.running,
            people[j].h.entry.seat.actor["Athletics"].modifier,
            j,
        ),
    )

    def occupied(i, cell):
        return any(
            j != i and j not in out and paths[j]["cells"][q.path] == cell for j, q in enumerate(people)
        )

    # Ability comparison: arrange one jump per round only after a warning.
    # The caster jumps last. Reactions reset at the start of their own turns.
    caster = feather_plan(people) if setup.descent == "feather" else None
    order = tuple(range(4))  # fixed order; never reschedule initiative to match a spell
    elapsed = 0
    for r in range(setup.turns):
        elapsed += 1
        for i in order:
            p = people[i]
            if not p.hp or i in out or i in waiting:
                continue
            s = p.h.entry.seat
            p.reaction = True
            trace = paths[i]
            if p.floating:
                landing = trace["steps"].index("rubble")
                if occupied(i, trace["cells"][landing]):
                    # A collision needs its own resolution. Never declare the jumper safe.
                    waiting.add(i)
                    continue
                p.path = landing
                p.floating = False
            actions = 1
            # In a pressure window the first turn is used to disengage.
            if not r and setup.exposure:
                actions = 0
            if loose:
                # A transferred piece is on the dais, adjacent to all four opening seats.
                # If the original carrier fell, use the actual adjacent square instead.
                original = paths[who]["start"]
                reach = max(abs(a - b) for a, b in zip(trace["start"], original, strict=True)) <= 5
                if who == i or (setup.recover and not people[who].hp and (not people[who].carry or reach)):
                    p.carry = True
                    loose = False
            speed = max(s.speed, 60) if p.flying and not p.boot else s.speed
            cost = 0
            if p.prone:
                cost += speed // 2
                p.prone = False
            if (
                setup.descent == "feather"
                and i == caster
                and any(
                    j != i
                    and q.hp
                    and not q.ring
                    and j not in out
                    and paths[j]["cells"][q.path][2] == paths[j]["start"][2]
                    for j, q in enumerate(people)
                )
            ):
                continue
            if p.h.running and not drop and not p.flying and not p.ran:
                # The entire vertical segment must fit on the same turn.
                last = trace["steps"].index("rubble")
                if sum(trace["costs"][p.path : last]) + cost > speed * (
                    1 + actions + int(s.swift)
                ) or occupied(i, trace["cells"][last]):
                    continue
                p.ran = True
            # The team can see whether the previous user has cleared the line.
            # Someone already on the wall keeps climbing rather than teleporting to the rope.
            if (
                rope
                and setup.reuse
                and not p.climbing
                and needs_wall(i)
                and paths[i]["cells"][p.path][2] == trace["start"][2]
                and paths[reserved]["cells"][people[reserved].path][2] == 0
            ):
                reserved = i
            if not p.climbing and needs_wall(i):
                if not setup.wall:
                    waiting.add(i)
                    continue
                if not actions:
                    continue
                actions = 0
                q = s.actor["Athletics"]
                if max(q.floor, rng.number(f"wall/{i}/{r}", 20)) + q.modifier < 12:
                    continue
                p.climbing = True
            budget = speed * (1 + actions + int(s.swift))

            def price_at(n, trace=trace, p=p):
                kind = trace["steps"][n]
                extra = (
                    kind == "rubble" or (kind == "shaft" and not (p.h.climbing or p.ran))
                ) and not p.flying
                return trace["costs"][n] * (1 + int(extra))

            while p.path < len(trace["steps"]):
                here = trace["steps"][p.path]
                n = p.path + 1
                cell = trace["cells"][n]
                price = price_at(p.path)
                gap = trace["start"][2] - sum(setup.ropes) + setup.knot_allowance
                if (
                    here == "shaft"
                    and setup.short_drop
                    and rope
                    and gap == 10
                    and trace["cells"][p.path][2] == gap
                    and i == reserved
                    and not (p.climbing or p.ran or p.flying)
                ):
                    bottom = trace["steps"].index("rubble")
                    landing = trace["cells"][bottom]
                    if not occupied(i, landing):
                        p.path = bottom
                        p.end_drop = True
                        if not p.ring:
                            p.fall(rng.dice(f"tail/{i}", 1, 6))
                    break
                if (
                    here == "shaft"
                    and not (p.flying or p.ran)
                    and setup.descent == "queue"
                    and rope
                    and any(j != i and below(j) and not (people[j].flying or people[j].ran) for j in range(4))
                ):
                    break
                if here == "shaft" and drop and not p.flying:
                    # No arbitrary free group jump. Select only someone actually falling.
                    n = trace["steps"].index("rubble")
                    cell = trace["cells"][n]
                    price = 0
                    if setup.descent == "feather" and not p.ring:
                        if caster is None or not people[caster].hp:
                            waiting.add(i)
                            break
                        helper = people[caster]
                        helper_path = paths[caster]
                        at = helper_path["cells"][helper.path]
                        source = trace["cells"][p.path]
                        if (
                            caster in out
                            or at[2] != source[2]
                            or max(abs(x - y) for x, y in zip(at, source)) > 60
                            or not helper.reaction
                            or helper.price(1) is None
                        ):
                            break
                if cost + price > budget:
                    break
                if occupied(i, cell):
                    # 2024: allies may be passed at normal cost. Never end there.
                    # Do not volunteer to jump into an occupied landing zone.
                    if here == "shaft" and drop:
                        break
                    while n < len(trace["steps"]) and occupied(i, cell):
                        next_kind = trace["steps"][n]
                        if (
                            setup.short_drop
                            and rope
                            and gap == 10
                            and i == reserved
                            and trace["cells"][n][2] == gap
                        ):
                            break
                        if next_kind == "shaft" and drop:
                            break
                        if (
                            next_kind == "shaft"
                            and not (p.flying or p.ran)
                            and setup.descent == "queue"
                            and rope
                            and any(
                                j != i and below(j) and not (people[j].flying or people[j].ran)
                                for j in range(4)
                            )
                        ):
                            break
                        price += price_at(n)
                        n += 1
                        cell = trace["cells"][n]
                    if occupied(i, cell) or cost + price > budget:
                        break
                if here == "shaft" and drop and not p.flying:
                    if setup.descent == "feather" and not p.ring:
                        require(people[caster].spend("Feather Fall", 1, reaction=True), "missed fall")
                    if setup.descent == "drop" and not p.ring:
                        h = trace["cells"][p.path][2]
                        p.fall(rng.dice(f"fall/{i}", min(20, h // 10), 6))
                    else:
                        # All declared descents are 85 or 100 feet. Never count a
                        # second 60 ft in this round, or use the spell before a fall.
                        n = p.path + 12
                        p.floating = True
                    p.path = n
                    break
                p.path = n
                cost += price
            if p.path == len(trace["steps"]):
                out.add(i)
        if len(out) == 4 or not any(p.hp and i not in out | waiting for i, p in enumerate(people)):
            break
    return out, elapsed


def replay(team, paths, setup, seed):
    rng = Stream(seed)
    people = [Player(h, ceil(h.hp * setup.health / 100)) for h in team]
    for p in people:
        p.lives = max(0, p.lives - setup.used_lives)
    if setup.discover:
        actors = tuple(p.h.entry.seat.actor for p in people)
        a, _ = assign(actors, ("Perception",))
        s = actors[a]["Perception"]
        found = max(s.floor, rng.number(f"crystal/{a}", 20)) + s.modifier >= 11
        setup = replace(setup, crystal=found)
    for p in people:
        p.reaction = setup.reaction_free
    for p in people:
        if setup.exhausted:
            p.slots = [0] * len(p.slots)
            p.pact = 0
        if (
            p.h.cls == "Wizard"
            and p.h.knows("Mage Armor")
            and p.h.armor == 13 + p.h.dex
            and (not setup.armor or not p.spend("Mage Armor", 1))
        ):
            p.h = p.h._replace(armor=10 + p.h.dex)
    if setup.ring_window:
        # The peaceful brokerage, choice of ring, open attunement slot and time
        # to equip are explicit inputs. The additional offer still needs a roll.
        actors = tuple(p.h.entry.seat.actor for p in people)
        a, _ = assign(actors, ("Persuasion",))
        s = actors[a]["Persuasion"]
        people[1].ring = max(s.floor, rng.number(f"ring/{a}", 20)) + s.modifier >= 14
    # Conditional traversal of L26. No party treats unseen trap details as orders.
    # If the high lookout goes first, no one else is in the line. All other
    # combats before L28 remain controlled inputs; the jet never fires twice.
    victims = 0
    if setup.jet != "none":
        slots = range(4) if setup.jet == "all" else (2,)
        # One jet, one simultaneous group of falls, in sight and inside 60 ft.
        # In the four-person column the evaluated slot is second (all in a 10 ft aura).
        falling = []
        for i in slots:
            person = people[i]
            aura = 0 if person.h.aura or setup.jet == "lead" else max(p.h.aura for p in people)
            if rng.number(f"jet/{i}", 20) + person.h.entry.seat.dex_save + aura < 15:
                falling.append(i)
        victims = len(falling)
        for i in falling:
            person = people[i]
            person.harm(rng.dice(f"water/{i}", 4, 10))
        exposed = [i for i in falling if not people[i].ring]
        if setup.shock and exposed and not any(x.spend("Feather Fall", 1, reaction=True) for x in people):
            for i in exposed:
                people[i].fall(rng.dice(f"jetfall/{i}", 6, 6))
        for person in people:
            person.reaction = setup.reaction_free
            person.prone = False  # survivors already stood for the second ascent
    halted = any(not p.hp for p in people)
    if setup.descent == "feather" and feather_plan(people) is None:
        setup = replace(setup, descent="safe")
    # Before pulling the rod the team knows whether its next payment
    # would invalidate a previously costed exit. Preserve setup time here.
    upcoming = (
        dispel_choice(tuple(remaining_entry(p) for p in people))
        if setup.spell and not setup.crystal
        else None
    )
    if (
        setup.descent == "feather"
        and not setup.reserve
        and upcoming is not None
        and feather_plan(people, paying=upcoming) is None
    ):
        setup = replace(setup, descent="safe")
    secured, n = (
        tie(people, paths[0]["start"][2], setup, rng)
        if not halted and setup.descent in ("safe", "queue")
        else (False, 0)
    )
    # Conditional on informed staging, components, spending the action and
    # touching four willing party members before retrieval.
    source = None
    if not halted and setup.boost and setup.warned:
        for i, p in enumerate(people):
            if p.spend("Fly", 6):
                source = i
                break
    if not halted and setup.warned and setup.boots_ready and setup.descent in ("safe", "queue"):
        for p in people:
            if p.h.wings and source is None:
                p.flying = p.boot = True
    state, carrier, actions = (None, 0, 0) if halted else acquire(people, setup, rng)
    maintained = source is not None and people[source].hp > 0
    out = set()
    elapsed = 0
    originally = False
    recovered = False
    if state is not None:
        people[carrier].carry = state.held
        for i, p in enumerate(people):
            p.prone = (
                rng.number(f"shake/{i}", 20)
                + p.h.entry.seat.dex_save
                + (0 if p.h.aura else max(q.h.aura for q in people))
                < 14
            )
        for wave in range(setup.exposure):
            for i, p in enumerate(people):
                keeps = volley(p, i, wave, rng, focus=i == source and maintained)
                if i == source:
                    maintained = keeps
        if maintained:
            for p in people:
                p.flying = True
        if setup.descent == "feather" and feather_plan(people) is None:
            # Shield or a casualty can force a switch. No retroactive rope.
            setup = replace(setup, descent="safe")
        originally = state.held
        # Preserve the former holder as the location marker while picking up.
        out, elapsed = leave(
            people, paths, setup, rng, secured, carrier, not state.held or people[carrier].hp == 0
        )
        if people[carrier].hp == 0:
            people[carrier].carry = False
        recovered = any(p.carry and i != carrier for i, p in enumerate(people))
    held = originally or any(p.carry for p in people)
    require(sum(p.carry for p in people) <= 1, "duplicated rod")
    delivered = any(p.carry and i in out for i, p in enumerate(people))
    for p in people:
        require(
            sum(p.slots) + p.pact + len(p.uses) == (0 if setup.exhausted else sum(p.h.slots) + p.h.pact),
            "unbalanced slots",
        )
    return {
        "jetHits": victims,
        "stoppedAtJet": int(halted),
        "tailDrops": sum(p.end_drop for p in people),
        "boots": sum(p.boot for p in people),
        "ran": sum(p.ran for p in people),
        "secured": int(secured),
        "ring": int(people[1].ring),
        "crystal": int(setup.crystal),
        "setupActions": n,
        "takeActions": actions,
        "trigger": int(state is not None),
        "collected": int(held),
        "outside": len(out),
        "fly": int(source is not None),
        "flying": int(maintained),
        "rodOut": int(delivered),
        "recovered": int(recovered),
        "ownOut": int(0 in out),
        "othersOut": len(out - {0}),
        "ownDown": int(not people[0].hp),
        "othersDown": sum(not p.hp for p in people[1:]),
        "allOut": int(delivered and len(out) == 4),
        "down": sum(not p.hp for p in people),
        "escapeTurns": elapsed,
        "slots": sum(len(p.uses) for p in people),
        "feather": sum(k == "Feather Fall" for p in people for k, _ in p.uses),
        "lifeUses": sum(9 - setup.used_lives - p.lives for p in people if p.h.nine_lives),
        "dispels": sum(k == "Dispel Magic" for p in people for k, _ in p.uses),
        "shields": sum(k == "Shield" for p in people for k, _ in p.uses),
        "hpLeft": sum(p.hp for p in people),
    }
