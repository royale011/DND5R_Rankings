"""Is the original holder still able to bring the mandolin back?

The model starts at the C15 trunk with a key and ends only upon a real
return in the verified-road control. It does not grant access to the room.
"""

import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.adventure import burden_sheets, inputs
from strength.adventure import celestial_six as six
from strength.adventure import grid_policy as grid
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.landro_return import Stream
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.rescue_targets import Casualty
from strength.adventure.validation import digest, encode
from strength.resources.cold_cards import options

PUBLIC = ROOT / "docs/work-notes/axe-return-20261227"
SEEDS = tuple(offset + j for offset in (49505000, 49559000) for j in range(512))
TEAM = ("seat", "Fighter", "Rogue", "Wizard")
AC = (18, 17, 16, 16)
INIT = (-1, 5, 4, 3)
CON = (3, 6, 2, 2)
MAX = (53, 58, 45, 38)
FLOOR = ((0, 0), (0, 1), (0, 2), (0, 3))
BODY = ((1, 1), (1, 2), (2, 1), (2, 2))
CASES = (
    "alone",
    "relay",
    "known",
    "warn",
    "flight",
    "help",
    "handoff",
    "briefed",
    "aided",
)
ARMS = (*six.CHOICES, "Ref")


def route_check(mode, seat, pt):
    def steps(a, b):
        low, high = sorted(abs(x - y) for x, y in zip(a, b, strict=True))
        return 5 * (high + (low // 2 if mode == "alternating" else 0))

    grid.consistent(
        pt == FLOOR[seat]
        and min(steps(pt, z) for z in BODY) == 5
        and max(steps(pt, z) for z in FLOOR) <= 15,
        "bad perimeter",
    )


def relay_cost(actor, owner, stood):
    # In this experiment the team has one unobstructed file and open
    # hands for a pickup. Crossing an ally is ordinary terrain. All four
    # cells stay in the same foe's reach. Return to the original space.
    require(actor in range(4) and owner in range(4), "bad aisle")
    travel = 10 * max(0, abs(actor - owner) - 1)
    return travel + 15 * int(stood)


def check_people(root):
    teams = six.choice(root)
    issued = []
    for c in teams.values():
        sheet = c[1]
        require(
            {"Healing Word", "Remove Curse"}.isdisjoint(sheet["known"])
            and "Shield" in sheet["free"]
            and "Misty Step" in sheet["known"]
            and sheet["skill"][3] == -1,
            "different daily entry",
        )
    plan = six.roster.index.named_cards.card(root / "cards", six.KEY, 6, "default")
    hero = six.roster.career.current(plan)
    core = six.roster.index.inputs(hero)
    require(
        core["ac"] == 18
        and core["saves"] == [2, -1, 3, -1, 3, 6]
        and hero["hit_points"] == 53
        and {"Thirsting Blade", "Eldritch Smite", "Pact of the Blade"}
        <= set(hero["action_economy"]["invocations"])
        and "Great Weapon Master" in {z["name"] for z in hero["features"]}
        and any(z["name"] == "Javelin" and z["hit"] == 5 for z in core["weapons"])
        and hero["resource_pools"]["healing_light"]["dice"] == 6
        and any(z["name"] == "Greatsword" and z["hit"] == 6 for z in core["weapons"]),
        "unverified celestial",
    )
    issued.append(digest(hero))
    with inputs.full_vocabulary():
        for i, n in enumerate(("Ref", *TEAM[1:])):
            c = options(n, 6, 0, 0)[0][1][0]
            gear = burden_sheets.kit(n, 6)
            require(
                c["hp"] == (MAX[i] if i else 38)
                and c["ac"] == (AC[i] if i else 16)
                and c["save"][2] == (CON[i] if i else 2)
                and (bool(i) or c["save"][4] == 2)
                and c["stat"][1] == (INIT[i] if i else 2)
                and gear["normal100"] >= gear["load100"],
                "incorrect companion",
            )
            if n == "Wizard":
                require(c["skills"][3] == 10, "check the proposed investigator")
                require(
                    {"Magic Missile", "Mage Armor", "Shield"} <= set(c["known"])
                    and tuple(c["slots"][:3]) == (4, 3, 3),
                    "missing spell",
                )
            else:
                require(
                    (
                        "Scimitar"
                        if n == "Fighter"
                        else "Shortsword"
                        if n == "Rogue"
                        else "Dagger"
                    )
                    in {v[0] for v in gear["items"]},
                    "gear",
                )
            issued.append(digest([c, gear]))
    return issued


class Exit:
    def __init__(self, seed, focus, *, version, mode, owner, slots, wake):
        require(
            focus in ARMS
            and version in ("MM", "XMM")
            and mode in grid.MODES
            and owner in (0, 1, 2)
            and 0 <= slots <= 2
            and type(wake) is bool,
            "arrival state",
        )
        self.old = version == "MM"
        self.rng = Stream(seed)
        self.sub = focus == "Ref"
        self.owner = owner
        self.ground = False
        self.chain = []
        self.pact = slots if not self.sub else 0
        self.wake = wake
        self.team = [
            Casualty(
                v if i or not self.sub else 38,
                v if i or not self.sub else 38,
                False,
                character=True,
            )
            for i, v in enumerate(MAX)
        ]
        self.hp = 84 if self.old else 78
        self.shield = set()
        self.reactions = set(range(4))
        self.prone = False
        self.mage = [3, 3, 3]  # Mage Armor on an earlier turn
        self.healing = 6
        self.free = 0 if self.sub else 1
        self.wind = 3
        self.extra = True
        self.slept = set()
        self.immune = set()
        self.count = Counter()
        self.initiative = sorted(
            range(5),
            key=lambda i: (
                -(
                    2
                    if i == 0 and self.sub
                    else INIT[i]
                    if i < 4
                    else 2
                    if self.old
                    else 5
                )
                - self.rng.number("init/" + str(i), 20),
                self.rng.number("tie/" + str(i), 2**32),
            ),
        )

    def able(self, i):
        return bool(self.team[i].hp and i not in self.slept)

    def noise(self, r, i, *, retry=False):
        if i in self.immune or self.team[i].dead or i in self.slept and not retry:
            return
        val = self.rng.number(f"drone/{i}/" + (str(r) if retry else "first"), 20)
        if val + (2 if not i and self.sub else CON[i]) >= 12:
            self.slept.discard(i)
            self.immune.add(i)
            self.count["retry"] += int(retry)
        else:
            self.count["newSleeper"] += int(i not in self.slept)
            self.slept.add(i)
            self.team[i].prone = True
            if i == self.owner:
                self.ground = True

    def hurt(self, i, damage):
        require(not self.team[i].dead, "dead target")
        self.team[i].harm(damage)
        if i == self.owner and not self.team[i].hp:
            self.ground = True
        if damage and i in self.slept:
            self.immune.add(i)
            self.slept.remove(i)

    def pay(self, top):
        priority = (2, 1, 0) if top else (0, 1, 2)
        for j in priority:
            if self.mage[j]:
                self.mage[j] -= 1
                return j + 1
        return 0

    def enemy(self, r):
        self.prone = False
        if not self.old:
            for i in range(4):
                self.noise(r, i)
        i = self.owner
        if self.ground or not self.able(i):
            # A separate opportunity to reclaim a dropped case. Do not
            # presume victory, successful snatching or pursuit beyond it.
            self.count["pickupWindow"] = 1
            return
        n = f"sting/{r}"
        face = self.rng.number(n, 20)
        ac = (16 if i == 0 and self.sub else AC[i]) + 5 * int(i in self.shield)
        if face == 1 or face != 20 and face + 5 < ac:
            return
        if (
            i in self.reactions
            and i in (0, 3)
            and (self.free if i == 0 else self.pay(False))
        ):
            if not i:
                self.free -= 1
            self.reactions.remove(i)
            self.shield.add(i)
            self.count["guard"] += 1
            if face != 20 and face + 5 < ac + 5:
                return
        crit = 2 if face == 20 else 1
        physical = self.rng.dice(n + "/pierce", 4 * crit, 6) + 2
        necrotic = self.rng.dice(n + "/decay", (7 if self.old else 6) * crit, 6)
        if i == 2 and i in self.reactions:
            self.reactions.remove(i)
            # Uncanny Dodge halves this attack once. Allocate the odd
            # point to piercing, then debit only the remaining necrotic part.
            reduced = (physical + necrotic) // 2
            necrotic //= 2
            physical = reduced - necrotic
        self.hurt(i, physical + necrotic)
        p = self.team[i]
        p.maximum = max(0, p.maximum - necrotic)
        p.hp = min(p.hp, p.maximum)
        if not p.maximum:
            p.kill("decay")

    def player(self, i, r):
        p = self.team[i]
        if p.dead:
            return
        self.shield.discard(i)
        self.reactions.add(i)
        if self.old:
            self.noise(r, i)
        if p.dying:
            p.death_save(self.rng.number(f"save/{i}/{r}", 20))
        if not self.able(i):
            if not self.old and i in self.slept:
                self.noise(r, i, retry=True)
            return
        start = f"turn/{r}/{i}"
        bonus = True
        moving = p.prone
        p.prone = False
        if not i and not self.sub and self.healing:
            # A restorative die helps an actual injury, not the Drone.
            targets = [
                j
                for j, a in enumerate(self.team)
                if not a.dead and 2 * a.hp <= a.maximum
            ]
            if targets:
                j = min(targets, key=lambda k: (self.team[k].hp, k))
                spent = min(3, self.healing)
                self.healing -= spent
                bonus = False
                self.team[j].heal(self.rng.dice(start + "/light", spent, 6))
        if i == 1 and self.wind and p.hp * 2 <= p.maximum:
            self.wind -= 1
            p.heal(6 + self.rng.number(start + "/wind", 10))
        if self.ground or not self.able(self.owner):
            # A different crew member cannot simply regain possession
            # by restoring HP. Picking up the fallen case takes this turn.
            steps = relay_cost(i, self.owner, moving)
            require(steps <= 60, "out of range")
            # Dash where needed and spend the one object interaction.
            self.count["relayFeet"] += steps
            self.count["dash"] += int(steps > 30)
            if self.owner != i:
                self.chain.append(
                    (6 * (r - 1) + 1 + self.initiative.index(i), self.owner, i)
                )
            self.owner = i
            self.ground = False
            self.count["relay"] += 1
            return
        if self.wake and i == 1:
            # Declared before contact. Only one adjacent consenting
            # companion, one unarmed attack, never hit a dying creature.
            targets = [j for j in (0, 2) if j in self.slept and self.team[j].hp > 1]
            if targets:
                k = targets[0]
                a, b = [self.rng.number(start + "/wake/" + str(v), 20) for v in (0, 1)]
                if max(a, b) == 20 or (
                    max(a, b) > 1
                    and max(a, b) + 3 >= (16 if not k and self.sub else AC[k])
                ):
                    self.hurt(k, 1)
                    self.count["woken"] += 1
                self.count["tried"] += 1
                # Spend the whole action attending to the companion.
                return
        if i == 3:
            rank = self.pay(True)
            if rank:
                self.hp -= (rank + 2) * (1 + self.rng.number(start + "/missiles", 4))
                return
        swings = 1
        if not i and not self.sub and i != self.owner:
            swings = 2
        if i == 1:
            swings = 4 if self.extra else 2
            self.extra = False
        heavy = not i and not self.sub and self.owner != i
        smitten = False
        hew = False
        for j in range(swings + 1):
            if j == swings and not hew:
                break
            if j == swings:
                self.count["hew"] += 1
            tag = start + "/" + str(j)
            die = self.rng.number(tag + "/strike", 20)
            rogue = i == 2
            adjacent = any(k != i and self.able(k) for k in range(4))
            if self.prone or (rogue and not moving):
                die = max(die, self.rng.number(tag + "/edge", 20))
            hit, size, flat = (
                (6, 6, 3)
                if heavy
                else (5, 4, 2)
                if not i and self.sub
                else (5, 6, 2)
                if not i
                else (8, 6, 5)
                if i == 1
                else (7, 6, 4)
                if rogue
                else (6, 4, 3)
            )
            if die == 1 or die != 20 and die + hit < 15:
                continue
            n = 2 if die == 20 else 1
            amount = flat + self.rng.dice(tag + "/hurt", (2 if heavy else 1) * n, size)
            if rogue and (self.prone or adjacent or not moving):
                amount += self.rng.dice(tag + "/sneak", 3 * n, 6)
            if not i and not self.sub and die == 20 and bonus:
                hew = True
                bonus = False
            # Heavy Weapon Mastery applies to every hit in the Attack
            # action, not to the Hew bonus attack. Smite once per turn.
            if heavy:
                if j < swings:
                    amount += 3
                    self.count["mastery"] += 1
                if self.pact and not smitten:
                    smitten = True
                    self.pact -= 1
                    self.count["smite"] += 1
                    amount += self.rng.dice(tag + "/smite", 4 * n, 8)
                    self.prone = True
            self.hp -= amount
            if self.hp <= 0:
                return

    def run(self):
        for r in range(1, 11):
            for i in self.initiative:
                if i == 4:
                    self.enemy(r)
                else:
                    self.player(i, r)
                if self.count["pickupWindow"] or self.hp <= 0:
                    break
            if self.count["pickupWindow"] or self.hp <= 0:
                break
        if self.hp <= 0 and (self.ground or not self.able(self.owner)):
            helper = next((j for j in range(4) if self.able(j)), None)
            if helper is not None:
                if self.owner != helper:
                    self.chain.append((6 * r + 6, self.owner, helper))
                self.owner = helper
                self.ground = False
                self.count["relay"] += 1
        return {
            "released": int(self.hp <= 0 and not self.ground and self.able(self.owner)),
            "last": r,
            "mageSpent": 10 - sum(self.mage),
            "light": 0 if self.sub else 6 - self.healing,
            "dead": sum(t.dead for t in self.team),
            "remainingPact": self.pact,
            "owner": self.owner,
            **{
                k: self.count[k]
                for k in (
                    "guard",
                    "newSleeper",
                    "retry",
                    "relay",
                    "pickupWindow",
                    "relayFeet",
                    "dash",
                    "hew",
                    "mastery",
                    "smite",
                    "tried",
                    "woken",
                )
            },
        }


def trial(seed, focus, version, mode, stage):
    require(stage in CASES, "unknown opening")
    stream = Stream(seed)
    own = focus != "Ref"
    spells = 2 if own else 0
    if stage == "flight" and focus == "Fly":
        spells -= 1
    ally = 36 if stage != "alone" else None
    roll = stream.number("save/trunk", 20)
    # The ordinary seat has Wisdom +2. No extra cast or item grant.
    tool = six.Trunk(
        focus if own else "Fly",
        stream.number("inspect", 20) + (-1 if own else 2) >= 14,
        roll,
        spells,
        ally,
        warned=stage == "warn",
        save_bonus=3 if own else 2,
    )
    if stage in ("known", "briefed", "aided"):
        # Only the Wizard investigates before the actual opening.
        tool = six.Trunk(
            tool.focus,
            stream.number("inspect/partner", 20) + 10 >= 14,
            tool.roll,
            spells,
            ally,
            save_bonus=tool.save_bonus,
        )
    x = tool.event()
    picked = x["retrieved"] is not None
    out = Counter(
        n=1,
        retrieved=int(picked),
        turned=int(x["failed"]),
        spent=x["used"],
        other=int(x["by"] == "ally"),
    )
    if picked:
        owner = 2 if x["by"] == "ally" else 0
        # At the rendezvous the Fighter can take the case with one
        # free hand. The party knows its own health, not later saves.
        relay = stage in ("handoff", "briefed", "aided")
        out["planned"] = int(relay)
        trip = Exit(
            seed,
            focus,
            version=version,
            mode=mode,
            owner=1 if relay else owner,
            slots=x["slot"],
            wake=stage in ("help", "aided"),
        )
        result = trip.run()
        out.update({k: v for k, v in result.items() if k != "owner"})
        # An intact instrument, a clear return path and actual acceptance
        # are checked separately. Departure does not pay the contract.
        if result["released"]:
            client = x["retrieved"] + 60 + 6 * (result["last"] + 1) + 3600
            events = (
                [
                    six.give.Transfer(
                        "Golden Axe", TEAM[owner], TEAM[1], x["retrieved"] + 6, True
                    )
                ]
                if relay
                else []
            )
            events.extend(
                six.give.Transfer(
                    "Golden Axe", TEAM[prev], TEAM[nxt], x["retrieved"] + 60 + t, True
                )
                for t, prev, nxt in trip.chain
            )
            require(
                six.give.physical("axe", TEAM[owner], events, intact=True).low == 0,
                "unearned delivery",
            )
            events.append(
                six.give.Transfer(
                    "Golden Axe", TEAM[result["owner"]], "Frody", client, True
                )
            )
            require(
                six.give.physical("axe", TEAM[owner], events, intact=True).low == 1,
                "missing delivery",
            )
            out["conditional"] = 1
    return out


def table():
    output = []
    for stage, version, focus, mode in product(CASES, ("MM", "XMM"), ARMS, grid.MODES):
        aggregate = [Counter() for _ in range(3)]
        for i, seed in enumerate(SEEDS):
            row = trial(seed, focus, version, mode, stage)
            for j in (i // 512, 2):
                aggregate[j].update(row)
        for j, a in enumerate(aggregate):
            require(
                a["released"] == a["conditional"] <= a["retrieved"] <= a["n"]
                and a["conditional"] + a["pickupWindow"] <= a["retrieved"]
                and a["n"] == (1024 if j == 2 else 512),
                "incomplete route",
            )
            output.append(
                dict(
                    stage=stage,
                    version=version,
                    focus=focus,
                    mode=mode,
                    batch=j,
                    **{
                        k: a[k]
                        for k in (
                            "n",
                            "retrieved",
                            "turned",
                            "other",
                            "spent",
                            "planned",
                            "smite",
                            "remainingPact",
                            "newSleeper",
                            "retry",
                            "guard",
                            "relay",
                            "pickupWindow",
                            "relayFeet",
                            "dash",
                            "hew",
                            "mastery",
                            "light",
                            "dead",
                            "mageSpent",
                            "last",
                            "tried",
                            "woken",
                            "conditional",
                        )
                    },
                    unmeasured=a["n"] - a["conditional"] - a["pickupWindow"],
                    rankEligible=False,
                )
            )
    return output


def build(root=None, out=None):
    src = {}
    for name, field, ids in (
        ("feats.json", "feat", (133, 185)),
        ("class/class-warlock.json", "subclassFeature", (80,)),
        ("actions.json", "action", (6, 46)),
        ("bestiary/bestiary-mm.json", "monster", (79,)),
        ("bestiary/bestiary-xmm.json", "monster", (92,)),
        ("class/class-fighter.json", "classFeature", (24, 26, 30)),
        ("class/class-rogue.json", "classFeature", (24, 29, 34)),
        ("optionalfeatures.json", "optionalfeature", (62, 145, 147, 209)),
        (six.SPELL, "spell", (180, 216, 220, 304)),
    ):
        for i in ids:
            addr = "/" + field + "/" + str(i)
            src[name + "#" + addr] = digest(read(name, addr))
    path = "book/book-xphb.json"
    pointer = "/bookData/0/data/1/entries/16/entries/3/entries/9"
    src[path + "#" + pointer] = digest(read(path, pointer))
    shape = grid.choose({m: dict(enumerate(FLOOR)) for m in grid.MODES}, route_check)
    meta = {
        "rankEligible": False,
        "source": src,
        "prior": sha((six.PUBLIC / "evidence.json").read_bytes()),
        "program": sha(Path(__file__).read_bytes()),
        "grid": shape,
        "handoff": sha(Path(six.give.__file__).read_bytes()),
    }
    if root is None:
        prev = json.loads((PUBLIC / "evidence.json").read_bytes())
        path, n, h = prev.pop("table")
        require(
            len(prev.pop("cards")) == 5
            and prev == meta
            and path == "contact.csv"
            and len(CASES) * 48 == n == len(data(PUBLIC / path))
            and sha((PUBLIC / path).read_bytes()) == h,
            "incomplete fourth seat",
        )
        return
    require(
        out is not None
        and not out.exists()
        and not any(v.resolve().is_relative_to(ROOT.resolve()) for v in (root, out)),
        "fresh output",
    )
    meta["cards"] = check_people(root)
    rows = table()
    out.mkdir()
    meta["table"] = save(out, "contact", rows)
    (out / "evidence.json").write_bytes(encode(meta))
    print(shape, meta["table"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
