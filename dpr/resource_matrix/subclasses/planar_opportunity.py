"""Exact capped damage from attacks the deployed creature could focus instead."""
from functools import lru_cache
from math import floor
from ..model import targets


def _add(a,b):
    c=[0.]*(len(a)+len(b)-1)
    for i,p in enumerate(a):
        if p:
            for j,q in enumerate(b):c[i+j]+=p*q
    return c


@lru_cache(None)
def _dice(sides):
    dist=[1.]
    for s in sides:dist=_add(dist,[0.]+[1/s]*s)
    return dist


def _strikes(dice,flat,bonus,n,hp,ac):
    normal=_dice(dice);critical=_dice(dice*2)
    chance=lambda armor:max(.05,min(.95,(21+bonus-armor)/20))
    frac=ac-floor(ac)
    hit=(1-frac)*chance(floor(ac))+frac*chance(floor(ac)+1)
    single=[1-hit]+[0.]*(flat+len(critical)-1)
    for i,p in enumerate(normal):single[flat+i]+=(hit-.05)*p
    for i,p in enumerate(critical):single[flat+i]+=.05*p
    turn=[1.]
    for _ in range(n):turn=_add(turn,single)
    return sum(min(hp,i)*p for i,p in enumerate(turn))


@lru_cache(None)
def unit_opportunity(method,level,lane):
    """HP on one creature from the same group, not the single-target boss CR."""
    if not lane.endswith("aoe"):return None
    if method=="binding":return 0.  # The selective salamander aura costs no action.
    t=targets()[level,lane]
    if method=="ally":
        # Only a Dao (one of the two fixed envoys) spends Multiattack on the
        # bursts. A Deva has no independent group attack and gives up nothing.
        return .5*_strikes((6,6,6,6),6,10,3,t["hp"],t["ac"])
    if method=="gate":
        return _strikes((6,6,8,8,8,8),7,12,3,t["hp"],t["ac"])
    raise ValueError(method)
