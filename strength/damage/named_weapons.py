"""Actual weapons, multiclass slot stocks, and legal actions of a named character."""
from __future__ import annotations
from dataclasses import dataclass,replace
from functools import cached_property
from types import SimpleNamespace
from .store import legacy_imports
from .named_cards import game_spells

WEAPONS={"Dagger":(1,4,"dex",20,60,"nick"),"Dart":(1,4,"dex",20,60,"vex"),"Javelin":(1,6,"str",30,120,"slow"),
         "Shortsword":(1,6,"dex",5,5,"vex"),"Rapier":(1,8,"dex",5,5,"vex"),"Longsword":(1,8,"str",5,5,"sap"),
         "Greatsword":(2,6,"str",5,5,"graze"),"Quarterstaff":(1,6,"str",5,5,"topple"),"Whip":(1,4,"dex",10,10,"slow"),
         "Pistol":(1,10,"dex",30,90,"vex"),"Light Crossbow":(1,8,"dex",80,320,"slow"),"Hand Crossbow":(1,6,"dex",30,120,"vex"),
         "Shortbow":(1,6,"dex",80,320,"vex"),"Longbow":(1,8,"dex",150,600,"slow")}

@dataclass(frozen=True)
class NamedSheet:
    raw:dict
    role:str=""
    snapshot:tuple|None=None
    career:str="source-manuscript"
    @property
    def cls(self):return "NamedManuscript"
    @property
    def lv(self):return self.raw["level"]
    @property
    def key(self):return self.raw["id"]
    @property
    def slug(self):return self.key.split("：",1)[-1]
    @property
    def pb(self):return self.raw["proficiency"]
    @property
    def mod(self):
        v=self.raw["spellcasting"]
        if self.role=="Magic Initiate (Druid)":return self.stat("wis")
        if self.role=="Magic Initiate (Wizard)":return self.stat("cha")
        if self.role=="Mark of Finding":return self.stat("int")
        if self.role and self.role in v:return v[self.role]["mod"]
        return max((x["mod"] for x in v.values()),default=max(self.raw["modifiers"]["str"],self.raw["modifiers"]["dex"]))
    @property
    def dc(self):return 8+self.pb+self.mod
    def stat(self,name):return self.raw["modifiers"][name]
    @property
    def subject(self):return SimpleNamespace(cls=self.cls,book="fixed manuscript",base=False,name=self.slug)
    @property
    def person(self):return SimpleNamespace(cls=self.cls,mode="printed build",variant=self.raw["variant"],attacks=self.raw["action_economy"]["weapon_attacks_per_Attack"])
    @property
    def arm(self):return "printed"
    @property
    def data(self):return self.raw["resource_pools"]
    @cached_property
    def spells(self):return {n:q[0] for n,q in game_spells().items()}
    @property
    def known(self):
        s=self.raw["spells"]
        if self.role in s["limited_uses"]:return set(s["limited_uses"][self.role])
        if self.role=="Mark of Finding":return set(s["limited_uses"].get("Finder's Magic",[]))|set(s["always_prepared"].get("mark",[]))
        groups=self.raw["levels"] if not self.role else (self.role,)
        names={n for name in groups for k in ("prepared","always_prepared") for n in s[k].get(name,())}|set(self.formulas)
        if not self.role:
            names.update(n for ls in s["limited_uses"].values() for n in ls);names.update(s["always_prepared"].get("mark",[]))
        return names
    @property
    def formulas(self):
        return {name:int(rank) for rank,name in self.raw["spells"]["arcanum"].items()} if not self.role or self.role=="Warlock" else {}
    @property
    def cantrips(self):return {n for n in self.known if self.spells.get(n,{}).get("level")==0}
    @property
    def pool(self):
        if self.snapshot is not None:return self.snapshot
        raw=self.raw;std=[r for r,count in enumerate(raw["spell_slots"],1) for _ in range(count)]
        pact=[raw["pact_slots"]["rank"]]*raw["pact_slots"]["count"]
        return tuple(sorted(std+pact,reverse=True))
    def budget(self,repeat):
        pool=list(self.pool[1::2] if repeat else self.pool)
        if self.role=="Mark of Finding" and self.raw["resource_pools"].get("dragonmark_slot"):
            mark=self.raw["resource_pools"]["dragonmark_slot"]
            if not repeat:pool.append(mark["rank"])
        return tuple(sorted(pool,reverse=True))
    def has(self,name):return name in self.raw["action_economy"]["invocations"] or any(x["name"]==name for x in self.raw["features"])
    @property
    def slot_counts(self):return self.raw["spell_slots"]
    @property
    def effects(self):return ()
    @cached_property
    def printed_weapons(self):
        return {near:self.weapon(near) for near in (True,False)}
    def weapon(self,near):
        raw=self.raw;name=raw["weapons"]["near" if near else "far"];n,face,stat,rng,long,g=WEAPONS[name]
        if near:rng=long=10 if name=="Whip" else 5
        ability=stat;bonus=0;levels=raw["levels"]
        if near and self.has("Pact of the Blade"):ability="cha"
        if near and name in ("Dagger","Shortsword","Rapier") and raw["modifiers"]["str"]>raw["modifiers"]["dex"] and ability!="cha":ability="str"
        magic=(not near and raw["action_economy"].get("repeating_shot",{}).get("available",False))
        if magic:
            bonus=1
            if raw["subclasses"].get("Artificer")=="Battle Smith":ability="int"
        trained=True
        if name=="Pistol" and levels.get("Bard",0)<3 and not levels.get("Fighter"):trained=False
        mod=self.stat(ability)
        archery=(self.slug in ("魔法装备武器平台","远程武器专家") and levels.get("Fighter",0)>=1 and not near)
        mastered=(bool(levels.get("Fighter") or levels.get("Paladin") or levels.get("Ranger") or levels.get("Rogue")) and
                  (name not in ("Light Crossbow","Hand Crossbow","Pistol") or self.slug=="魔法装备武器平台" and levels.get("Fighter",0)>=1))
        if not mastered:g=""
        martial=raw["resource_pools"].get("martial_arts")
        if martial and self.slug=="高速多段攻击猎手" and name in ("Shortsword","Dagger","Dart"):face=max(face,martial["die"])
        return dict(name=name,dice=n,die=face,flat=mod+bonus,hit=(self.pb if trained else 0)+mod+bonus+2*bool(archery),
                    range=rng,longRange=long,weaponAbility=ability,mastery=g.title(),edge=0,crit=20,
                    thrown=not near and name in ("Dagger","Javelin","Dart"),magic=magic,
                    requires_loading=not magic and name in ("Pistol","Light Crossbow","Hand Crossbow"))

def event(sheet,near,*,weapon=None):
    from dpr.resource_matrix.model import attack,dice
    w=sheet.printed_weapons[near] if weapon is None else weapon
    action=attack(dice(w["dice"],w["die"]),w["flat"],w["hit"],weapon="main",weaponObject="main",
                  weaponType=w["name"].casefold(),weaponAbilityMod=sheet.stat(w["weaponAbility"]),attackAbility=w["weaponAbility"],
                  usesAbilityDamage=True,actionEconomy="attack",weaponSheet=sheet.slug)
    if w["mastery"].casefold()=="vex":action["mastery"]="vex"
    if w["mastery"].casefold()=="graze":action["graze"]=max(0,sheet.stat(w["weaponAbility"]))
    if sheet.has("Great Weapon Master") and w["name"] in ("Greatsword","Longbow"):
        action["flat"]+=sheet.pb
    return action

def native_weapon(sheet,lane):
    from dpr.resource_matrix.model import Access,Route,attack,dice
    from extension_damage_weapons import rider
    s=sheet.raw;near=lane.startswith("close");sus=lane.endswith("sustained");area=lane.endswith("aoe")
    lv=sheet.lv;classes=s["levels"];rounds=3 if sus else 1
    w=sheet.printed_weapons[near];reach=w["range"];attack_count=s["action_economy"]["weapon_attacks_per_Attack"]
    if w["requires_loading"]:attack_count=1
    source=event(sheet,near);out=[]
    rogue=classes.get("Rogue",0)
    if rogue and (w["weaponAbility"]=="dex" or w["name"] in ("Dagger","Rapier","Shortsword","Shortbow")):
        source=dict(source,first=dice((rogue+1)//2,6),sneakAdv=True)
    hero_boon=sheet.has("Boon of Combat Prowess")
    def add(label,turns,*,req=Access(),conc=False,distance=reach,kit="单手盾" if near else "弓",ledger="",cost=1.):
        if not any(turns):return
        if lane.startswith("ranged") and distance<=15:return
        out.append(Route(label,turns,req,distance,ledger or "原稿固定武器、实际命中与发生在本人的一次攻击动作。",kit,
                         boon=hero_boon,conc=conc,occupied=cost))
    stances=(False,True) if rogue>=3 else (False,)
    if not area:
        for steady in stances:
            for surge in (False,True) if classes.get("Fighter",0)>=2 else (False,):
                for mark in (False,True) if ("Hunter's Mark" in sheet.known or "Hex" in sheet.known) and sheet.pool else (False,):
                    if steady and mark:continue
                    tr=[]
                    for i in range(rounds):
                        b=dict(source,count=attack_count*(1+int(i==0 and surge)),edge=steady)
                        if mark:b["dice"]=b["dice"]+dice(1,6)
                        if s["subclasses"].get("Ranger")=="Hunter":
                            b=rider(b,"Colossus Slayer",dice(1,8),wounded=True)
                        if sheet.has("Lifedrinker") and near:b=rider(b,"Lifedrinker",dice(1,6))
                        row=[b]
                        if s["subclasses"].get("Artificer")=="Battle Smith" and not steady and (not mark or i):
                            pet=attack(dice(1,8),2+sheet.stat("int"),s["spellcasting"]["Artificer"]["attack"],deployedActor=True,pet=True,
                                       classCompanion=True,ownTurn=True,actionEconomy="owner bonus to command")
                            row.append(pet)
                        tr.append(row)
                    label=w["name"]+("／Steady Aim" if steady else "")+("／Action Surge" if surge else "")+("／marked" if mark else "")
                    if not near and reach<60<=w["longRange"]:
                        add(label+"［近投］",tr,req=Access(int(surge)),conc=mark)
                        long=[[dict(e,disadv=True) if not e.get("pet") and not sheet.has("Sharpshooter") else e for e in row] for row in tr]
                        add(label+"［长投］",long,req=Access(int(surge)),conc=mark,distance=60)
                    else:add(label,tr,req=Access(int(surge)),conc=mark)
                    bm=s["resource_pools"].get("superiority")
                    if bm:
                        for paid in (False,True):
                            charges=bm["short"] if paid else max(1,bm["short"]//2)
                            rr=[[rider(e,"Superiority die",dice(1,bm["die"]),eachHit=True,charges=charges)
                                 if e.get("weapon") else e for e in t] for t in tr]
                            add(label+"／付费战技",rr,req=Access(int(paid or surge)),conc=mark)
                            prec=[[dict(e,boostMissDie=bm["die"],boostMissUses=charges,boostMissPayOnMiss=True) if e.get("weapon") else e for e in t] for t in tr]
                            add(label+"／Precision Attack",prec,req=Access(int(paid or surge)),conc=mark)
                    if near and "Divine Smite" in sheet.known and not mark:
                        for paid in (0,1):
                            pool=list(sheet.budget(sus or not paid))
                            free=int(classes.get("Paladin",0)>=2 and bool(paid))
                            rr=[]
                            for i,t in enumerate(tr):
                                rank=pool.pop(0) if pool else 1 if free else 0
                                if rank==1 and not pool and free:free=0
                                rr.append([rider(e,"Divine Smite after first real melee hit",dice(1+rank,8),charges=rounds)
                                           if rank and e.get("weapon") else e for e in t if not e.get("classCompanion")])
                            if rr:add(label+"／Divine Smite",rr,req=Access(max(paid,int(surge))),ledger="本人每回合至多一记命中后附赠斩击；各轮消耗的真实槽位从同一池移除。")
    return out
