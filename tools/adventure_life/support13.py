"""Restricted to the two public level-13 assignments. Keep earlier policies replayable."""

from contextlib import ExitStack, contextmanager
from functools import lru_cache
from unittest.mock import patch

import caster13
from strength.adventure import (
    burden_sheets,
    choice_climb,
    fort_aid,
    relay_march,
    roles_loadout,
    timely_aid,
    timely_colossus,
)
from strength.adventure.chain_catalog import read, require
from strength.adventure.validation import digest


@lru_cache(1)
def bind():
    path = "class/class-cleric.json"
    packet = [
        read(path, k)
        for k in (
            "/classFeature/28",
            "/classFeature/29",
            "/subclassFeature/212",
            "/subclassFeature/214",
            "/subclassFeature/215",
        )
    ]
    require(
        [x["name"] for x in packet]
        == [
            "Channel Divinity",
            "Divine Spark",
            "Disciple of Life",
            "Preserve Life",
            "Blessed Healer",
        ]
        and all(
            x["source"] == "XPHB" and x["className"] == "Cleric" and x["level"] <= 13
            for x in packet
        ),
        "changed feature",
    )
    require(all(x["subclassShortName"] == "Life" for x in packet[2:]), "wrong grant")
    for row, tests in zip(
        packet,
        [
            ["one of its expended uses", "Short Rest"],
            [
                "another creature you can see within 30 feet",
                "Wisdom modifier",
                "13 ({@dice 3d8})",
            ],
            ["with a spell slot"],
            ["Bloodied", "within 30 feet", "include you", "half its", "five times"],
            ["other than yourself", "with a spell slot"],
        ],
        strict=True,
    ):
        require(all(tag in str(row["entries"]) for tag in tests), "changed rule")
    caster13.rules()
    fees = [burden_sheets.kit("Cleric", 13, feat_at=i)["items"] for i in (0, 4, 8, 12)]
    require(all(["Amulet", 1, 100] in kit for kit in fees), "no carried symbol")
    return dict(features=[digest(x) for x in packet], equipment=digest(fees))


def cleric(p):
    return p.level("Cleric") == 13 and p.card.training == (("Cleric", 13),)


def enabled(p):
    return cleric(p) and p.awake and p.stock.get("channel", 0) > 0 and p.can_present


def grants(p):
    return p.form == "Life" and cleric(p) and p.card.school == "Life"


def word(p):
    return bool(
        p.bonus
        and not p.rage
        and not p.silenced
        and p.aid.heal is not None
        and (p.stock["slotless"] or "Healing Word" in p.available and p.slot(1))
    )


def initial_shares(people, pool=65):
    """Treat the unconscious first. The other group receives only the unused remainder."""
    require(type(pool) is int and 0 <= pool <= 65, "invalid healing pool")
    result = []
    require(len({q.i for q in people}) == len(people), "duplicate patient")
    for down in (True, False):
        targets = [
            q
            for q in people
            if (q.hp == 0) == down
            and not q.life.dead
            and q.active
            and q.life.maximum // 2 > q.hp
        ]
        for j, q in enumerate(targets):
            n = len(targets) - j
            amount = min(q.life.maximum // 2 - q.hp, (pool + n - 1) // n)
            if amount:
                result.append((q, amount))
                pool -= amount
    return result


def shares(people, pool=65):
    """Keep the first pass, its recipients and order. This is still one action."""
    result = initial_shares(people, pool)
    remaining = pool - sum(n for _, n in result)
    for i, (q, assigned) in enumerate(result):
        if not remaining:
            break
        extra = min(remaining, q.life.maximum // 2 - q.hp - assigned)
        result[i] = (q, assigned + extra)
        remaining -= extra
    return result


def source(g, p, q):
    return q.active and not q.life.dead and (p is q or g.sight(p, q, 30))


def patients(g, p):
    # The tested policy uses only personally observed casualties.
    # The printed domain feature does not itself say "you can see".
    crew = [q for q in g.party if source(g, p, q) and q.hp < q.life.maximum // 2]
    return sorted(
        crew,
        key=lambda q: (
            bool(q.hp),
            not q.life.dying,
            q.i not in getattr(g, "unplayed", ()),
            g.dist(p, q),
            q.i,
        ),
    )


@contextmanager
def support(keep, journal):
    bind()
    old = fort_aid.Aid
    aid0 = old.aid_allies
    one0 = old.aid_one
    lift0 = timely_colossus.Gate.raise_one
    ways = timely_aid.methods
    with caster13.admitted(journal), ExitStack() as stack:
        member = roles_loadout.Member
        init0 = member.__init__
        rest0 = member.after_rest
        heal0 = old.heal

        def init(p, *a, **kw):
            init0(p, *a, **kw)
            if not cleric(p):
                return
            require(
                p.common
                and p.i in range(4)
                and p.name == "Cleric"
                and p.stock["channel"] == (3 if grants(p) else 0),
                "wrong class pool",
            )
            p.stock["channel"] = 3
            p.can_present = True
            keep("grant", p.i, grants(p), p.card.stats[4], 3)

        def rest(p):
            before = p.stock.get("channel")
            rest0(p)
            if cleric(p):
                if not grants(p):
                    p.stock["channel"] = min(3, before + 1)
                require(p.stock["channel"] == min(3, before + 1), "double recovery")
                keep("rest", p.i, before, p.stock["channel"])

        def methods(p, *, current, main, bonus):
            # A nonspell requires no slot and is not disabled by Silence.
            # Keep BA rescue; prefer the channel to a main-action spell if in range.
            options = list(ways(p, current=current, main=main, bonus=bonus))
            for action, feet in options:
                if action in ("word", "hands", "lay"):
                    yield action, feet
            if main and enabled(p):
                yield ("preserve" if grants(p) else "spark"), 30
            for action, feet in options:
                if action not in ("word", "hands", "lay"):
                    yield action, feet

        def heal(g, p, target, amount, kind):
            q = getattr(target, "life", target)
            before = q.hp
            own = p.hp
            heal0(g, p, target, amount, kind)
            if kind in ("touch", "word", "mass", "heal") and grants(p) and not q.dead:
                keep(
                    "spell",
                    p.i,
                    getattr(target, "i", "commander"),
                    kind,
                    amount,
                    before,
                    q.hp,
                    q.maximum,
                    own,
                    p.hp,
                )
            if not before and q.hp:
                keep("rescue", p.i, getattr(target, "i", "commander"), kind, q.hp)

        def spend(g, p, who, tag):
            require(
                p.main and enabled(p) and who and g.owner == p.i, "unavailable action"
            )
            before = p.stock["channel"]
            slots = tuple(p.slots)
            p.main = False
            p.debit("channel")
            costs = []
            for q, amount in who:
                require(source(g, p, q) and amount > 0, "invalid patient")
                hp = q.hp
                g.heal(p, q, amount, tag)
                require(q.hp == min(hp + amount, q.life.maximum), "double bonus")
                if tag == "preserve":
                    require(q.hp <= q.life.maximum // 2, "over half")
                costs.append([q.i, hp, q.hp, q.life.maximum, amount, g.dist(p, q)])
            require(
                not p.main
                and tuple(p.slots) == slots
                and p.stock["channel"] == before - 1,
                "payment",
            )
            keep(tag, p.i, before, p.stock["channel"], costs, slots)
            if tag == "preserve":
                require(grants(p) and sum(q[4] for q in costs) <= 65, "over budget")
                journal(("preserve", p.i, sum(q[4] for q in costs), p.stock["channel"]))
            return True

        def group(g, p, forced=False):
            if not p.main or not grants(p) or not enabled(p):
                return False
            choices = patients(g, p)
            down = sum(not q.hp for q in choices)
            if not down or not forced and down == 1 and word(p):
                return False
            return spend(g, p, shares(choices), "preserve")

        def one(g, p, q, *, commander=False):
            if (
                not commander
                and p.main
                and enabled(p)
                and q is not p
                and not q.hp
                and source(g, p, q)
                and not word(p)
            ):
                if grants(p):
                    return group(g, p, True)
                amount = g.total(f"spark/{p.i}/{q.i}/{g.tick}", 3, 8) + p.card.stats[4]
                return spend(g, p, [(q, amount)], "spark")
            return one0(g, p, q, commander=commander)

        def aid(g, p):
            group(g, p)
            return aid0(g, p)

        def raise_one(g, p):
            if group(g, p):
                g.stats["spentAid"] += 1
                return
            return lift0(g, p)

        def rest_spell(p, q, amount, spell, rank, apply):
            # This callback is reached only from the existing paid-slot branches.
            require(
                rank > 0
                and p.used[-1] == (spell, rank)
                and p.awake
                and not q.life.dead,
                "unfunded treatment",
            )
            hp = q.hp
            self_hp = p.hp
            plus = 2 + rank if grants(p) else 0
            apply(q, max(1, amount + plus))
            if plus and p is not q and q.hp > hp:
                apply(p, plus)
            require(
                q.hp == min(hp + max(1, amount + plus), q.life.maximum), "bad recovery"
            )
            keep(
                "muster",
                p.i,
                q.i,
                spell,
                rank,
                amount,
                hp,
                q.hp,
                q.life.maximum,
                self_hp,
                p.hp,
                plus,
                p.life.maximum,
            )

        def colossus(g, p, q, amount, spell, rank):
            require(
                g.sight(p, q, 5 if spell == "Cure Wounds" else 60),
                "unreachable healing",
            )
            rest_spell(p, q, amount, spell, rank, lambda who, n: who.life.heal(n))

        ordinary = caster13.changed(
            relay_march.Rest.ordinary,
            [
                (
                    "self.heal(wanted, amount + modifier)",
                    "_paid_muster(q,wanted,amount+modifier,name,rank,self.heal)",
                )
            ],
        )
        care = caster13.changed(
            choice_climb.Approach.care_before,
            [
                (
                    'q.life.heal(max(1, self.rng.dice(f"{phase}/care/{i}/{j}", 2 * n, size) + mod))',
                    '_paid_climb(self,p,q,self.rng.dice(f"{phase}/care/{i}/{j}",2*n,size)+mod,s,n)',
                )
            ],
        )
        for obj, name, fn in (
            (member, "__init__", init),
            (member, "after_rest", rest),
            (timely_aid, "methods", methods),
            (timely_colossus, "methods", methods),
            (old, "heal", heal),
            (old, "aid_one", one),
            (old, "aid_allies", aid),
            (timely_colossus.Gate, "raise_one", raise_one),
            (relay_march, "_paid_muster", rest_spell),
            (choice_climb, "_paid_climb", colossus),
            (relay_march.Rest, "ordinary", ordinary),
            (choice_climb.Approach, "care_before", care),
        ):
            stack.enter_context(
                patch.object(obj, name, fn, create=name.startswith("_paid_"))
            )
        yield
