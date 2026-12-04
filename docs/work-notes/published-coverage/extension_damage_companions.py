"""Read printed bodies and put only their real actions into the correct owner's window."""
from functools import cache
import re
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import Access,Route,attack,auto,dice,save,targets
from extension_damage_features import row
from extension_damage_weapons import rider,attack_event
from extension_damage_spells import fallback
from source_actions_companions import eligible,companion_choice,profile,limits
from library import plain


@cache
def body_actions(level,name,source):
    _,r,_,cr,_=eligible(level)[name,source];chosen=profile(level,name,source)
    printed=[a for a in r.get("action",[]) if a["name"] in chosen["physicalActions"]]
    multi=next((plain(a.get("entries",[])) for a in printed if a["name"]=="Multiattack"),"")
    out=[]
    for a in printed:
        desc=str(a.get("entries",[]));hit=re.search(r'\{@hit ([+-]?\d+)',desc)
        roll=re.search(r'\{@damage (\d+)d(\d+)(?:\s*([+-])\s*(\d+))?',desc)
        fixed=re.search(r'\{@h\}\s*(\d+)\s+',desc)
        if not hit or not (roll or fixed):continue
        rng=re.search(r'range (\d+)(?:/(\d+))?',desc,re.I);reach=re.search(r'reach (\d+)',desc,re.I)
        if roll:pool=dice(int(roll[1]),int(roll[2]));flat=(-1 if roll[3]=="-" else 1)*int(roll[4] or 0)
        else:pool=[];flat=int(fixed[1])
        extra=0
        if multi and level>=5:
            rx=re.search(r"makes (two|three|four|\d+) "+re.escape(a["name"]),multi,re.I)
            if rx:extra={"two":2,"three":3,"four":4}.get(rx[1].lower(),int(rx[1]) if rx[1].isdigit() else 1)-1
        pb0=2+max(0,(int(cr)-1)//4)
        event=attack(pool,flat,int(hit[1])+chosen["PB"]-pb0,count=1+extra,pet=True,deployedActor=True,classCompanion=True)
        if reach:out.append((a["name"],int(reach[1]),event))
        if rng:
            out.append((a["name"],int(rng[1]),event))
            if int(rng[1])<60<=int(rng[2] or rng[1]):out.append((a["name"]+"／远射",int(rng[2]),dict(event,longThrowDisadv=True)))
    return tuple(out)


def pet_range(event,reach,near):
    return reach<=15 if near else reach>15


def companion_turn(s,lane,routes):
    near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained")
    target=targets()[s.lv,lane];n=3 if sus else 1;out=[];g=s.lv
    if s.cls=="Tamer":
        if lane.endswith("burst"):return []
        pet,src=companion_choice(g,s.person.mode);actions=body_actions(g,pet,src)
        actor=[(name,reach,e) for name,reach,e in actions if pet_range(e,reach,near)]
        selected=[r for r in routes if not r.deploy and not r.portable_area and not (r.access.gear or r.access.allies) and
                  all(not any(e.get("pet") for e in t) for t in r.turns)]
        owners=[]
        for spent in (0,1):
            rs=[r for r in selected if r.access.spend==spent and r.occupied and r.loadout not in ("形态","独立物品")]
            if rs:owners.append(max(rs,key=lambda r:engine.rough(r,target)))
        owners.append(row("保留主动作",[[] for _ in range(n)],5 if near else 120))
        if s.has("Infuse") or s.has("Life Hack") or s.has("Augment"):
            face=4+2*sum(g>=l for l in (6,10,14))
            key="Infuse" if s.has("Infuse") else "Life Hack" if s.has("Life Hack") else "Decaying Touch"
            if key!="Decaying Touch" or g>=4:
                actor=[(name,reach,rider(e,key,dice(2 if key=="Decaying Touch" and g>=17 else 1,
                        face if key!="Decaying Touch" else 8))) for name,reach,e in actor]
        for name,reach,e in actor:
            if area:continue
            for owner in owners:
                for prepared in (True,False):
                    seq=[]
                    for i,turn in enumerate(owner.turns):
                        own=([] if i==0 and not prepared else [a for a in turn if a.get("actionEconomy")!="bonus"])
                        seq.append([*own,e])
                    out.append(row(owner.name+"＋"+pet+"／"+name+("（在场）" if prepared else "（召出）"),seq,min(reach,owner.reach),
                        access=owner.access,deploy="ext_pet" if prepared else "",kit="驯兽同伴",
                        note="持印容器；召出耗本人主动作，入场后每次另付附赠命令，怪物在自己回合动作。"))
                    if s.has("Companion Surge I"):
                        doubled=[[*tr,e] if i<(2 if s.has("Companion Surge II") else 1) else tr for i,tr in enumerate(seq)]
                        out.append(out[-1].variant(name="Companion Surge／"+out[-1].name,turns=doubled))
                    if prepared and s.has("Aura of Undeath") and near:
                        blast=save(dice(4,8),s.dc,"con",half=False,pet=True,deployedActor=True,classCompanion=True)
                        out.append(row("Aura of Undeath／"+name,[[e,blast] if i==0 else [*turn,blast] for i,turn in enumerate(seq)],
                            reach,1,deploy="ext_pet",note="本人首轮主动作强化，附赠发令。亡灵光环由同伴在自己的回合用附赠发动。"))
                    if not prepared and s.has("Animate Dead I"):
                        animated=attack(dice(1,6),3,5,pet=True,deployedActor=True,classCompanion=True)
                        if s.has("Animate Dead II") and near:animated=attack(dice(3,8),3,5,pet=True,deployedActor=True,classCompanion=True)
                        if not s.has("Animate Dead II") or near:
                            out.append(row("Animate Dead／"+name,[[*turn,animated] for turn in seq],
                                         min(reach,5 if near else 80),access=owner.access,deploy="ext_remains",
                                         note="部署一具可用遗骸，一分钟、每天一次。与同伴同令，骨骸和食尸鬼均用实物攻击。"))
        if s.has("Combo") and not area:
            pair=[]
            for mode in [s.person.mode,*[v for v in ("作战","侦察","支援") if v!=s.person.mode]]:
                who,book=companion_choice(g,mode)
                legal=[v for v in body_actions(g,who,book) if pet_range(v[2],v[1],near)]
                if not legal or (who,book) in [a[0] for a in pair]:continue
                choice=max(legal,key=lambda v:engine.rough(Route(v[0],[[v[2]]],reach=v[1]),target))
                pair.append(((who,book),choice[1],dict(choice[2],edge=True)))
                if len(pair)==2:break
            if len(pair)==2:
                a,b=pair;own,_=fallback(s,lane)
                out.append(row("Combo／双容器双指令",[[a[2],b[2]],*[[own,a[2],b[2]] for _ in range(n-1)]],
                    min(a[1],b[1]),1,deploy="ext_pet",note="第一只已在场，动作召第二只，附赠同时命令二者；优势只针对同一只目标。"))
        if s.has("Elemental Discharge I") and (not near or area):
            # Tamer fixes an infusion type at the rest. Fire in the combat
            # cohort; water/cold and lightning in the support/recon cohorts.
            mode=s.person.mode
            opts={"作战":("火","dex",6,6,25),"支援":("寒","con",4,8,10),"侦察":("雷","dex",4,6,30)}
            label,stat,num,side,reach=opts[mode]
            if (reach<=15)==near:
                ev=save(dice(num,side),s.dc,stat,targets=target["count"],pet=True,deployedActor=True,classCompanion=True)
                out.append(row("Elemental Discharge／"+label,[[ev]],reach,1,deploy="ext_pet",kit="附赠范围" if area else "驯兽同伴",
                        note="同伴用自己的动作，本人用附赠命令；该次充能另作比较。") if not sus else
                           row("Elemental Discharge／"+label,[[ev],*[([actor[0][2]] if actor else []) for _ in range(2)]],reach,1,deploy="ext_pet"))
        if s.has("Adrenal Overload") and near:
            e=attack(dice(3,6),6,s.pb+6,count=3,pet=True,deployedActor=True,classCompanion=True)
            if not area:out.append(row("Adrenal Overload／三击",[[e] for _ in range(n)],5,1,deploy="ext_pet",
                           note="真实一次强化、受训同伴动作。分钟结束后的虚弱留在持续限制内。"))
        if s.has("Summon the Horde"):
            actions=[]
            for mode in ("侦察","作战","支援"):
                who,book=companion_choice(g,mode)
                legal=[v for v in body_actions(g,who,book) if pet_range(v[2],v[1],near)]
                if legal:actions.append(max(legal,key=lambda x:engine.rough(Route(x[0],[[x[2]]],reach=x[1]),target)))
            if actions and len({(v[0],v[1]) for v in actions})==len(actions):
                paid=[dict(v[2],target=i%target["count"]) for i,v in enumerate(actions)]
                if not area or len({e["target"] for e in paid})>1:
                    out.append(row("Summon the Horde／三个已登记容器",[[]]+[paid,paid],min(v[1] for v in actions),1,
                        note="首轮主动作召三只；随后两轮主动作全部发令，耗每日一次。") if sus or area else
                        row("Summon the Horde／已召", [paid],min(v[1] for v in actions),1,access=Access(1,special=1)))
    elif s.has("Brawler's Best Friend") and near and not area:
        con=s.stat("con");pet=attack(dice(2,4),2+con,s.pb+con,pet=True,deployedActor=True,ownTurn=True,classCompanion=True)
        for r in [r for r in routes if r.loadout=="徒手" and not r.conc and not r.access.gear]:
            seq=[[*(e for e in t if e.get("actionEconomy")!="bonus"),pet] for t in r.turns]
            out.append(r.variant(name=r.name+"／附赠命猎犬撕咬",turns=seq))
            if s.has("Coordinated Attack"):
                tr=[]
                for tt in r.turns:
                    first=tt[0];used=dict(first,count=1,edge=True,dice=first["dice"]+dice(3,4))
                    tr.append([used,*([dict(first,count=first["count"]-1)] if first.get("count",1)>1 else []),*tt[1:]])
                out.append(r.variant(name="犬的反应夹击／"+r.name,turns=tr,ledger=r.ledger+"猎犬在敌人5尺内，实际花费猎犬反应给一次攻击优势与3d4。"))
    elif s.has("Companion's Bond") and near:
        # The actual retained wolf has one Bite with its own initiative;
        # the extra reaction at 5 is specifically on the ranger's turn.
        e=attack(dice(2,4),2+s.pb,s.pb+2,pet=True,deployedActor=True,npcId="bonded-wolf",npcInitiative=2,
                 ownerInitiative=s.stat("dex"),conditionalEdge=.65,edgeKey="wolf-pack")
        owner,_=fallback(s,lane)
        if not area:
            reaction=dict(e,ownerTurnReaction=True,ownTurn=True);reaction.pop("npcInitiative");reaction.pop("npcId")
            seq=[[owner,*([reaction] if s.has("Coordinated Attack") else []),*([e] if sus else [])] for _ in range(n)]
            out.append(row("野兽盟会／狼咬与协同反应",seq,5,note="独立先攻的撕咬只进入持续；5级后的主人回合协同另付狼的反应。"))
        elif s.has("Storm of Claw and Fangs"):
            out.append(row("Storm of Claw and Fangs",[[dict(e,target=i) for i in range(target["count"])]],5,
                     deploy="cleave_pair5",occupied=0.,unit_opportunity=engine.rough(Route("同目标狼咬",[[e]]),dict(target,count=1))))
    elif s.has("Corpsewrought Creature") and near and not area:
        if lane.endswith("burst"):return []
        e=attack(dice(2 if s.has("I Can't Stop The Monster I Created") else 1,8),4,4+s.pb,
                 count=2 if s.has("Berserk Fury") else 1,pet=True,deployedActor=True,classCompanion=True)
        owner,_=fallback(s,lane)
        out.append(row("Corpsewrought Creature／Slam",[[owner,e] for _ in range(n)],5,note="实际命令活体造物使用Slam，14级后按印本两击。"))
    return out
