"""Greater Formula choices are acquired and cast independently of pact slots."""
from functools import cache


ACQUISITION = ((11, 6), (13, 7), (15, 8), (17, 9), (19, 6), (20, 7))
CAREERS = {
    "临床": ("Heal", "Resurrection", "Mind Blank", "Mass Heal", "True Seeing", "Plane Shift"),
    "远征": ("True Seeing", "Plane Shift", "Mind Blank", "Foresight", "Heal", "Etherealness"),
    "压制": ("Chain Lightning", "Forcecage", "Dominate Monster", "True Polymorph", "Disintegrate", "Plane Shift"),
}


@cache
def formula_choices(level, mode):
    spells = CAREERS.get(mode, CAREERS["临床"])
    return {spell: rank for (gate, rank), spell in zip(ACQUISITION, spells, strict=True) if level >= gate}


@cache
def formula_shelf():
    from casting_book import base_subject
    from character_spells import spell_shelf
    base = base_subject("Apothecary")
    return {name: row["level"] for name, row in spell_shelf(base.key, "", False).items()
            if 6 <= row["level"] <= 9}


def formula_profile(level, mode):
    chosen = formula_choices(level, mode)
    shelf = formula_shelf()
    if any(shelf.get(name) != rank for name, rank in chosen.items()):
        raise ValueError(("Greater Formula outside the printed list", chosen))
    return {"chosen": chosen, "shelf": {n: v for n, v in shelf.items() if v in chosen.values()}}
