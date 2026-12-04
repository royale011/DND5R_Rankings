"""Reproduce the published creature and acquisition examples in the work note."""
from ..engine import node
from ..model import attack, dice, primary, proficiency, targets
from .planar import METHODS, planar_actor_turn, planar_weights


def spirit_turn(name,spell_rank,caster_level):
    """Already-present, eligible explicit creature summons, not intangible spell areas."""
    bonus=primary(caster_level)+proficiency(caster_level)
    count=spell_rank//2
    if name=="Battle Familiar":
        sides,nd,flat=8,1,3
    elif name=="Celestial Spirit":
        sides,nd,flat=6,2,2  # Avenger's 600-foot bow
    elif name=="Elemental Spirit":
        sides,nd,flat=10,1,4
    else:raise ValueError(name)
    return [attack(dice(nd,sides),flat+spell_rank,bonus,count=count,pet=True,deployedActor=True)]


def witness(level,lane,trials=32768,seed=118021):
    t=targets()[level,lane]
    witnesses=(("binding","Cleric","Salamander"),("binding","Warlock","Felguard"),
               ("ally","Cleric","Deva"),("ally","Cleric","Dao"),("ally","Cleric","Barbed Devil"),
               ("gate","Cleric","Planetar"))
    jobs=[];labels=[]
    for method,cls,name in witnesses:
        seq=planar_actor_turn(method,cls,lane,species=name)
        if not seq:continue
        jobs.append(dict(target=t,turns=[seq]*(3 if lane.endswith("sustained") else 1),salt=175+level))
        labels.append(name)
    if lane.endswith("sustained"):
        for name,rank in (("Battle Familiar",4),("Celestial Spirit",5),("Elemental Spirit",4)):
            jobs.append(dict(target=t,turns=[spirit_turn(name,rank,level)]*3,salt=175+level))
            labels.append(name)
    values=node(jobs,trials,seed)
    return {name:(v[0],v[1],100*v[1]/(t["hp"]*t["count"])) for name,v in zip(labels,values)}


if __name__=="__main__":
    for lv in (9,10,11,17,20):
        print("Cleric",lv,{v:planar_weights("Cleric",lv,None,v) for v in ("scarce","base","rich","extreme")})
    for lv in (10,11,17,20):
        for lane in ("close_sustained","ranged_sustained","ranged_aoe"):
            print(lv,lane,witness(lv,lane))
