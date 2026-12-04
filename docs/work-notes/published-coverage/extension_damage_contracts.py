"""Printed contracts, hemocraft patrons, fight clubs and October 2025 Psion talents."""
from dataclasses import replace
import re
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,Route,attack,auto,dice,save,targets
from dpr.resource_matrix.drops import match_cr,target_after_owner
from extension_damage_features import row
from extension_damage_weapons import attack_event,opponent,rider
from extension_damage_spells import cantrip_events,fallback
from parity_profiles import profile,optional
from library import plain


def owner_hit(e):return e.get("kind")=="attack" and not e.get("pet") and not e.get("deployedActor")
def best(rows,target,cap=2):
    return sorted(rows,key=lambda r:engine.rough(r,target),reverse=True)[:cap]


def blood(s,lane,routes):
    if s.cls!="Blood Hunter":return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");n=3 if sus else 1
    q=profile(s.person);out=[]
    if not area:
        for r in routes:
            if "猩红仪式" not in r.name:continue
            if s.has("Rite of the Dawn"):
                chance=opponent(s.lv,lane,("undead",))
                tr=[[dict(e,extCreatureChance=chance,extCreatureDice=dice(1,s.data["hemo"])) if e.get("extHemo") else e for e in t] for t in r.turns]
                if s.has("Brand of Sundering"):
                    # The printed damage sentence applies on a rite weapon hit.
                    tr=[[dict(e,extBrandRite=s.data["hemo"]) if e.get("extHemo") else e for e in t] for t in tr]
                out.append(r.variant(name=r.name+"／曙光仪式"+("与裂魂烙印" if s.has("Brand of Sundering") else ""),turns=tr))
            if s.subject.name=="Order of the Mutant" and s.lv>=3:
                gain=3 if s.lv<11 else 4 if s.lv<18 else 5
                potions=q.get("mutagens",())
                if "Celerity" not in potions:continue
                from physiology import scores
                before=scores(s.cls,s.lv,s.person.mode,s.person.feat_at)[1];delta=(before+gain-10)//2-(before-10)//2
                tr=[[dict(e,bonus=e["bonus"]+delta,flat=e.get("flat",0)+delta,
                    crit=min(e.get("crit",20),19) if "Precision" in potions else e.get("crit",20)) if owner_hit(e) else e for e in t] for t in r.turns]
                for i,turn in enumerate(tr):
                    if "Cruelty" not in potions or i==0 and ("血印咒" in r.name or near!=q["primaryNear"]):continue
                    main=next((e for e in turn if owner_hit(e) and e.get("actionEconomy")=="attack"),None)
                    if main and not any(e.get("actionEconomy")=="bonus" for e in turn):
                        turn.append(dict(main,count=1,actionEconomy="bonus"))
                out.append(r.variant(name=r.name+"／"+"＋".join(potions),turns=tr,
                     deploy="ext_mutagen",ledger=r.ledger+" 只使用本卡实际制备的突变剂；Cruelty另付当轮附赠。"))
            if s.has("Mystic Frenzy"):
                for c,reach,spell in cantrip_events(s,near):
                    if c not in s.cantrips:continue
                    tr=[[spell,dict(t[0],count=1,actionEconomy="bonus")] for t in r.turns if t]
                    if len(tr)==len(r.turns):out.append(r.variant(name=c+"＋秘法狂热／"+r.name,turns=tr,reach=min(reach,r.reach)))
        if s.has("Hybrid Transformation") and near:
            mod=s.stat("dex");face=8 if s.lv>=11 else 6
            plus=1+int(s.lv>=11)+int(s.lv>=18)
            claw=attack(dice(1,face),mod+plus,s.pb+mod+(plus if s.lv>=7 else 0),count=s.person.attacks,actionEconomy="attack")
            bonus=dict(claw,count=1,actionEconomy="bonus")
            for warm in (False,True):
                tr=[]
                for i in range(n):
                    can_rite=warm or i>=1
                    e=dict(claw,extHemo=s.data["hemo"]) if can_rite else claw
                    if s.lv>=15 and can_rite:e=dict(e,conditionalEdge=.65,edgeKey="branded-prey")
                    kicks=[] if not warm and i<2 else [dict(bonus,extHemo=s.data["hemo"])]
                    tr.append([e,*kicks])
                out.append(row("兽化／双爪与附赠爪击"+("（已显形并开仪式）" if warm else "（冷启）"),tr,5,
                    access=Access(special=int(warm)),note="显形与给徒手开仪式各占一次附赠；同一双爪视为一件武器。"))
    return out


def pug(s,lane,routes):
    if s.cls!="Pugilist":return []
    out=[];near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");n=3 if sus else 1
    f=tuple(s.data["fists"]);t=targets()[s.lv,lane];num=t["count"];base,_=fallback(s,lane)
    if s.has("Salty Salute") and (not near or not area):
        target_count=min(s.lv,num) if s.has("Mean Old Cuss") and area else 1
        if not area or target_count>=2:
            reach=30 if area else 60
            # Stand-alone BA damage competes with this character's actual BA.
            spirit=save(dice(*f),8+s.pb+s.stat("con"),"wis",half=False,flat=s.stat("con"),targets=target_count)
            out.append(row("Mean Old Cuss" if area else "Salty Salute",[[spirit] if area else [base,spirit] for _ in range(n)],
                       5 if near else reach,0,"本人附赠；单体手段可重复，群体每次休息一次。",kit="附赠范围" if area else "职业特性"))
    if s.has("Fountain of Viscera") and near and not area:
        hit=save([],8+s.pb+s.stat("str"),"dex",flat=100)
        out.append(row("Fountain of Viscera",[[hit]]+[[base] for _ in range(n-1)],5,1,"主动作、6勇气；真豁免后100或50点。"))
    if not near or area:return out
    native=[r for r in routes if r.loadout=="徒手" and not r.conc]
    for r in native:
        def apply(name,fn,**kw):
            out.append(r.variant(name=name+"／"+r.name,turns=[[fn(e,i) if owner_hit(e) else e for e in tr] for i,tr in enumerate(r.turns)],**kw))
        if s.has("Dread Hand"):
            def dread(e,i):
                unarmed=e.get("actionEconomy")=="bonus" or r.name.startswith("徒手")
                return dict(e,rerollFirstMiss=True,extRollDamageTwice=True) if unarmed else e
            apply("Dread Hand",dread)
            if s.has("Grotesque Growth"):
                apply("Grotesque Growth",lambda e,i:dict(dread(e,i),dice=e["dice"]+dice(1,4)),
                      access=replace(r.access,spend=1),reach=10)
        if s.has("Combo Maker"):
            def combo(e,i):
                unarmed=e.get("actionEconomy")=="bonus" or r.name.startswith("徒手")
                return dict(e,extCombo=unarmed,crit=19,extForceCrit=int(s.has("Knock Out")))
            apply("Combo Maker",combo)
        if s.has("Dirtier Tricks"):
            apply("Sucker Punch",lambda e,i:dict(e,extForceCrit=1,extTripleCrit=True))
        if s.has("Groundwork"):
            cr=match_cr(t["cr"])
            chance=sum(all(x in ("T","S","M","L") for x in v["size"]) for v in cr)/len(cr)
            dc=8+s.pb+s.stat("str");tr=[]
            for i,tt in enumerate(r.turns):
                begin=([auto(dice(*f),s.stat("str"),extRequireGrapple=True)] if i else [])
                strikes=[dict(e,extGrappleHit=dc,extEligible=chance) if e.get("actionEconomy")=="bonus" or r.name.startswith("徒手") else e for e in tt]
                tail=[]
                if sus and s.has("Clean Finish"):tail.append(save([],dc,"con",half=False,extCleanFinish=True))
                if sus and i+1<n:tail.append(save([],dc,"str",extEscape=.5))
                tr.append([*begin,*strikes,*tail])
            out.append(r.variant(name="Groundwork／"+r.name,turns=tr,ledger=r.ledger+" 命中后的擒抱需体型和豁免；下一轮开始时才触发锁技，目标有机会挣脱。"))
        if s.has("Hallowed Hands"):
            # Three times level in points for a long rest; reserve enough for
            # both three-turn fights, or spend the full level on this first hit.
            cost=max(1,s.lv//2) if sus else s.lv
            proportion=opponent(s.lv,lane,("fiend","undead"))
            apply("Hallowed Hands",lambda e,i:dict(rider(e,"Hallowed Hands",[],cost,crit=False),
                  extHallowed=cost,extHallowedChance=proportion),
                  access=replace(r.access,spend=1))
        if s.has("Channel Divinity") and s.subject.name=="Street Saint":
            boosted=[]
            for i,tt in enumerate(r.turns):
                tr=[]
                for e in tt:
                    if i==0 and e.get("actionEconomy")=="bonus":continue
                    if e.get("actionEconomy")=="bonus" or r.name.startswith("徒手"):
                        e=dict(e,dice=e["dice"]+dice(1,4),extCreatureChance=opponent(s.lv,lane,("fiend","undead")),extCreatureDice=dice(1,4))
                    tr.append(e)
                boosted.append(tr)
            out.append(r.variant(name="Fists of Faith／"+r.name,turns=boosted))
    return out


def illrigger(s,lane,routes):
    if s.cls!="Illrigger":return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");out=[];n=3 if sus else 1
    native=[r for r in routes if not r.access.gear and not r.deploy]
    main=attack_event(s,near)
    if s.has("Spellblade") and near and main:
        for r in native:
            if r.loadout!="施法" or area:continue
            e=dict(main[2],count=1)
            if s.lv>=11:e["dice"]+=dice(1,8)
            out.append(r.variant(name="Invoke Hell: Spellblade／"+r.name,turns=[[e,*r.turns[0]],*r.turns[1:]],
                                 access=replace(r.access,spend=1)))
    if s.has("Enervating Spell"):
        for r in native:
            if r.loadout!="施法":continue
            seq=[];used=0
            for t in r.turns:
                tr=[]
                for e in t:
                    spell=e.get("castSpell")
                    if not used and spell and s.spells.get(spell,{}).get("level",0)>0:
                        # One target of the actual spell; never double all
                        # targets of a Fireball with a single seal.
                        e=dict(e,extVulnerableFirst=True);used=1
                    tr.append(e)
                seq.append(tr)
            if used:out.append(r.variant(name="Enervating Spell／"+r.name,turns=seq,access=replace(r.access,spend=1)))
    if area or not main:return out
    for r in native:
        if not any(any(isinstance(x,dict) and x.get("key")=="Baleful Interdict" for x in
                ([e["onceBonus"]] if isinstance(e.get("onceBonus"),dict) else e.get("onceBonus",()))) for t in r.turns for e in t):continue
        if s.has("Honey-Sweet Blades") or s.has("Deathstrike") or s.has("Strike from the Dark"):
            seq=[]
            for i,turn in enumerate(r.turns):
                tr=[]
                for j,e in enumerate(turn):
                    if not owner_hit(e):tr.append(e);continue
                    if s.has("Honey-Sweet Blades") and i==0 and j==0:e=dict(e,extForceCrit=1,extAdvFirst=True)
                    if near and s.has("Deathstrike"):e=dict(e,extForceCrit=s.pb,extSealCritical=True)
                    if near and s.has("Strike from the Dark"):
                        e=rider(dict(e,extAdvFirst=True),"Strike from the Dark",dice(s.pb,4),requiresAdvantage=True)
                    tr.append(e)
                seq.append(tr)
            out.append(r.variant(name=s.subject.name+"／先以附赠敷印／"+r.name,turns=seq,access=replace(r.access,spend=1),
                                 ledger=r.ledger+"先以附赠敷印，首个真实命中才触发契约收益。"))
    return out


def psion(s,lane,routes):
    if s.cls!="Psion":return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");out=[]
    n=3 if sus else 1;face=4+2*sum(s.lv>=v for v in (5,11,17)) if not s.data.get("energy") else s.data["energy"][-1]
    if s.has("Organic Weapons") and not area:
        mod=s.stat("int");att=s.pb+mod;extra=dice(1,face) if s.has("Life-Bending Weapons") else []
        count=2 if s.lv>=6 and "attack twice" in s.features.get("Flesh Weaver","").lower() else 1
        if near:
            choices=[("Bone Blade",attack(dice(1,8)+extra,mod,att,count=count,conditionalEdge=.65,edgeKey="ally-near-target")),
                     ("Flesh Maul",attack(dice(1,10)+extra,mod,att,count=count))]
        else:choices=[("Viscera Launcher",rider(attack(dice(1,6)+extra,mod,att,count=count),"Viscera Launcher",dice(1,6)))]
        for name,e in choices:
            out.append(row(name+("［近投］" if not near else ""),[[e] for _ in range(n)],5 if near else 30,note="以原文心灵施法属性操纵的具名有机武器。"))
            if not near:out.append(row(name+"［长投］",[[dict(e,longThrowDisadv=True)] for _ in range(n)],90))
    if s.has("Destructive Trance") or s.has("Potent Thoughts"):
        for r in routes:
            if r.loadout!="施法":continue
            seq=[]
            for turn in r.turns:
                tt=[]
                for e in turn:
                    name=e.get("castSpell");rank=s.spells.get(name,{}).get("level",-1)
                    if name in s.known:
                        if rank>0 and s.has("Destructive Trance"):e=dict(e,oneRollRider=dice(1,face),oneRollRiderCrit=False)
                        if rank==0 and s.has("Potent Thoughts"):e=dict(e,flat=e.get("flat",0)+s.stat("int"))
                    tt.append(e)
                seq.append(tt)
            if seq!=r.turns:out.append(r.variant(name=s.subject.name+"／"+r.name,turns=seq))
    talents=profile(s.person).get("disciplines",())
    if "Inerrant Aim" in talents:
        for r in routes:
            if not any(e.get("castSpell") in s.known and e["kind"]=="attack" for t in r.turns for e in t):continue
            out.append(r.variant(name="Inerrant Aim／"+r.name,turns=[[dict(e,boostMissDie=face,boostMissUses=max(1,s.data["energy"][0]),
                boostMissPayOnMiss=False) if e.get("castSpell") in s.known and e["kind"]=="attack" else e for e in t] for t in r.turns]))
    for r in routes:
        if r.loadout!="施法":continue
        if "Destructive Thoughts" in talents or "Id Insinuation" in talents:
            for which in ("Destructive Thoughts","Id Insinuation"):
                if which not in talents:continue
                limit=s.data["energy"][0];seq=[];changed=False
                for i,turn in enumerate(r.turns):
                    tt=[];used=False
                    for e in turn:
                        name=e.get("castSpell");school=s.spells.get(name,{}).get("school")
                        valid=(school in ("C","V") if which=="Destructive Thoughts" else school in ("E","I"))
                        if not used and limit and valid and name in s.known and e["kind"]=="save":
                            if which=="Destructive Thoughts":
                                num=min(limit,max(1,s.mod));limit-=num
                                bonus=(2 if s.has("Enkindled Life Force") else 0)
                                tt.extend([e,auto(dice(num+bonus,face,4 if s.has("Psionic Surge") else 1),s.mod,target=0)])
                            else:tt.append(dict(e,extHalfPenaltyDie=face));limit-=1
                            used=changed=True
                        else:tt.append(e)
                    seq.append(tt)
                if changed:out.append(r.variant(name=which+"／"+r.name,turns=seq,access=replace(r.access,spend=1),
                     ledger=r.ledger+" 本回合只用一种已选灵能技艺；仅一个目标受到额外伤害或豁免减值。"))
    if s.has("Telekinetic Techniques") and not near and not area:
        creatures=match_cr(targets()[s.lv,lane]["cr"])
        portion=sum(all(v in ("T","S","M","L") for v in c["size"]) for c in creatures)/len(creatures)
        backup,_=fallback(s,lane)
        for die,pay in ((4,0),(face,1)):
            bolt=save(dice(1,die),s.dc,"str",half=False,extTargetTypeChance=portion)
            out.append(row("Telekinetic Bolt／"+("能量骰" if pay else "免费d4"),
                [[backup,bolt] for _ in range(n)],30,pay,note="30尺、大型或更小，附赠推动；力量豁免失败才造成推动所用骰值的力场伤害。"))
    if "Foresight" in s.known and s.pool and max(s.pool)>=9:
        for r in routes:
            if r.access.spend or r.conc or r.deploy or not any(owner_hit(e) for t in r.turns for e in t):continue
            out.append(r.variant(name="预见术／"+r.name,turns=[[dict(e,edge=True) if owner_hit(e) else e for e in t] for t in r.turns],
                                 deploy="ext_foresight",ledger=r.ledger+"另在战前一分钟施放唯一九环预见术，持续八小时。"))
    return out
