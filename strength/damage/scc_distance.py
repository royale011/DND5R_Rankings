"""Reprice the SCC reaction's actual reach; never shorten the originating damaging spell."""
from contextlib import contextmanager
from unittest.mock import patch

@contextmanager
def reaction_range(foot_limit):
    if foot_limit is None or foot_limit==60:
        yield
        return
    if not isinstance(foot_limit,(int,float)) or foot_limit<0:raise ValueError("SCC range needs nonnegative feet")
    import official_damage_barbs_actions as rules
    from dpr.resource_matrix import engine
    original=rules.annotate;extend=engine.extend;prices=engine.alternatives
    pools={}
    def annotate(cls,lv,lane,source,*args,**kwargs):
        value=original(cls,lv,lane,source,*args,**kwargs)
        if value is None:return None
        distance=min(foot_limit,source.reach)
        if distance<(5 if lane.startswith("close") else 20):return None
        if lane.startswith("ranged") and distance<60<=source.reach:
            name=value.name+"／投射距离"
            near=value.variant(name=name+"［近投］",reach=distance)
            # At sixty feet the original damaging spell remains legal. The
            # reaction was never spent; it cannot force a weapon fallback.
            far=source.variant(name=name+"［长投］",access=value.access,deploy=value.deploy,conditions=value.conditions,
                               loadout=value.loadout,reach=source.reach,ledger=source.ledger+" 反应射程不足，按原法术的成功/失败处理。")
            pools[near.name,near.access,near.deploy,near.loadout]=far
            return near
        return value.variant(reach=distance)
    def with_fallback(rows):
        result=[]
        for r in rows:
            result.append(r)
            far=pools.get((r.name,r.access,r.deploy,r.loadout))
            if far:result.append(far)
        return result
    def new_extend(*args,**kw):return with_fallback(extend(*args,**kw))
    def new_prices(*args,**kw):
        all=[]
        for r,label in prices(*args,**kw):all.extend((z,label) for z in with_fallback([r]))
        return all
    with patch.object(rules,"annotate",annotate),patch.object(engine,"extend",new_extend),patch.object(engine,"alternatives",new_prices):
        yield
