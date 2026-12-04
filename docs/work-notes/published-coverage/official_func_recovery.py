"""Paired incremental recovery in the original six-patient task."""
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from functools import lru_cache
import sys
from official_func_controls import source,CACHE,export
from actor import Subject,available_cards
from gear import PRIMARY,weights
from recon_cards import WINDOWS
from combat import base_recovery
from group_recovery import group_option
from specialty import more
from mechanics import R,Z
from common import tier

def score(lv):
    source.cache_properties_once()
    out=[]
    noncasters={"Barbarian","Fighter","Monk","Rogue"}
    for key in ["Ref",*(s for s in source.SUBJECTS if s not in source.SUPERSEDED)]:
        dif=0.
        if key!="Ref" and lv>=5:
            for w0,c in source.variants_of(key,lv):
                if c.cls in noncasters and not c.rank:continue
                for win in WINDOWS:
                    for stock,w in zip(PRIMARY,weights(tier(lv))):
                        if not w:continue
                        actual=replace(c,window=win,stock=stock)
                        options=available_cards(actual) if isinstance(c,Subject) else [actual]
                        groups=[group_option(card) for card in options]
                        if not max(groups):continue
                        before=[]
                        for card,g in zip(options,groups):
                            value=base_recovery(card)
                            if isinstance(card,Subject):
                                value=more(card,1,(R(Z,""),)*3+(value,))[3]
                            before.append(value.p)
                        dif+=w0*float(w)*(max(max(groups),max(before))-max(before))/4
        out.append((key,lv,tier(lv),float(dif)))
    print("六名伤员 L"+str(lv),flush=True)
    return out

if __name__=="__main__":
    with ProcessPoolExecutor(max_workers=2) as pool:
        rows=[r for part in pool.map(score,range(1,21)) for r in part]
    export("official-recovery.csv.gz",["身份","等级","Tier","占六人缺口的有效恢复比例增量"],rows)
