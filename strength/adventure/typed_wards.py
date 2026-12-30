"""Keep the physical and necrotic portions distinct through reductions and resistance."""

import sys
from collections import Counter, defaultdict
from contextlib import contextmanager
from unittest.mock import patch

from strength.adventure import ability_window as prior
from strength.adventure.chain_catalog import require

if __package__:
    from . import matched_arms as pair
else:
    import matched_arms as pair

SHEETS = {
    "lament": (
        "Barbarian/Path of Lament/XUA2026VillainousOptions2",
        "Lament",
        ("mourning",),
    ),
    "unlight": (
        "Barbarian/Path of Unlight/XUA2026UnderdarkOptions",
        "Unlight",
        ("radiant",),
    ),
    "glacier": (
        "Barbarian/Path of the Glacier/24GriffonsSaddlebag1",
        "Glacier",
        ("cold",),
    ),
    "infernal": (
        "Barbarian/Path of the Infernal/GriffonsSaddlebag2",
        "Infernal",
        ("fire",),
    ),
    "hound": ("Fighter/Blood Hound/SGEHPP", "Blood Hound", ("poison",)),
    "haze": (
        "Monk/Warrior of the Pestilent Haze/CrookedMoon24",
        "Pestilent Haze",
        ("inoculation",),
    ),
    "oath": (
        "Rogue/Scion of the Three/FRHoF",
        "Scion of the Three",
        ("bane", "bhaal", "myrkul"),
    ),
}
FEATURES = {
    "lament": ((10, "Otherworldly Anguish"),),
    "unlight": ((10, "Harbinger of Unlight"),),
    "glacier": ((3, "Permafrost"),),
    "infernal": ((6, "Infernal Warrior"),),
    "hound": ((3, "Blood Hound Anatomy"),),
    "haze": ((3, "Gift of Pestilence"),),
    "oath": ((3, "Dread Allegiance"),),
}
LIMITS = {
    "off": (),
    "mourning": ("cold", "necrotic"),
    "radiant": ("radiant",),
    "cold": ("cold",),
    "fire": ("fire",),
    "poison": ("poison",),
    "inoculation": ("poison", "necrotic"),
    "bane": ("psychic",),
    "bhaal": ("poison",),
    "myrkul": ("necrotic",),
}
TYPES = ("necrotic", "radiant", "poison", "psychic", "fire", "cold")
CUES = (
    *TYPES,
    "strike",
    "reduced",
    "resisted",
    "raw",
    "removed",
    "asleep",
    "onlyBlade",
    "noRage",
    "deflected",
    "dodge",
    "blast",
    "impact",
)


def legal(tag, p):
    name, short, _ = SHEETS[tag]
    require(
        p.school == short
        and p.training == ((name.split("/")[0], 13),)
        and not p.kit.apply().hand.nine_lives,
        "different class, item or rules",
    )


def remainder(physical, bonus, applied, *, rage, deflect, dodge):
    require(
        sum([rage, deflect, dodge]) <= 1
        and physical >= 0
        and bonus > 0
        and applied >= 0,
        "mixed reductions",
    )
    if dodge:
        # The attack loop halves the total, assigning a spare point to the rider.
        amount = applied - physical // 2
        require(applied == (physical + bonus) // 2, "uncanny dodge changed")
    elif deflect:
        # The existing loop subtracts the flat reduction from the weapon first.
        require(applied < physical + bonus, "missing Deflect Attacks")
        amount = min(bonus, applied)
    else:
        require(
            applied == (physical // 2 if rage else physical) + bonus,
            "unknown reduction",
        )
        amount = bonus
    require(0 <= amount <= min(applied, bonus), "incorrect component")
    return amount


def resist(c, arm, kind, value, rage=False):
    require(type(value) is int and value >= 0, "not integer damage")
    if not value:
        return 0
    c["impact"] += 1
    if kind in TYPES:
        c[kind] += 1
    if kind not in LIMITS[arm]:
        return value
    if arm == "mourning" and not rage:
        c["noRage"] += 1
        return value
    reduced = value // 2
    c.update(resisted=1, raw=value, removed=value - reduced)
    return reduced


@contextmanager
def apply(tag, seat, arm):
    require(arm in ("off", *SHEETS[tag][2]), "unknown resistance")
    trace = defaultdict(list)

    class Rule:
        blade_note = None

        def ledger(self):
            if not hasattr(self, "_wards"):
                self._wards = Counter()
                trace[getattr(self, "area_key", None) or self.site].append(self._wards)
            return self._wards

        def rolls(self):
            legal(tag, self.party[seat].card)
            self.ledger()
            return super().rolls()

        def blade(self, p, q, key):
            if q.i != seat:
                return super().blade(p, q, key)
            prev = self.blade_note
            self.blade_note = [p, q, key, None]
            try:
                result = super().blade(p, q, key)
                require(
                    not result or self.blade_note[3] == "spent", "unaccounted blade"
                )
                return result
            finally:
                self.blade_note = prev

        def on_hit(self, p, q, key, tool, double, dmg, rider):
            result = super().on_hit(p, q, key, tool, double, dmg, rider)
            if self.blade_note and self.blade_note[:3] == [p, q, key]:
                require(
                    not result and rider > 0 and self.blade_note[3] is None,
                    "other rider",
                )
                reaction = q.awake and q.react
                self.blade_note[3] = (
                    dmg,
                    rider,
                    bool(q.rage),
                    bool(reaction and q.level("Monk") >= 3),
                    bool(reaction and q.level("Rogue") >= 5),
                )
            return result

        def damage(self, p, amount, source, kind, **kw):
            blade = self.blade_note
            if (
                p.i == seat
                and blade
                and blade[1] is p
                and source == blade[2]
                and isinstance(blade[3], tuple)
            ):
                c = self.ledger()
                dmg, rider, rage, deflect, dodge = blade[3]
                actual = remainder(
                    dmg, rider, amount, rage=rage, deflect=deflect, dodge=dodge
                )
                require(kind == ("mixed" if rage else "slashing"), "wrong type")
                blade[3] = "spent"
                c.update(
                    strike=1,
                    reduced=int(rider != actual),
                    onlyBlade=int(not actual),
                    deflected=int(deflect),
                    dodge=int(dodge),
                )
                amount = amount - actual + resist(c, arm, "necrotic", actual, rage)
            return super().damage(p, amount, source, kind, **kw)

        def mitigate(self, p, amount, kind, source):
            v = super().mitigate(p, amount, kind, source)
            if p.i == seat and v and kind in TYPES:
                return resist(self.ledger(), arm, kind, v, bool(p.rage))
            return v

    class Outside(Rule, prior.mission.play.talk.Mind):
        area_key = "trail"

    class Inside(Rule, prior.mission.FIRST.Delivery):
        area_key = "station"

    class Fight(Rule, prior.battle.Clash):
        pass

    class Exit(prior.giant.FinalRoom):
        def ledger(self):
            if not hasattr(self, "_wards"):
                self._wards = Counter()
                trace["exit-" + self.condition].append(self._wards)
            return self._wards

        def mitigate(self, p, amount, kind, source):
            v = super().mitigate(p, amount, kind, source)
            if p.i == seat and v and kind in TYPES:
                return resist(self.ledger(), arm, kind, v, bool(p.rage))
            return v

        def deadline(self):
            p = self.party[seat]
            # This cohort has neither a Nine Lives item nor another ward
            # giving temporary HP at this endpoint. Refuse a changed case.
            harm = p.life.harm

            def apply_blast(value, *, critical=False):
                require(
                    not p.stock["nine"] and not getattr(p, "temp", 0) and not critical,
                    "another defense",
                )
                c = self.ledger()
                c.update(blast=1, asleep=int(not p.hp))
                return harm(resist(c, arm, "fire", value))

            with patch.object(p.life, "harm", apply_blast):
                return super().deadline()

    with (
        patch.object(prior.mission.play.talk, "Mind", Outside),
        patch.object(prior.mission.FIRST, "Delivery", Inside),
        patch.object(prior.battle, "Clash", Fight),
        patch.object(prior.giant, "FinalRoom", Exit),
    ):
        yield trace


if __name__ == "__main__":
    pair.main(sys.modules[__name__], sys.argv[1:])
