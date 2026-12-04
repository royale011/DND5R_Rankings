"""Fund the pack's feats at level four and use compatible weapons, shields and Presence abilities."""
from dataclasses import dataclass,fields
from functools import cache
from characters import PublishedCard, cards, raw_table, body
from warlord_pack import BOOK,ability,score_array,investments,weapon_setups


@dataclass(frozen=True)
class PackCard(PublishedCard):
    source_feat:str=""
    kit:str="ranged"

    @property
    def presence(self):
        return self.source.obj.get("shortName","") if not self.source.base else ""

    def stat(self,key):
        return (score_array(self.presence,self.lv,self.source_feat)[body.ATTR.index(key)]-10)//2

    @property
    def prime(self):
        return self.stat(ability(self.presence))

    @property
    def ac(self):
        value=super().ac
        if self.lv>=3 and self.presence=="Noble" and self.kit!="shield":
            value+=min(2,self.stat("cha"))
        if self.kit=="shield":value+=2
        if self.lv>=3 and self.presence=="Paragon" and self.kit=="ranged":value+=1
        return value

    @property
    def pack_data(self):
        return {"feat":self.source_feat,"kit":self.kit,"presence":self.presence,
                "style":"Dueling" if self.lv>=3 and self.presence=="Paragon" and self.kit=="shield" else
                        "Defense" if self.lv>=3 and self.presence=="Paragon" else ""}

    def ordinary_strike(self,near):
        from mechanics import compress,dice,hit
        w=weapons(self)[int(near)];reach=5 if near else 60
        if reach>w.get("longRange",w["range"]):return ((0,1),),1,w["name"]
        h,k=hit(self,w["hit"],-int(reach>w["range"]));n=w["dice"];die=w["die"];flat=w["flat"]
        return (compress([(0,1-h)]+[(d,p*(h-k)) for d,p in dice(n,die,flat)]+[(d,p*k) for d,p in dice(2*n,die,flat)]),
                self.attacks,w["name"])


def weapons(card):
    from characters import weapon_sheet
    ranged,near=(dict(weapon_sheet(card,k)) for k in (False,True))
    # The four broad martial trainings and Noble's named rapier proficiency
    # all enter at the adapted first subclass feature, level 3.
    trained=card.lv>=3 and card.presence in ("Chieftain","Commander","Noble","Packleader","Paragon")
    near.update(name="Rapier" if trained else "Dagger",die=8 if trained else 4)
    if card.kit=="shield":
        ranged.update(name="Dagger",hit=card.prof+card.stat("dex"),dice=1,die=4,flat=card.stat("dex"),
                      range=20,longRange=60,thrown=True,type="piercing",edge=0,mastery="")
    else:ranged.update(range=80,longRange=320)
    if card.pack_data["style"]=="Dueling":
        near["flat"]+=2
        if ranged.get("thrown"):ranged["flat"]+=2
    return [ranged,near]


@cache
def choices(key,level,related=False):
    result=[]
    for part,card in cards(key,level,related):
        if card.source.book!=BOOK:raise ValueError(("wrong supplement for this character",key))
        base={f.name:getattr(card,f.name) for f in fields(PublishedCard)}
        presence=card.source.obj.get("shortName","") if not card.source.base else ""
        for feat,w in investments(BOOK,level):
            for kit,s in weapon_setups(presence,level):
                result.append((part*w*s,PackCard(**base,source_feat=feat,kit=kit)))
    if abs(sum(w for w,_ in result)-1)>1e-10:raise ValueError(("invalid Warlord career distribution",key,level))
    return tuple(result)
