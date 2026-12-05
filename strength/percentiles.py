"""Fixed official within-tier percentiles. Positions are a display of measured scores."""
from __future__ import annotations

from bisect import bisect_left, bisect_right
from collections import Counter
from dataclasses import dataclass
import hashlib
import json
import math
from functools import lru_cache
from statistics import NormalDist

from .storage import PUBLIC

REFERENCE_ID = 'official-subclasses-equal-class-2026-12-05-linear-v3'
REFERENCE_FILE = PUBLIC/'percentiles'/f'{REFERENCE_ID}.json'
REFERENCE_DIGEST = 'aa2c755e74f476bd9dbebe062d40a0c549ea7bbb0efad85f2a46803a061e3c6d'
NORMAL = NormalDist()


@dataclass
class Reference:
    scores: list[float]
    cumulative: list[int]
    mean: float
    sd: float
    highest_is_100: bool = False

    @classmethod
    def make(cls, values, weights, *, highest_is_100=False):
        if values.keys() != weights.keys() or not values:
            raise ValueError('A weight is required for every reference observation')
        mass = Counter()
        for name, x in values.items():
            if not math.isfinite(x) or not isinstance(weights[name], int) or weights[name] <= 0:
                raise ValueError((name, x, weights[name]))
            mass[x] += weights[name]
        xs = sorted(mass)
        cumulative = [0]
        for x in xs:
            cumulative.append(cumulative[-1] + mass[x])
        total = cumulative[-1]
        mean = math.fsum(x * mass[x] for x in xs) / total
        sd = math.sqrt(math.fsum(mass[x] * (x - mean) ** 2 for x in xs) / total)
        return cls(xs, cumulative, mean, sd, highest_is_100)

    def percentile(self, score):
        if not math.isfinite(score):
            raise ValueError('An observed finite score is required')
        if self.highest_is_100 and score >= self.scores[-1]:
            return 100.0
        left, right = bisect_left(self.scores, score), bisect_right(self.scores, score)
        return 50 * (self.cumulative[left] + self.cumulative[right]) / self.cumulative[-1]

    def quantile(self, p):
        pos = bisect_left(self.cumulative, self.cumulative[-1] * p / 100, lo=1)
        return self.scores[pos-1]

    def metrics(self, score):
        z = (score - self.mean) / self.sd if self.sd else None
        return {'score':score, 'P':self.percentile(score), 'z':z,
                'hensachi':None if z is None else 50 + 10*z,
                'normal_P':None if z is None else 100*NORMAL.cdf(z)}


def class_weights(classes):
    counts = Counter(classes.values())
    denom = math.lcm(*counts.values())
    return {k:denom//counts[c] for k,c in classes.items()}


def read_reference(document, tier):
    cases = document['official_subclasses']
    values = {r['identity']:r['scores'][tier-1] for r in cases}
    return Reference.make(values, class_weights({r['identity']:r['class'] for r in cases}),
                          highest_is_100=document.get("endpoint")=="highest-tie-100")


@dataclass
class TierReference:
    official: Reference
    published: Reference

    @classmethod
    def read(cls, document, tier):
        if tier not in (1, 2, 3, 4):
            raise ValueError(f'Unrecognized tier {tier}')
        entries = document['published_score_counts'][str(tier)]
        return cls(read_reference(document, tier),
                   Reference.make({x:x for x,n in entries}, {x:n for x,n in entries},
                                  highest_is_100=document.get("endpoint")=="highest-tie-100"))

    def position(self, score):
        if not math.isfinite(score) or not 0 <= score <= 70:
            raise ValueError('The current scoring edition requires a finite score between 0 and 70')
        lower, upper = self.official.scores[0], self.official.scores[-1]
        return (self.official.percentile(score), self.published.percentile(score), score-min(max(score,lower),upper))


def lookup(document, tier, score):
    scale = TierReference.read(document, tier)
    _, published, distance = scale.position(score)
    return {**scale.official.metrics(score), 'tier':tier, 'release':document['release'], 'reference':document['reference_id'],
            'distance_outside_official':distance, 'all_published_P':published}


def approved():
    document = json.loads(REFERENCE_FILE.read_bytes())
    encoded = json.dumps(document,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf8')
    if (document['reference_id'] != REFERENCE_ID or document['status'] != 'accepted' or
            hashlib.sha256(encoded).hexdigest() != REFERENCE_DIGEST):
        raise ValueError('The installed percentile reference must be the accepted edition')
    return document, {tier: TierReference.read(document,tier) for tier in range(1,5)}


@lru_cache(maxsize=1)
def _official():
    return approved()[1]


def official_position(tier, continuous):
    """Query the frozen per-tier reference before rounding the score."""
    return _official()[tier].position(continuous)[0]


def displayed_position(tier, continuous):
    return f'P{official_position(tier,continuous):.1f}'
