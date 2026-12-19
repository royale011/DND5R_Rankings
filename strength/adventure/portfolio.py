"""Average completed paths, independently of the number of nested variants."""
from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from math import fsum, isfinite


@dataclass(frozen=True)
class Finish:
    style: str
    path: str
    condition: str
    value: float


def _shares(names, proposed):
    if not names:
        raise ValueError('no measured routes')
    if proposed is None:
        return {k:1/len(names) for k in names}
    if (set(proposed)!=set(names) or not all(isfinite(w) and w>0 for w in proposed.values())
            or abs(fsum(proposed.values())-1)>1e-9):
        raise ValueError('missing, nonpositive or unnormalized shares')
    return proposed


def score(rows, *, style_shares=None, within=None):
    """One environment and one stage at a time. Path identifies a frozen 1–20 history.

    Default shares are a sensitivity convention, never inferred player frequencies.
    A duplicate record cannot become another vote. Conditional scenarios, e.g.
    loot, different parties and information, must be settled separately.
    """
    bucket=defaultdict(dict)
    inputs=set()
    paths={}
    for r in rows:
        if not r.style or not r.path or not r.condition or not isfinite(r.value):
            raise ValueError('incomplete path')
        inputs.add(r.condition)
        if r.path in paths and paths[r.path]!=r:
            raise ValueError('the same choices cannot earn two different results or imply two styles')
        paths[r.path]=r
        bucket[r.style][r.path]=r.value
    if len(inputs)!=1 or within is not None and set(within)!=set(bucket):
        raise ValueError('one complete, matched condition required')
    outer=_shares(bucket,style_shares)
    means={}
    for style,cards in sorted(bucket.items()):
        share=_shares(cards,None if within is None else within[style])
        means[style]=fsum(cards[k]*share[k] for k in sorted(cards))
    return fsum(outer[k]*v for k,v in means.items()),means


def paired(rows, names):
    """No replacement of a missing path by the best one at a particular level."""
    data=defaultdict(dict)
    for name,level,value in rows:
        if name not in names or level in data[name] or not isfinite(value):
            raise ValueError('foreign, duplicated or non-numeric endpoint')
        data[name][level]=value
    if set(data)!=set(names) or any(set(v)!=set(range(1,21)) for v in data.values()):
        raise ValueError('unconfirmed growth at one or more levels')
    return {k:tuple(c[l] for l in range(1,21)) for k,c in sorted(data.items())}
