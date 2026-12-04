"""Finite roll budget for up to three independent documents checked during one day."""
from fractions import Fraction
from functools import lru_cache
from itertools import product


@lru_cache(maxsize=12000)
def rescued_checks(dc, modifier, floor, count, sides, charges, opportunities=3, lock_after_miss=False):
    """Choose whether to pay after seeing a failure. An irrecoverable miss need not be attempted.

    A die that fails to change the result is refunded. Swagger Streak additionally
    closes until a rest. The same finite balance is carried into each subsequent document.
    """
    extra = [sum(roll) for roll in product(range(1, sides + 1), repeat=count)]

    @lru_cache(None)
    def future(left, stock, open_pool):
        if not left:
            return Fraction()
        later = future(left - 1, stock, open_pool)
        after_success = future(left - 1, stock - 1, True) if open_pool and stock else 0
        after_miss = future(left - 1, stock, not lock_after_miss) if open_pool and stock else 0
        total = Fraction()
        for face in range(1, 21):
            result = max(face, floor) + modifier
            if result >= dc:
                total += 1 + later
            elif open_pool and stock:
                rescued = Fraction(sum(result + x >= dc for x in extra), len(extra))
                total += max(later, rescued * (1 + after_success) + (1 - rescued) * after_miss)
            else:
                total += later
        return total / 20

    return future(opportunities, min(charges, opportunities), True) / opportunities


def document_options(card, dc, floor):
    options = []
    if card.cls == "Fighter" and card.lv >= 2:
        charges = 2 + int(card.lv >= 4) + int(card.lv >= 10)
        options.append((1, 10, charges, False, "战术思维"))
    if getattr(card, "core", True) is False:
        from parity_profiles import profile
        from body_pools import class_pack
        build = profile(card)
        if "Observant Mind" in build.get("disciplines", ()):
            charges, sides = class_pack(card)["energy"]
            options.append((1, sides, charges, False, "Observant Mind"))
            from parity_joint_skills import advantage_sources,documents
            from task_permissions import has_cantrip
            for spell,uses,free_concentration in advantage_sources(card,True,documents=True):
                chance=documents(dc,card.mod("Investigation","int"),floor,sides,charges,uses,
                                 has_cantrip(card,"Guidance"),free_concentration)
                yield chance,f"{spell}（{uses}/3）＋Observant Mind"
        # Swagger Streak applies only to STR/DEX/CON/CHA checks. These
        # particular documents specify Intelligence (Investigation).
    for count, sides, charges, locked, name in options:
        yield rescued_checks(dc, card.mod("Investigation", "int"), floor, count, sides, charges,
                             lock_after_miss=locked), name
