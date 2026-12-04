"""Rerun the fixed independent probes on paid culinary careers and one-shot biomantic capsules."""
import argparse
from dataclasses import dataclass,fields
from functools import cached_property
from fractions import Fraction
from pathlib import Path
import gzip
import json
import sys
from unittest.mock import patch
from .core import *
from .heliana import CUISINE,BIOMANCY,TARGETS,culinary_spells,variants,biomancy_spells
from .missiles import MAGE,TARGETS as MISSILE_CASES
from .current_control import file
from .store import FunctionStore
from strength.storage import atomic_bytes


def evaluate(root,key,lv,scc="on",only=False):
    sys.path.insert(0,str(PUB));import legacy_checks as deck
    from parity_probe_cards import install
    from .control_worker import _published
    from characters import PublishedCard,PurchasedPublication
    from actor import survive_hit
    from mechanics import R,adv,check,dice
    from recon_cards import WINDOWS
    install(scc)
    owner=key.removesuffix(LINKED);linked=key!=owner
    target=file(key,lv)
    existing=json.loads(gzip.decompress(target.read_bytes())) if not only and target.is_file() else None
    if not only and existing and "after_special" in existing:return

    class Benefits:
        @property
        def stock_capsule(self):return self.key==BIOMANCY and self.lv>=14 and self.window in WINDOWS[2:]
        @property
        def ac(self):
            initial=super().ac
            if self.key==BIOMANCY:return initial+int(self.lv>=10)
            if self.style not in ("Slow Cooking","Fast Food"):return initial
            return max(initial,14+min(2,self.stat("dex"))+2*(self.style=="Slow Cooking")+sum(k in self.gear for k in ("cloak","ring")))
        @property
        def attacks(self):return max(super().attacks,2 if self.style=="Fast Food" else 1)
        @property
        def speed(self):return super().speed+10*int(self.key==BIOMANCY and self.lv>=6)
        @property
        def known(self):return tuple(dict.fromkeys((*super().known,*self.grants)))
        @property
        def extra(self):
            known,free,expanded,book=super().extra
            return frozenset(set(known)|set(self.grants)),free,expanded,book
        def base_access(self,name,ritual=False):
            return "职业额外常备" if name in self.grants else super().base_access(name,ritual)
        @cached_property
        def rules(self):
            prev={n:list(v) for n,v in super().rules.items()}
            if self.key==BIOMANCY and self.lv>=6:
                prev["saveadv"]=[*prev.get("saveadv",()),("Third Leg","prone/")]
            if self.key==CUISINE and self.window in WINDOWS[2:] and self.lv>=3:
                # The known rescue duty chooses Sweet as the entire batch's
                # single flavour. THP cannot awaken a recipient at zero.
                prev["guard"]=[*prev.get("guard",()),("Petit Fours / Sweet",f"1d{self.bi}+cha")]
            return {k:tuple(v) for k,v in prev.items()}
        def survival_options(self,prepared):
            out=list(super().survival_options(prepared))
            if not prepared:return out
            ac=self.ac+5*bool(self.access("Shield"));hp=(self.hp+3)//4
            if self.style=="Slow Cooking":out.append(R(survive_hit(self.t,ac,hp,((self.prof,Fraction(1)),)),"回合开始的慢食临时生命"))
            if self.key==MAGE and self.lv>=10:out.append(R(survive_hit(self.t,ac+5,hp,((0,Fraction(1)),)),"预警主动作施放飞弹，使用一次环绕防御，命中前至多+5 AC"))
            if self.stock_capsule and self.style=="Swift":
                ac+=2+max(0,self.stat("int")-self.stat("dex"))
                out.append(R(survive_hit(self.t,ac,hp,((0,Fraction(1)),)),"预制敏捷胶囊，在一轮预警中以附赠启动"))
            if self.key==CUISINE and self.window in WINDOWS[2:] and self.lv>=3:
                out.append(R(survive_hit(self.t,ac,hp,dice(1,self.bi,self.stat("cha"))),"休息完成后烹制的单一甜味点心，以预警动作吃下"))
            return out
        def save_options(self,attr,dc,reason,limited_use):
            out=list(super().save_options(attr,dc,reason,limited_use))
            if self.stock_capsule and (self.style=="Swift" and attr=="dex" or self.style=="Brutish" and attr in ("str","con")):
                adjust=max(0,self.stat("int")-self.stat(attr)) if attr in ("str","dex") else 0
                out.append(R(adv(check(dc,self.save_mod(attr)+adjust)),"已储存一枚胶囊，实际一分钟内的合格属性豁免"))
            return out
        def movement_options(self,resource):
            out=list(super().movement_options(resource))
            if self.stock_capsule and self.style=="Swift":out.append((4*self.speed,"附赠启动Swift，额外加速动作用于疾走"))
            return out
        def carry_option(self,distance,remote,liquid,group):
            if self.key==BIOMANCY and self.lv>=10 and not group and not remote and distance<=60 and self.base_access("Fly"):
                return R(1,"飞行术确实只给一名同伴，同时花本人的一次Spell Splitter覆盖自己")
            return super().carry_option(distance,remote,liquid,group)
        def wake_option(self,distance):
            if self.key==BIOMANCY:
                permitted=((5,"Longstrider"),(5,"Spider Climb"),(30,"Haste"),(30,"Water Breathing"),(5,"Stoneskin"),(5,"Darkvision"))
                if any(distance<=reach and self.base_access(n) for reach,n in permitted):
                    return R(1,"该生体法术的实际伤员目标获得两倍环级的生命")
            return super().wake_option(distance)
        def stop_options(self,ground,n,margin,resource,lr,mindproof):
            out=list(super().stop_options(ground,n,margin,resource,lr,mindproof))
            if self.key==MAGE and self.lv>=6 and resource and not lr:
                from mechanics import ENEMY
                extra=1+sum(self.lv>=g for g in (6,10,14));rank=self.rank if self.base_access("Magic Missile") else 1
                bolts=2+rank+extra
                if bolts>=6:out.append(R((1-check(self.dc,ENEMY[self.t-1]))*Fraction(min(n,bolts//6),n),"每名目标至少一弹实际命中、另弃五弹，体质失败则震慑"))
                elif ground and margin<=10 and bolts>=2:
                    out.append(R((1-check(self.dc,ENEMY[self.t-1]))*Fraction(min(n,bolts//2),n),"地面每名留一弹命中、另弃一弹，经力量豁免迫使起身"))
            return out

    @dataclass(frozen=True)
    class Ordinary(Benefits,PublishedCard):
        style:str="";grants:tuple=()
    @dataclass(frozen=True)
    class Purchased(Benefits,PurchasedPublication):
        style:str="";grants:tuple=()
    original=deck.counterfactual
    def convert(k,level,rel):
        for w,c in original(k,level,rel):
            if k!=owner or level<3:yield w,c;continue
            for label,part,extra in variants(k,level):
                grant=culinary_spells(c) if label=="Patissier" else ()
                cls=Purchased if isinstance(c,PurchasedPublication) else Ordinary
                yield w*float(part),cls(**{f.name:getattr(c,f.name) for f in fields(type(c))},style=label,grants=tuple(grant))
    def cooked(axis,fn):
        def expanded(c):
            results=list(fn(c))
            if getattr(c,"key",None)==MAGE and axis==3:
                from mechanics import ENEMY
                extra=1+sum(c.lv>=g for g in (6,10,14))
                rank=c.rank if c.base_access("Magic Missile") else 1
                darts=2+rank+extra;mod=max(1,c.stat("int")) if c.lv>=14 else 0
                # One jointly damaging spell, not one concentration check for
                # every dart. The named severe case does not invent prior damage.
                value=sum(1-check(min(30,max(10,(darts*(die+1+mod))//2)),ENEMY[c.t-1]) for die in range(1,5))/4
                if value>results[3].p:results[3]=R(value,"可用的飞弹施法与逐枚附伤，对同一次合计伤害检验专注")
            return results
        return expanded
    replacement=[cooked(i,fn) for i,fn in enumerate(deck.PANEL)]
    if only:
        from .heliana_special import measure as feedback
        with patch.object(deck,"counterfactual",convert),patch.object(deck,"PANEL",replacement):panel,transport=_published(owner,lv,linked,())
        return {"panel":panel,"transport":transport,"special":feedback(convert,owner,lv,True,linked)}
    if existing:
        before,t0,after,t1=(existing[k] for k in ("before","transport_before","after","transport_after"))
    else:
        before,t0=_published(owner,lv,linked,())
        with patch.object(deck,"counterfactual",convert),patch.object(deck,"PANEL",replacement):after,t1=_published(owner,lv,linked,())
    from .heliana_special import measure as special
    prev=special(original,owner,lv,False,linked);curr=special(convert,owner,lv,True,linked)
    with FunctionStore(root) as store:
        _,_,ref=store._data(1,key,lv,"standard",0)
        errors=[(i,j,b-ref["panel"][i][j]) for i,arr in enumerate(before) for j,b in enumerate(arr) if abs(b-ref["panel"][i][j])>2e-8]
        errors.extend(("transport",i,b-ref["civil"][2+i]) for i,b in enumerate(t0) if abs(b-ref["civil"][2+i])>2e-8)
        def leaves(v):
            if isinstance(v,(list,tuple)):
                for x in v:yield from leaves(x)
            else:yield v
        reused={}
        if prev["ward_input_sha256"]==curr["ward_input_sha256"]:
            reused["ward"]=prev["ward_input_sha256"];prev["ward"]=ref["ward"];curr["ward"]=ref["ward"]
        for k in ("ward","alarm","joint","seal"):
            base=ref["civil"][:2] if k=="seal" else ref[k]
            errors.extend((k,i,x-y) for i,(x,y) in enumerate(zip(leaves(prev[k]),leaves(base),strict=True)) if abs(x-y)>2e-8)
    if errors:raise ValueError(("same-source Heliana controls did not reproduce",key,lv,errors))
    payload={"identity":key,"level":lv,"before":before,"after":after,"transport_before":t0,"transport_after":t1,"mismatch":errors,
             "before_special":prev,"after_special":curr,"identical_ward_inputs":reused}
    target.parent.mkdir(parents=True,exist_ok=True);atomic_bytes(target,gzip.compress(packed(payload).encode(),mtime=0))
    print(key,lv,flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",type=Path);p.add_argument("--keys",nargs="+",default=[*TARGETS,*MISSILE_CASES])
    p.add_argument("--levels",nargs="+",type=int,default=list(range(3,21)));p.add_argument("--panel",choices=("on","off"))
    a=p.parse_args()
    for lv in a.levels:
        for k in a.keys:
            if a.panel:print(packed(evaluate(a.stage,k,lv,a.panel,True)))
            else:evaluate(a.stage,k,lv)
