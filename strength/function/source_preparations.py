"""Preserve the project's ordered one-slot exchange when a newly authorised spell is purchased."""
from functools import cache
from .harvest_patch import HARVEST,WIND

@cache
def harvest_spending(level):
    from strength.resources.cold_cards import modules
    ss,exp,prep,_,annotate,normalize,*_=modules()
    from character_spells import loadout
    from casting_book import branches
    menu={}
    for _,c in exp.cards(HARVEST,level,False):
        raw=normalize(annotate(prep.raw_profile(c),0),'on')
        if WIND not in raw['releasable'] or raw.get('barbsSource'):continue
        branch=branches(c.source)[c.branch]
        reserved=loadout(c.key,level,c.mode,c.variant,branch,c.prime,c.related,c.invest,(WIND,))[0]
        original=set(raw['releasable']);lost=set(reserved)-original
        # An independently granted, already known spell is never the displaced
        # ordinary slot. Compare the actual chosen list, not the entire book.
        discarded=set(reserved)-set(c.known)
        if len(discarded)!=1:raise ValueError(('ambiguous single-slot donor',level,c.variant,reserved,c.known))
        donor,=discarded
        old_order=[n for n in reserved if n in (original-{WIND})|{donor}]
        if set(old_order)!=(original-{WIND})|{donor}:raise ValueError(('ordinary grant was treated as a paid choice',level,c.variant,old_order,raw['releasable']))
        k=tuple(sorted(original));planned=donor,tuple(old_order)
        if menu.setdefault(k,planned)!=planned:raise ValueError(('same spell set but different precommitted preparation order',level,k))
    return menu

def adjust_harvest(raw):
    if WIND not in raw.get('releasable',()):return raw
    pub=raw['publication'];out={**raw,'publication':{**pub,'namedGrants':sorted(set(pub.get('namedGrants',()))|{WIND})}}
    if raw.get('barbsSource'):return out
    donor,prior=harvest_spending(raw['level'])[tuple(sorted(raw['releasable']))]
    new=set(raw['known']);previous=sorted((new-{WIND})|{donor})
    out['known']=list(dict.fromkeys([WIND if n==donor else n for n in previous]+([donor] if donor in new else [])))
    out['releasable']=[WIND if n==donor else n for n in prior]
    return out
