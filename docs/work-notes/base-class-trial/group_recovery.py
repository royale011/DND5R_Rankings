"""Three pairs of wounded crew, with three casting opportunities and finite slots."""
from functools import lru_cache
from fractions import Fraction
from mechanics import dice

SPELLS=(("Mass Healing Word",3,4),("Holy Nova",4,6),("Mass Cure Wounds",5,8))

@lru_cache(None)
def restored(n,sides,flat,gap,maximum):
    if maximum:return Fraction(min(gap,n*sides+flat))
    return sum(p*min(x,gap) for x,p in dice(n,sides,flat))

@lru_cache(None)
def schedule(name,base,sides,slots,access,extra,prime,life,maximum,gap,unicorn,chalice):
    # With an hour separating crews, each cast can touch at most two actual
    # patients. Neither a 30-ft emanation nor an unlimited creature count
    # makes all six present at once.
    values=[]
    def make(rank,paid):
        n=2*(rank-1) if name=="Summer Winds" else rank if name=="Mass Cure Wounds" else rank-1
        flat=(0 if name in ("Holy Nova","Summer Winds") else prime)+(2+rank if life and paid else 0)
        basic=restored(n,sides,flat,gap,maximum)
        if not (unicorn or chalice) or not paid:return [2*basic]*3
        # One form/totem activation serves one crew. One spell grants one
        # Chalice target. The circle grants each actual recipient one pulse.
        if unicorn:
            both=2*restored(n,sides,flat+unicorn,gap,maximum)
        else:
            second=sum(q*restored(n,sides,flat+x,gap,maximum) for x,q in dice(chalice[0],8,chalice[1]))
            both=basic+second
        return [both,2*basic,2*basic]
    if access:
        for rank,qty in enumerate(slots,1):
            if rank>=base:
                for _ in range(min(qty,3)):values.append(make(rank,True))
    for qty,paid in extra:
        for _ in range(qty):values.append(make(base,paid))
    if not values:return Fraction(0)
    # The boost can attach to one of the chosen distinct casts. Other crews
    # overlap no recipient. Empty casts consume nothing.
    values.extend([[Fraction(0)]*3]*2)
    total=max(v[0]+sum(sorted([u[1] for j,u in enumerate(values) if i!=j],reverse=True)[:2])
              for i,v in enumerate(values))
    return total/(6*gap)

def group_option(c,exclude=()):
    p=getattr(c,"spec",None);short=p.short if p and c.lv>=3 else ""
    lv=c.lv;gap=(12,35,55,90)[c.t-1];best=Fraction(0)
    mode=getattr(c,"mode","")
    summer=hasattr(c,"permits_book_spell") and c.permits_book_spell("Summer Winds")
    names=(*SPELLS,("Summer Winds",2,6)) if summer else SPELLS
    for name,base,sides in names:
        if name in exclude:continue
        source=c.base_access(name)
        if name=="Holy Nova" and c.cls=="Cleric" and c.sheet=="侦察卡" and "Banishment" in c.known and lv>=7:source="常备"
        access=bool(source and source not in ("秘奥","子职免槽"))
        slots=list(c.slots)
        extra=[]
        if source in ("秘奥","子职免槽","招牌"):extra.append((1,False))
        if c.intervention and (name!="Summer Winds" or c.access(name,scarce=True,intervention=True,wish=False)):
            extra.append((1,False))
        if c.base_access("Wish") and c.rank==9 and not access:
            # Wish consumes one actual ninth slot; the copied heal is the
            # base-level effect and does not use the Life subclass bonus.
            extra.append((min(1,slots[8]),False));slots[8]=0
        if c.base_access("Wish")=="秘奥":extra.append((1,False))
        if not access and not extra:continue
        unicorn=lv if short=="Shepherd" and "独角兽" in mode else 0
        chalice=(2 if lv>=10 else 1,c.stat("wis")) if short=="Stars" and "圣杯" in mode else ()
        value=schedule(name,base,sides,tuple(slots),access,tuple(extra),c.prime,short=="Life",
                       short=="Life" and lv>=17,gap,unicorn,chalice)
        best=max(best,value)
    return best
