"""Units and directions at the boundary between causal measurements and scoring preferences."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from math import isfinite


class Layer(str, Enum):
    RULE = 'rule'
    CHOICE = 'choice'
    LOADOUT = 'loadout'
    DERIVED = 'derived'
    STATE = 'state'
    ACTION = 'action'
    OUTCOME = 'outcome'
    SEAT_CONTRAST = 'seat_contrast'
    SCORE = 'score'


GROUP_WEIGHTS = {'days': .50, 'damage': .10, 'field': .22, 'control': .18}
TEAMS = ('mixed', 'bard')
ENVIRONMENTS = ('standard', 'setting')
LEVELS = ((1, 4), (5, 10), (11, 16), (17, 20))


def tier(level: int) -> int:
    if not 1 <= level <= 20:
        raise ValueError(f'Invalid character level {level}')
    return 1 + int(level >= 5) + int(level >= 11) + int(level >= 17)


@dataclass(frozen=True)
class Term:
    """A measured marginal delivery. Costs, attributes and raw damage have different units."""
    term_id: str
    group: str
    raw_seat_pp: float
    default_weight: float

    def __post_init__(self):
        if not self.term_id or self.group not in GROUP_WEIGHTS:
            raise ValueError(('unknown scoring coordinate', self.term_id, self.group))
        if not isfinite(self.raw_seat_pp) or not isfinite(self.default_weight) or self.default_weight < 0:
            raise ValueError(('invalid scoring coordinate', self.term_id))
