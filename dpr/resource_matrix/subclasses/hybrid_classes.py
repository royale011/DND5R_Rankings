"""Published subclass source audit and damage routes for four spellcasting chassis."""
from . import hybrid_artificer, hybrid_paladin, hybrid_sorcerer, hybrid_warlock
from .hybrid_common import extra_spells


FAMILIES = {
    "Artificer": (hybrid_artificer.artificer, hybrid_artificer.AUDITS),
    "Paladin": (hybrid_paladin.paladin, hybrid_paladin.AUDITS),
    "Sorcerer": (hybrid_sorcerer.sorcerer, hybrid_sorcerer.AUDITS),
    "Warlock": (hybrid_warlock.warlock, hybrid_warlock.AUDITS),
}


def audit(spec):
    key = "Ebon Blade" if spec.name == "Oath of the Ebon Blade" else spec.short
    return FAMILIES[spec.cls][1][key]


def routes(spec, level, lane, base):
    if level < 3 and spec.name != "Oath of the Ebon Blade":
        return base
    extras = extra_spells(spec, level, lane)
    return FAMILIES[spec.cls][0](spec, level, lane, base + extras)
