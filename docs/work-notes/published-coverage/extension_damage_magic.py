"""Paid spell, form, discipline and trait combinations from the extension sourcebooks."""
from dataclasses import replace
import re
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,Route,attack,auto,dice,save,targets
from dpr.resource_matrix.drops import match_cr
from extension_damage_contracts import owner_hit
from extension_damage_features import row
from extension_damage_spells import cantrip_events,fallback,bind
from extension_damage_weapons import attack_event,rider,opponent


def kindred(s,lane,routes):
    if s.cls!="Kindred":return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");n=3 if sus else 1
    if area:return []
    out=[];stock=s.data["blood"];base,_=fallback(s,lane)
    if near:
        actual=match_cr(targets()[s.lv,lane]["cr"])
        blooded=opponent(s.lv,lane,("aberration","beast","dragon","fey","fiend","giant","monstrosity","humanoid"))
        size=sum(all(x in ("T","S","M","L") for x in m['size']) for m in actual)/len(actual)
        grapple=save([],8+s.pb+s.stat("str"),max(("str","dex"),key=lambda x:targets()[s.lv,lane]["saves"][x]),half=False,
                     extGrappleStart=True,extEligible=blooded*size)
        feed=auto(dice(*s.data["feed"]),s.stat("con"),extFeed=True,extRequireGrapple=True)
        if s.lv>=5:
            seq=[[grapple,feed]]+[[base,feed] for _ in range(n-1)]
        else:seq=[[grapple]]+[[feed] for _ in range(n-1)]
        out.append(row("擒抱后Feed／实际生命上限",seq,5,note="先通过目标抵抗与体型/生理资格，每回合至多一次，削最高生命仅在压低当前生命时计入。"))
        ally=dict(feed);ally.pop("extRequireGrapple")
        out.append(row("已受队友制约／Feed",[[*([base] if s.lv>=5 else []),dict(ally,triggerChance=blooded)] for _ in range(n)],5,
                       access=Access(allies=1,special=1),note="目标已被队友擒抱、麻痹或压制。馈赠只伤生命上限，另付队友条件。"))
    atk=attack_event(s,near)
    if atk:
        _,reach,e=atk
        if s.lv>=5:
            # Beast lasts until the beginning of the next turn. Renew each BA,
            # spending an actual short-rest use; hunger has its printed blood cost.
            tr=[[dict(e,count=2,edge=True)] if i<s.pb else [e] for i in range(n)]
            out.append(row("The Beast＋Bestial Flurry",tr,reach,note="每轮附赠开启Beast，每轮一用；首次D20受益，失手须以血点避免失控。"))
            for t in tr:
                if t[0].get("count")==2:
                    first=t[0];t[:]=[dict(first,count=1),dict(first,count=1,edge=False)]
        if near:
            if s.has("Fighting Fury"):out.append(row("Fighting Fury",[[dict(e,edge=True)] for _ in range(n)],reach,1))
            if s.has("Gifts of the Beast"):
                claw=attack(dice(2,6),s.stat("dex"),s.pb+s.stat("dex"))
                tr=[[claw],*[[dict(claw,edge=True,dice=claw["dice"]+(dice(1,6) if s.has("Feral Spirit") else [])),
                              dict(claw,dice=claw["dice"]+(dice(1,6) if s.has("Feral Spirit") else []))] for _ in range(n-1)]]
                out.append(row("Feral Weapons／Bestial Flurry",tr,5,1,note="首轮附赠生长双爪，后续附赠激活Beast，不占同一附赠两次。"))
            for feature,bonus,cost in (("Burning Wrath",dice(2,8),2),("Inhuman Strength",dice(1,10),3),("Tenebrous Form",dice(2,10),5)):
                if not s.has(feature) or cost>stock:continue
                fist=attack(dice(2,6) if s.has("Greater Monstrous Gifts") else dice(1,8) if s.has("Monstrous Gifts") else [],
                            s.stat("str")+(int(not s.has("Monstrous Gifts"))),s.pb+s.stat("str"))
                if feature=="Inhuman Strength":fist=dict(e)
                active=dict(fist,dice=fist["dice"]+bonus)
                seq=[([] if feature=="Tenebrous Form" else [active]),*[[dict(active,edge=True),active] for _ in range(n-1)]]
                if any(seq):out.append(row(feature,seq,10 if feature=="Tenebrous Form" else 5,1))
    return out


def apothecary(s,lane,routes):
    if s.cls!="Apothecary":return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");n=3 if sus else 1
    count=targets()[s.lv,lane]["count"];out=[];backup,_=fallback(s,lane);elemental={"acid","cold","fire","lightning","poison"}
    if s.has("Chain Reaction") and area:
        for name,reach,e in cantrip_events(s,near):
            if not elemental.intersection(s.spells.get(name,{}).get("damageInflict",[])):continue
            if e["kind"]=="save":events=[dict(e,targets=2)]
            else:events=[dict(e,target=0),dict(e,target=1)]
            out.append(row("Chain Reaction／"+name,[events],reach,note="原本只指定单一生物的药剂师元素戏法打两名不同合法目标。"))
    if s.has("Chemical Cataclysm"):
        from dpr.resource_matrix import spells
        from dpr.resource_matrix.subclasses import new_spells
        learned={name for name in s.known if name in s.spells and 0<s.spells[name]["level"]<=5 and elemental.intersection(s.spells[name].get("damageInflict",[]))}
        db={k:(v,set()) for k,v in s.spells.items()}
        make=bind(spells.spell_routes,class_knows=lambda c,l,name:name in learned,class_budget=lambda c,l,repeat:tuple(7 for v in s.budget(repeat)),
                  spell_data=lambda:db,extra_blasts=bind(new_spells.extra_blasts,spell_data=lambda:db))
        for r in make(s.cls,s.lv,lane,casting_modifier=s.mod):
            if r.portable_area or not any(e.get("castSpell") in learned for t in r.turns for e in t):continue
            out.append(r.variant(name="Chemical Cataclysm／"+r.name,ledger="实际付契约式药剂师位；仅已备五环以下对应元素法术视作七环，不能学习新高环法术。"))
    if s.has("Mental Influence"):
        for r in routes:
            if r.loadout!="施法":continue
            tr=[]
            for turn in r.turns:
                found=False;tt=[]
                for e in turn:
                    if not found and e.get("castSpell") in s.known and e.get("dice"):
                        e=dict(e,extRerollLow=True);found=True
                    tt.append(e)
                tr.append(tt)
            if tr!=r.turns:out.append(r.variant(name="Cerebral Breakthrough／"+r.name,turns=tr,
                 ledger=r.ledger+"一次实际伤害掷骰中重掷低于均值的骰；每次支付一个短休灵能点。"))
    if s.has("Transmogrifying Elixir") and near and not area and s.pool:
        for spend in (0,1):
            budget=s.budget(sus or not spend)
            if not budget:continue
            # STR and INT exchange. No spellcasting or concentration in this form.
            fist=attack(dice(1,10),s.stat("int")+s.lv,s.pb+s.stat("int"),count=2 if s.has("Extra Attack") else 1)
            if s.has("Potent Biology") and len(budget)>1:
                fist=rider(fist,"Potent Biology",dice(budget[1],8),eachHit=True,charges=len(budget)-1)
            out.append(row("Transmogrifying Elixir／Big Meaty Fists",[[fist] for _ in range(n)],5,spend,
                       note="首轮附赠并消耗实际法术位，交换力量与智力；额外力场附伤逐个消耗剩余药剂师位。"))
    if s.has("Unnatural Evolution") and not near and s.formulas:
        for label,stat in (("Draconic Genome","con"),("Giant Genome","dex")):
            e=save(dice(8,6),s.dc,stat,targets=count)
            out.append(row(label,[[e]]+[[e] if label=="Giant Genome" and len(s.pool)>i+1 else [] for i in range(n-1)],30,1,
                    note="变身支付一个具名高等配方；龙系喷吐每休一次，巨人震波每次再花药剂师位。变身中不可施法。"))
    if s.has("Exorcism") and s.lv>=5:
        if not near:
            exp=save(dice(8 if s.has("Devout Witness") else 4,8),s.dc,"wis",half=False,targets=count,
                     extTargetTypeChance=opponent(s.lv,lane,("fiend","undead")))
            out.append(row("Exorcism: Expel Evil",[[exp]]+[[backup] for _ in range(n-1)],30,
                    note="短休半熟练次数，仅符合类型的邪魔或亡灵豁免失败才受伤。"))
    return out


def magus(s,lane,routes):
    if s.cls!="Magus":return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");out=[]
    hand=attack_event(s,near)
    if hand and s.lv>=5 and not area:
        _,reach,e=hand
        for r in routes:
            if r.loadout!="施法" or not any(x.get("castSpell") for t in r.turns for x in t):continue
            spellturns=[]
            for turn in r.turns:
                active=any(x.get("castSpell") and not x.get("pet") for x in turn)
                spellturns.append([*turn,dict(e,count=1,actionEconomy="bonus")] if active else list(turn))
            out.append(r.variant(name="魔法动作＋附赠武器／"+r.name,turns=spellturns,reach=min(r.reach,reach)))
    if s.has("Mystic Mark") and s.pool:
        for r in list(routes)+out[:]:
            if r.access.gear or r.conc or not any(owner_hit(e) and e.get("weapon") for t in r.turns for e in t):continue
            for prepaid in (False,True):
                seq=[]
                for i,tt in enumerate(r.turns):
                    tr=[]
                    for e in tt:
                        if not prepaid and not i and e.get("actionEconomy")=="bonus":continue
                        if owner_hit(e) and e.get("weapon") and s.has("Sigil Surge"):e=dict(e,dice=e["dice"]+dice(1,6))
                        tr.append(e)
                    seq.append(tr)
                if seq==r.turns:continue
                out.append(r.variant(name="Mystic Mark／"+r.name,turns=seq,access=replace(r.access,special=max(r.access.special,int(prepaid))),
                                     ledger=r.ledger+" 真实低环已备可施放的魔战士咒文与一个法术位，附赠标记武器伤害，持续一小时。"))
    return out


def mystic(s,lane,routes):
    if s.cls!="Mystic":return []
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");n=3 if sus else 1
    if area:return []
    out=[]
    if s.has("Soul Knife") and near:
        e=attack(dice(1,8),s.stat("dex"),s.pb+s.stat("dex"),actionEconomy="attack")
        b=dict(e,flat=0,actionEconomy="bonus")
        for cost,mod in ((0,0),(2,1),(5,2),(7,4)):
            if cost and not s.has("Hone the Blade") or cost>s.data["psiLimit"] or cost>s.data["psi"]//2:continue
            boosted=dict(e,flat=e["flat"]+mod,bonus=e["bonus"]+mod)
            bonus=dict(b,flat=mod,bonus=b["bonus"]+mod)
            tr=[[boosted,*([bonus] if not cost or i else [])] for i in range(n)]
            out.append(row("Soul Knife／"+str(cost)+"灵能点",tr,5,int(bool(cost)),note="近战灵刃；锐化有真实点数、附赠与限时。"))
            if s.has("Phantom Knife"):
                out.append(row("Phantom Knife",[[dict(boosted,extTargetAC=10)] for _ in range(n)],5,int(bool(cost)),
                            note="专用主动作，单击按该能力的AC10计；没有再取得整套攻击动作。"))
    return out
