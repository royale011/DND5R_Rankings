"""Opportunity scenarios, action-window pressure and the active DPR rank scale."""
from dataclasses import dataclass
from functools import lru_cache
from itertools import product
from .model import Access, tier

from .rank_bands import (BAND_STATUS, BANDS, CALIBRATED_PEAKS, DPR_SCALE_VERSION,
                         E_MAX_PERCENT, E_MIN_PERCENT, EX_MIN_SUCCESS_PROBABILITY, LOW_BOUNDS,
                         RANKS, RAW_EX_SCREEN_PERCENT, TIER_BANDS, bands_for, calibrate_tiers, grade)


def fits(req,state):
    return (req.spend<=state.spend and req.build<=state.build and req.gear<=state.gear
            and req.allies<=state.allies and req.special<=state.special)


# Named projections are diagnostic views of the same availability lattice.
VIEWS = {
    "N":Access(), "own":Access(1), "build":Access(1,1),
    "item":Access(1,1,1), "ally":Access(1,1,0,1),
    "A":Access(1,1,1,1), "X0":Access(1,1,2),
    "Xs":Access(1,1,2,0,1), "Xt":Access(1,1,2,2,1),
    "sacrifice":Access(1,1,2,2,2),
}


@lru_cache(None)
def states(level,lane,variant="base"):
    """Explicit opportunity priors, not official drop probabilities.
    No borrowing a teammate's entire turn of damage; one-buff availability
    already represents both having the spell and choosing to commit the slot.
    """
    t=tier(level)-1
    use={"sustained":1/3,"burst":2/3,"aoe":1/2}[lane.split("_")[-1]]
    cross=.15
    gear=(.12,.20,.28,.35)[t]
    extreme=(0,0,.012,.04)[t]
    helper=(.20 if level>=5 else 0)
    both=.05 if level>=9 else 0  # conditional on an extreme-gear environment
    warning=.20
    if variant=="no_build":cross=0
    if variant=="double_build":cross=.30
    if variant=="own_only":
        gear=extreme=helper=both=0
    if variant=="scarce":
        use*=.7;cross*=.5;gear*=.5;extreme*=.25;helper*=.5;both*=.5
    if variant=="rich":
        use=min(1,use*1.35);cross*=1.5;gear=min(.65,gear*1.7)
        extreme=(.002,.006,.04,.10)[t];helper=min(.5,helper*2);both*=2;warning=.4
    result=[]
    for g,pg in enumerate((1-gear,gear-extreme,extreme)):
        if not pg:continue
        p2=both if g==2 else 0
        for (s,ps),(b,pb),(h,ph),(w,pw) in product(
                enumerate((1-use,use)), enumerate((1-cross,cross)),
                enumerate((1-helper,helper-p2,p2)),enumerate((1-warning,warning))):
            if ph*pw:
                result.append((Access(s,b,g,h,w),pg*ps*pb*ph*pw))
    assert abs(sum(p for _,p in result)-1)<1e-9
    return result


@dataclass
class Value:
    route: object
    raw: float
    hp: float
    kill: float
    se: float
    # Far fallback is a fixed basic weapon/at-will choice available to this
    # progression. It gets no hypothetical new feat, item or preparatory spell.
    fallback: object = None
    unit_raw: float = 0.
    unit_hp: float = 0.
    free_hp: float | None = None  # paired same-target HP without the separately paid area action
    free_unit_hp: float = 0.

    def unit_mix(self, distance, raw=False):
        value = self.unit_raw if raw else self.unit_hp
        if self.route.reach>=60 or self.fallback is None:
            return value
        other = self.fallback.unit_raw if raw else self.fallback.unit_hp
        return (1-distance)*value+distance*other

    def score(self,distance=.35):
        if self.route.reach>=60 or self.fallback is None:
            return self.hp
        return (1-distance)*self.hp+distance*self.fallback.hp

    def raw_mix(self,distance=.35):
        if self.route.reach>=60 or self.fallback is None:
            return self.raw
        return (1-distance)*self.raw+distance*self.fallback.raw


def order(v,distance=.35):
    # If effective HP removal ties, prefer simpler availability and then raw DPR.
    req=v.route.access
    return (v.score(distance),-req.special,-req.gear,-req.allies,-req.build,-req.spend,v.raw_mix(distance))
