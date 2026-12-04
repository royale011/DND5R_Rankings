"""Scoring preferences. Changing these values never changes a character's legal actions."""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field
from math import isclose, isfinite
from pathlib import Path

from .contracts import GROUP_WEIGHTS, TEAMS


def nonnegative(value) -> float:
    if type(value) not in (int,float) or not isfinite(value) or value < 0:
        raise ValueError(f'Expected a nonnegative finite weight, got {value!r}')
    return float(value)


@dataclass(frozen=True)
class Policy:
    groups: dict[str,float] = field(default_factory=dict)
    terms: dict[str,float] = field(default_factory=dict)
    tier_groups: dict[int,dict[str,float]] = field(default_factory=dict)
    tier_terms: dict[int,dict[str,float]] = field(default_factory=dict)
    teams: tuple[float,float] = (.5,.5)

    @classmethod
    def from_dict(cls, obj: dict) -> 'Policy':
        if not isinstance(obj,dict):raise ValueError('A scoring policy must be an object')
        extra=set(obj)-{'groups','terms','tiers','teams'}
        if extra:raise ValueError(('unknown scoring preferences',sorted(extra)))

        def weights(values,allowed=None):
            if not isinstance(values,dict) or any(not isinstance(k,str) or not k for k in values):
                raise ValueError('Weights must map coordinate names to numbers')
            if allowed and (bad:=set(values)-set(allowed)):
                raise ValueError(('unknown coordinate group',sorted(bad)))
            return {k:nonnegative(v) for k,v in values.items()}

        groups=weights(obj.get('groups',{}),GROUP_WEIGHTS)
        terms=weights(obj.get('terms',{}))
        tg,tt={},{}
        for key,config in obj.get('tiers',{}).items():
            stage=int(str(key).removeprefix('T'))
            if stage not in (1,2,3,4) or not isinstance(config,dict) or set(config)-{'groups','terms'}:
                raise ValueError(('invalid tier policy',key))
            if stage in tg:raise ValueError(('duplicate tier',stage))
            tg[stage]=weights(config.get('groups',{}),GROUP_WEIGHTS)
            tt[stage]=weights(config.get('terms',{}))
        mix=weights(obj.get('teams',dict.fromkeys(TEAMS,.5)),TEAMS)
        if set(mix)!=set(TEAMS) or not isclose(sum(mix.values()),1.,abs_tol=1e-12,rel_tol=0):
            raise ValueError('Team shares must cover both observed teams and sum to one')
        return cls(groups,terms,tg,tt,tuple(mix[t] for t in TEAMS))

    @classmethod
    def read(cls, path: Path | None) -> 'Policy':
        return cls.from_dict(json.loads(path.read_text('utf8'))) if path else cls()

    def weights(self, tier: int, layout) -> tuple[float,...]:
        grouped=self.groups | self.tier_groups.get(tier,{})
        individual=self.terms | self.tier_terms.get(tier,{})
        factors={g:w/GROUP_WEIGHTS[g] for g,w in grouped.items() if w!=GROUP_WEIGHTS[g]}
        return tuple(individual.get(k,ordinary*factors[g] if g in factors else ordinary) for k,g,ordinary in layout)

    def key(self) -> str:
        fields={'groups':self.groups,'terms':self.terms,'tier_groups':self.tier_groups,
                'tier_terms':self.tier_terms,'teams':self.teams}
        return hashlib.sha256(json.dumps(fields,sort_keys=True,separators=(',',':')).encode()).hexdigest()
