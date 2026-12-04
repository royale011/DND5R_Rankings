"""Source checks for contingent reactions, borrowed turns and directly granted spells."""
from dataclasses import replace
from functools import cache
import re
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,Route,attack,auto,dice,save,targets,cantrip
from dpr.resource_matrix.drops import match_cr
from extension_damage_features import row
from extension_damage_spells import fallback
from extension_damage_weapons import attack_event,rider
from extension_damage_contracts import owner_hit
from extension_damage_tactics import allied_weapon


NAMES={
    "Blood Hunter":{"Brand of the Sapping Scar","Revealed Arcana","Unsealed Arcana"},
    "Psion":{"Enhanced Telekinetic Crush","Scramble Minds"},
    "Illrigger":{"Submit","Devastator","Turncoat","Vile Transmogrification"},
    "Tamer":set(),
    "Gunslinger":{"Bang, You're Dead!","Lay Down the Law [Maneuver]","Concealed Position","Parting Shot [Maneuver]"},
    "Pugilist":{"Cross Counter","Black Magic","Mutt With Moxie"},
    "Monster Hunter":{"Synchronized Response","Slayer's Aid","Arcane Response"},
    "Warlord":{"Demoralization Dice","Mirror Ally","Spell Manipulation","Tactical Strike","Call to Arms"},
    "Magus":{"Broken Mirror Jutsu","Celestial Clockwork Control"},
    "Apothecary":{"Bodyguard","Devout Witness","The New Flesh","Bottled Spells"},
    "Kindred":{"Fleetness","Rouse Emotions"},
    "Expert Sidekick":{"Coordinated Strike"},
    "Spellcaster Sidekick":{"Empowered Spells"},
}


@cache
def affected(key,level):
    from extension_damage_sources import source_features,subjects
    wanted=NAMES.get(subjects()[key].cls)
    return bool(wanted and any(g<=level and f["name"] in wanted for g,f,_ in source_features(key)))


@cache
def enemy_weapon(level,lane):
    """Random printed attack of an eligible enemy, used only when the caster grants it."""
    target=targets()[level,lane];options=[]
    for m in match_cr(target["cr"]):
        for act in m.get("action",[]):
            text=str(act.get("entries",[]))
            if "{@atkr " not in text:continue
            accuracy=re.search(r"\{@hit ([-+]?\d+)",text)
            pool=re.search(r"\{@damage (\d+)d(\d+)(?:\s*\+\s*(\d+))?",text)
            if accuracy and pool:
                options.append((int(accuracy[1]),int(pool[1]),int(pool[2]),int(pool[3] or 0)));break
    if not options:return None
    # One real median attack stat block, rather than mixing its bonus with a
    # different monster's damage. The controlled attack cannot be Multiattack.
    options.sort(key=lambda a:max(.05,min(.95,(21+a[0]-target["ac"])/20))*(a[1]*(a[2]+1)/2+a[3]))
    hit,n,die,flat=options[len(options)//2]
    return attack(dice(n,die),flat,hit,pet=True,deployedActor=True,sourceGrantedActor=True)


def top(routes,tar,n=2):
    return sorted(routes,key=lambda r:engine.rough(r,tar),reverse=True)[:n]


def apply(s,lane,routes):
    if not affected(s.key,s.lv):return routes
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    t=targets()[s.lv,lane];count=t["count"];rounds=3 if sus else 1;extra=[]
    owner,reach=fallback(s,lane);real=attack_event(s,near)
    arms=top([r for r in routes if r.loadout in ("弓","单手盾","徒手") and not r.access.gear and not r.deploy],t)
    ordinary=top([r for r in routes if r.access==Access() and not r.deploy and not r.conc],t)
    def ownturn(e):return e.get("actionEconomy")!="bonus" and not e.get("offTurn") and not e.get("pet")
    if s.cls=="Blood Hunter" and s.subject.branch:
        from extension_damage_branches import cast_from
        once=s.person.sheet_data[6];free=s.person.sheet_data[2]
        for grant,paid in ((once,1),(free,0)):
            for spell in sorted(grant):
                rank=s.spells.get(spell,{}).get("level",0)
                if not rank or paid and not any(n>=rank for n in s.pool):continue
                actual=min((n for n in s.pool if n>=rank),default=rank) if paid else rank
                for r in cast_from(s,lane,{spell},actual):
                    extra.append(r.variant(name=("Revealed Arcana" if paid else "Unsealed Arcana")+"／"+r.name,
                             turns=[r.turns[0]]+[[owner] for _ in range(rounds-1)],access=Access(1),
                             ledger="每个宗主的这道具名术每日一次。7级另扣真实契约位，15级免位。"))
        for r in routes:
            if r.loadout!="施法" or r.access.gear or r.deploy:continue
            seq=[[dict(e,extFirstDisadv=True) if e["kind"]=="save" and e.get("castSpell") in s.known else e for e in tr] for tr in r.turns]
            if s.has("Brand of the Sapping Scar") and seq!=r.turns:extra.append(r.variant(name="Brand of the Sapping Scar／"+r.name,turns=seq,
                       access=replace(r.access,special=1),ledger="实际已留印的同一生物对本人契约法术豁免劣势。"))
    if s.cls=="Expert Sidekick" and not near and not area:
        old=list(routes);routes=[]
        for r in old:
            seq=[];changed=False
            for tr in r.turns:
                turn=[]
                for ev in tr:
                    bonuses=ev.get("onceBonus",[])
                    if isinstance(bonuses,dict):bonuses=[bonuses]
                    if any(isinstance(b,dict) and b.get("key")=="Coordinated Strike" for b in bonuses):
                        pure=[v for v in bonuses if not isinstance(v,dict) or v.get("key")!="Coordinated Strike"]
                        ev={**ev,"onceBonus":pure};changed=True
                    turn.append(ev)
                seq.append(turn)
            if changed:
                routes.append(r.variant(name=r.name+"／30尺外无法协援",turns=seq))
                routes.append(r.variant(name=r.name+"［近投］",reach=min(30,r.reach)))
            else:routes.append(r)
    if s.cls=="Illrigger":
        from parity_profiles import profile
        plan=profile(s.person);boons=set(plan.get("boons",()))|set(plan.get("freeBoons",()))|set(plan.get("contractBoons",()))
        if s.subject.name=="Architect of Ruin" and s.lv>=7:boons.add("Axiomatic Seals")
        if s.subject.name=="Shadowmaster" and s.lv>=13:boons.add("Hell's Assassin")
        if s.subject.name=="Painkiller" and s.lv>=18:boons.add("Dispater's Supremacy")
        for r in routes:
            seq=[];changed=False
            for tr in r.turns:
                tt=[]
                for e in tr:
                    riders=e.get("onceBonus",[]);riders=[riders] if isinstance(riders,dict) else riders
                    if any(isinstance(v,dict) and v.get("key")=="Baleful Interdict" for v in riders):
                        if "Axiomatic Seals" in boons:
                            riders=[dict(v,flat=v.get("flat",0)+s.stat("cha")) if v.get("key")=="Baleful Interdict" else v for v in riders]
                            e=dict(e,onceBonus=riders);changed=True
                        if "Hell's Assassin" in boons:e=dict(e,extSealReroll=True);changed=True
                        if "Dispater's Supremacy" in boons:e=dict(e,extSealCrit18=True);changed=True
                    if s.has("Doomed to the Shadows") and any(isinstance(v,dict) and v.get("key")=="Strike from the Dark" for v in riders):
                        e=dict(e,onceBonus=[dict(v,dice=dice(s.pb,8)) if v.get("key")=="Strike from the Dark" else v for v in riders]);changed=True
                    tt.append(e)
                seq.append(tt)
            if changed:extra.append(r.variant(name=s.subject.name+"／契约敕印／"+r.name,turns=seq,
                       ledger=r.ledger+" 具名契约7/13/18级的烙印条件依旧绑定眼前这名敌人与实际燃印。"))
        if s.has("Devastator") and real:
            e=dict(real[2],count=1);e["dice"]+=dice(1,8) if s.lv>=11 else []
            for allies,pay in ((1,1),(min(3,s.pb),2)):
                sequence=[e]
                for i in range(allies):
                    ally=allied_weapon(s,near,"allyReaction")
                    sequence.append(dict(ally,ownTurn=True,ownerTurnReaction=True,target=i%count))
                if area and not near and allies<2:continue
                if area and len({v.get("target",0) for v in sequence})<2:continue
                extra.append(row("Devastator／当场调动"+str(allies)+"名盟友反应",[sequence]+[[owner] for _ in range(rounds-1)],
                      real[1],access=Access(1,allies=pay),note="自己的武器攻击与在场盟友真实额外反应各自结算，四人队至多三名盟友。"))
        if s.has("Turncoat") and not near and area:
            ev=enemy_weapon(s.lv,lane)
            if ev:
                p=max(0.,min(1.,(s.dc-t["saves"]["cha"]-1)/20))
                extra.append(row("Turncoat／敌方反应互击",[[dict(ev,target=(i+1)%count,triggerChance=p,
                       ownerTurnReaction=True,ownTurn=True) for i in range(min(s.pb,count))]],60,1,
                       note="各敌须能听到并失败魅力豁免，交出反应后按来源怪物的一击实掷，不可攻击自己。"))
        if s.has("Submit") and s.data["seals"]>=2:
            for r in routes:
                if r.loadout!="施法" or r.access.gear or r.deploy:continue
                seen=False;seq=[]
                for tr in r.turns:
                    tt=[]
                    for e in tr:
                        if not seen and e["kind"]=="save" and e.get("castSpell") in s.known:e=dict(e,extFirstDisadv=True);seen=True
                        tt.append(e)
                    seq.append(tt)
                if seen:extra.append(r.variant(name="Submit／"+r.name,turns=seq,access=replace(r.access,spend=1,special=1),
                       ledger="必须已在同一敌人上敷两枚封印；焚毁两枚不给其他目标豁免劣势。"))
    if s.cls=="Psion":
        if s.has("Enhanced Telekinetic Crush"):
            for r in routes:
                if not any(e.get("castSpell")=="Telekinetic Crush" for tr in r.turns for e in tr):continue
                face=s.data["energy"][-1]
                extra.append(r.variant(name="Enhanced Telekinetic Crush／"+r.name,
                    turns=[[dict(e,dice=e["dice"]+dice(1,face)) if e.get("castSpell")=="Telekinetic Crush" else e for e in tr] for tr in r.turns]))
        if s.has("Scramble Minds") and not near and area and s.data["energy"][0]>=4:
            extra+=confused(s,lane,t,4,"Scramble Minds")
    if s.cls=="Kindred":
        if s.has("Rouse Emotions") and not near and area and s.data["blood"]>=3:extra+=confused(s,lane,t,3,"Rouse Emotions")
        if s.has("Fleetness") and real and not area and s.data["blood"]>=3:
            hit=real[2];seq=[[dict(hit,count=1)]]
            for _ in range(rounds-1):seq.append([dict(hit,count=1,edge=True),dict(hit,count=2)])
            extra.append(row("Fleetness／Haste＋Bestial Flurry",seq,real[1],1,conc=True,
                     note="首轮主动作施加加速，仅加速动作作一击；随后轮才有完整攻击动作和加速一击。"))
    if s.cls=="Warlord":
        f=s.data.get("leadDie",0);p=s.data.get("lead",0);cap=s.data.get("leadTurn",0)
        for r in routes:
            if not ("Battlefield Presence" in r.name or "Imperative Order" in r.name):continue
            seq=[]
            for i,tr in enumerate(r.turns):
                tt=[]
                for e in tr:
                    if e.get("sourceGrantedActor"):
                        if s.has("Call to Arms") and i==0:e=dict(e,edge=True)
                        if s.has("Mirror Ally") and "Battlefield Presence" in r.name:e=rider(e,"Mirror Ally",dice(1,6),crit=False)
                        if s.has("Demoralization Dice") and f and p and (i or "Imperative" in r.name):
                            e=rider(e,"Demoralization Dice",dice(min(cap,max(0,p-i*cap)),f),crit=False)
                    tt.append(e)
                seq.append(tt)
            if seq!=r.turns:extra.append(r.variant(name=s.subject.name+"／协调反应／"+r.name,turns=seq))
    if s.cls=="Monster Hunter" and sus:
        for r in routes:
            if "Studied Response" not in r.name and "应对" not in r.name:continue
            seq=[];changed=False
            for tr in r.turns:
                tt=[]
                for e in tr:
                    if e.get("offTurn"):
                        if s.has("Synchronized Response"):e=dict(e,dice=e["dice"]+dice(1,6));changed=True
                        if s.has("Slayer's Aid"):
                            tt.append(dict(allied_weapon(s,near,"allyReaction"),offTurn=True,triggerChance=e.get("triggerChance",.7)));changed=True
                    tt.append(e)
                seq.append(tt)
            if changed:extra.append(r.variant(name=s.subject.name+"／协助应对／"+r.name,turns=seq,
                       access=replace(r.access,allies=1 if s.has("Slayer's Aid") else r.access.allies)))
        if s.has("Arcane Response"):
            spell=top([r for r in routes if r.loadout=="施法" and not r.conc and not r.access.gear and not r.deploy and
                       any(e.get("castSpell") in s.known and e.get("targets",1)==1 for tr in r.turns for e in tr)],t,1)
            for r in spell:
                if any(e.get("targets",1)!=1 for tr in r.turns for e in tr):continue
                seq=[[owner,*[dict(e,offTurn=True,triggerChance=.7) for e in tr if e.get("castSpell") in s.known]] for tr in r.turns]
                extra.append(r.variant(name="Arcane Response／"+r.name,turns=seq,reach=min(r.reach,reach)))
    if s.cls=="Gunslinger" and not near and not area:
        total,f=s.data.get("risk",(0,0))
        if s.has("Bang, You're Dead!"):
            from books import assets
            rec=assets("ValdaGunslinger","spell").get("Finger Guns")
            if rec:
                from library import plain
                text=plain(rec["entries"]);m=re.search(r"(\d+)d(\d+)",text)
                data=rec.get("range",{}).get("distance",{});reach0=data.get("amount",60)
                if m:
                    shots=s.person.attacks;rank=cantrip(s.lv);reach0=60+30*(rank-1)
                    attack0=attack(dice(2,6),0,s.pb+max(s.mod,s.stat("dex")),count=shots,weapon="main",weaponObject="main",weaponType="finger guns",
                                   attackAbility="dex",usesAbilityDamage=False,actionEconomy="attack",weaponSheet="Finger Guns")
                    if s.lv>=11:attack0=dict(attack0,flat=s.stat("dex"))
                    native=[attack0 for _ in range(rounds)]
                    time=rec.get("time",[{}])[0].get("unit")
                    cold=[[] if time=="action" and i==0 else [a] for i,a in enumerate(native)]
                    if any(cold):extra.append(row("Bang, You're Dead!／Finger Guns",cold,reach0,0,kit="弓",
                                       note="固定2d6，戏法提升的是射程。武器的攻击次数来自本职，首轮另付实际启动动作。"))
                    paid=[[rider(a,"Arcane Shot",dice(1,f)) if f else a] for a in native]
                    if time=="bonus":paid[0]=[attack0]
                    if time=="action":paid[0]=[]
                    if any(paid):extra.append(row("Bang, You're Dead!／Arcane Shot",paid,reach0,1,kit="弓",
                                note="每回合一枚Risk与附赠，不能在启动该戏法的同一附赠再登记一次。"))
        if sus and s.has("Lay Down the Law [Maneuver]") and real:
            for r in arms:
                tr=[[*[e for e in tt if e.get("actionEconomy")!="bonus"],dict(real[2],count=1,offTurn=True,triggerChance=.6)]
                    if i<total else list(tt) for i,tt in enumerate(r.turns)]
                extra.append(r.variant(name="Lay Down the Law／"+r.name,turns=tr,access=replace(r.access,spend=1),
                        ledger="先花自己的附赠与Risk；选定队友确实遇到命中时才花反应。"))
    if s.cls=="Pugilist":
        if s.has("Mutt With Moxie") and near and not area:
            con=s.stat("con");bite=attack(dice(2,4),2+con,s.pb+con,pet=True,deployedActor=True,ownTurn=True,classCompanion=True)
            for r in arms:
                if "连续拳" not in r.name:continue
                extra.append(r.variant(name="Mutt With Moxie／"+r.name,
                    turns=[[*[e for e in tr if e.get("actionEconomy")!="bonus"],dict(bite,count=2)] for tr in r.turns],
                    access=replace(r.access,spend=1),ledger="用一点勇气发动附赠连拳，两击均由猎犬替位，犬另一次普通动作不重复登记。"))
        if s.has("Black Magic") and not near and not area:
            blast=attack(dice(1,10),0,s.pb+s.stat("con"),count=cantrip(s.lv),cantrip=True,castSpell="Eldritch Blast")
            extra.append(row("Black Magic／Eldritch Blast",[[blast] for _ in range(rounds)],120,kit="施法"))
            extra.append(row("Black Magic／Hex＋Eldritch Blast",[[dict(blast,dice=blast["dice"]+dice(1,6))] for _ in range(rounds)],90,1,conc=True,
                    note="两枚实际选择的魔契师戏法之一及唯一的每日免费一环诅咒，均用体质。"))
        if s.has("Cross Counter") and near and sus and real:
            cr=match_cr(t["cr"]);est=[]
            for m in cr:
                for act in m.get("action",[]):
                    body=str(act.get("entries",[]))
                    b=re.search(r"\{@h\}(\d+)",body)
                    if b and "{@atkr m" in body:est.append(int(b[1]));break
            if est:
                chance=.65*sum(sum(s.lv+s.stat("str")+i>=v for i in range(1,11))/10 for v in est)/len(est)
                for r in arms:
                    e=dict(real[2],count=1,offTurn=True,triggerChance=chance)
                    extra.append(r.variant(name="Cross Counter／"+r.name,turns=[[*tr,e] for tr in r.turns],
                                access=replace(r.access,spend=1),ledger="命中后先花反应与勇气，减到0才以同一反应反击。"))
    if s.cls=="Magus" and s.has("Broken Mirror Jutsu") and not area and sus:
        for r in ordinary:
            e=save([],s.dc,"int",half=False,flat=s.lv+s.stat("int"),offTurn=True,triggerChance=.5)
            extra.append(r.variant(name="Broken Mirror Jutsu／"+r.name,
                 turns=[[*[a for a in tr if i or a.get("actionEconomy")!="bonus"],e] for i,tr in enumerate(r.turns)],
                 access=replace(r.access,spend=1),ledger="首轮附赠施镜影；每道幻象须实际被毁且攻击者智力豁免失败，三轮至多三影。"))
    if s.cls=="Apothecary" and s.has("Bodyguard") and sus and near:
        for r in routes:
            if "Corpsewrought Creature／Slam" not in r.name:continue
            seq=[[*tr,*[dict(e,count=1,offTurn=True,triggerChance=.65) for e in tr if e.get("classCompanion")]] for tr in r.turns]
            extra.append(r.variant(name="Bodyguard／"+r.name,turns=seq))
    if s.cls=="Apothecary" and s.has("The New Flesh") and near and not area:
        for r in routes:
            if "Esoteric Theories／" not in r.name or r.loadout!="施法" or r.access.gear or any(
                s.spells.get(e.get("castSpell"),{}).get("level",0)>0 for tr in r.turns for e in tr):continue
            seq=[];changed=False
            for i,tr in enumerate(r.turns):
                line=[]
                for e in tr:
                    if e.get("actionEconomy")=="bonus":
                        if i:line.append(attack(dice(1,10),s.mod+s.lv,s.pb+s.mod,actionEconomy="bonus"));changed=True
                    else:line.append(e)
                seq.append(line)
            if changed:extra.append(r.variant(name="The New Flesh／"+r.name,turns=seq,access=replace(r.access,spend=1),
                ledger="变身花首轮附赠和真实药剂师位，18级新躯让施法与变身同时合法；只在后来附赠换用变身拳。"))
    if s.cls=="Apothecary" and s.has("Devout Witness") and not near:
        from extension_damage_weapons import opponent
        weak=opponent(s.lv,lane,("fiend","undead"))
        other=opponent(s.lv,lane,("fey","celestial"))
        if other:
            ev=save(dice(4,8),s.dc,"wis",half=False,targets=count,extTargetTypeChance=weak+other,
                    extExorcismAugment=weak/(weak+other))
            extra.append(row("Devout Witness／四种驱逐目标",[[ev]]+[[owner] for _ in range(rounds-1)],30,
                     note="四类各按实物比例；豁免失败后邪魔亡灵总8d8，天界或妖精4d8。"))
    return [*routes,*extra]


def confused(s,lane,t,points,name):
    creature=enemy_weapon(s.lv,lane)
    if not creature:return []
    fail=max(0.,min(1.,(s.dc-t["saves"]["wis"]-1)/20))
    seq=[dict(creature,target=(i+1)%t["count"],offTurn=True,triggerChance=fail) for i in range(t["count"])]
    return [row(name+"／Confusion强制不同敌人互击",[seq],90,1,conc=True,
                note=f"花{points}点，实际豁免失败、身旁有其他敌人时，在该敌自己的回合执行随机近战攻击。没有将这次攻击算入本人单回合爆发。")]
