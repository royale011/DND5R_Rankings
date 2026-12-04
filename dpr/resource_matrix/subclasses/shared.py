"""Spell-list gains, with the same budgets and target geometries as the chassis."""
from functools import lru_cache

from ..spells import spell_routes


@lru_cache(maxsize=384)
def _ordinary(cls, level, lane):
    return {repr(route) for route in spell_routes(cls, level, lane)}


def expanded_spells(cls, level, lane, names, *, casting=None, slot_class=None):
    names = frozenset(names)
    if not names and slot_class is None:
        return []
    ordinary = _ordinary(cls, level, lane)
    expanded = spell_routes(cls, level, lane, extra_spells=names,
                            casting_modifier=casting, slot_class=slot_class)
    return [route for route in expanded if repr(route) not in ordinary]
