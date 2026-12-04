"""Printed damage actions whose cost, target or timing is not encoded by an isolated damage clause."""
from dataclasses import replace
from fractions import Fraction
from functools import cache
from dpr.resource_matrix.model import Access,Route,attack,auto,dice,read,save,targets

DIRECT=frozenset(("Magic Coin","Depth Charge","Brilliant Rage","Kinetic Artistry","Grandfather Paradox",
    "Threatening Presence","The End is Nigh","Sanguine Feast","Bloodstitch","Eternal War Eruption",
    "Light 'Em Up","Shifting the Odds","Intertwined Fate","Petal Dance","Gunfighter Form","Abyssal Rupture",
    "Abyssal Explosion","Technovirus","Magic Missile Savant"))
HITS=frozenset(("Hellfire Claw","Piercing Thorns","Pin Down","Heavenborne","Mark Prey","Witch Hunter's Strike",
    "Priest of Zeal","1st Manifestation","Cleanse with Fire","Venomous Mark","Giga-Missile","Monster Kill"))
MARKS=frozenset(("Doom Song","Visions of Annihilation","Mark of the Heretic"))
STARTS=frozenset(("Inky Shroud","Vascular Corruption Aura","Halo of Spores"))
SPELL_RIDERS=frozenset(("Infusion of Eloquence","Focused Expression","Empowered Psionics"))

@cache
def monster_rate(cr,accepted):
    group=[m for m in read("bestiary/bestiary-xmm.json")["monster"] if m.get("source")=="XMM" and
           (m["cr"].get("cr") if isinstance(m["cr"],dict) else m["cr"])==cr]
    types=[r["type"].get("type") if isinstance(r["type"],dict) else r["type"] for r in group]
    return Fraction(sum(t in accepted for t in types),len(types))

def source_budget(pool,turn,spend,sustained):
    """A fixed pool visits both fights. A lone remaining use is allocated to one of the two."""
    if not sustained and spend:return Fraction(int(turn<pool))
    pair=pool-2*turn
    return Fraction(0) if pair<=0 else Fraction(1,2) if pair==1 else Fraction(1)

def conditional(used,other,p,key):
    if not p:return list(other)
    if p==1:return list(used)
    # The same conditional state covers all related events and all turns in
    # the itinerary. No individual rider rolls a new independent target type.
    if any(e.get("tableFace") for e in (*used,*other)):
        return None
    return [dict(e,tableKey=key,tableSides=p.denominator,tableFace=i+1)
            for i in range(p.denominator) for e in (used if i<p.numerator else other)]

def owner(e):return not any(e.get(x) for x in ("offTurn","deployedActor","simulacrumActor","pet","sourceGrantedActor"))
def weapon(e):return e.get("kind")=="attack" and owner(e) and (e.get("weapon") or e.get("unarmed"))
def unarmed(e):return e.get("unarmed") or e.get("weapon")=="unarmed" or str(e.get("weaponType","")).lower() in ("unarmed","unarmed strike")
def bonus(e):return e.get("actionEconomy") in ("bonus","bonusAction") or e.get("lightAttack")=="bonus"

def single_class_resource(s):return "int" if s.key.startswith("Wizard/Theurgy/") else "wis"

def actions(s,lane,existing):
    from extension_damage_weapons import attack_event
    from extension_damage_spells import fallback
    features={e["name"] for e in s.effects}
    if s.key=="Wizard/Magic Missile Mage/ValdaPlayerPack2" and s.has("Magic Missile Savant"):
        features.add("Magic Missile Savant")
    if not features&DIRECT:return []
    lv=s.lv;near=lane.startswith("close");area=lane.endswith("aoe");sustain=lane.endswith("sustained")
    enemies=targets()[lv,lane]["count"];turns=3 if sustain else 1;out=[]
    normal,_=fallback(s,lane);normal=[] if area else [normal]
    def cast(name,event,reach,stock,*,ba=False,native_class=None,note="",first=0,weapon_hit=False,area_ok=False):
        if name not in features or (reach<=15)!=near or (area and not area_ok):return
        if native_class and native_class!=s.cls:return
        for spend in (0,1):
            seq=[]
            for i in range(turns):
                p=source_budget(stock,i-first,spend,sustain) if stock is not None and i>=first else Fraction(int(i>=first))
                e=dict(event,castFeature=name)
                if ba:
                    e["actionEconomy"]="bonus"
                    before=normal
                else:before=[]
                paid=[*before,e]
                if weapon_hit and (w:=attack_event(s,True)):
                    paid.append(w[2])
                joined=conditional(paid,normal,p,name+" available over two fights")
                if joined is None:break
                seq.append(joined)
            if len(seq)==turns and any(any(e.get("castFeature")==name for e in q) for q in seq):
                out.append(Route(name+"／原文行动",seq,Access(spend),reach,note or name,loadout="原文附赠范围" if ba and area else "职业特性"))
    def sphere(name,dc,stat,n,die,reach,stock,half=True,ba=False,flat=0,note="",first=0):
        cast(name,save(dice(n,die),dc,stat,half=half,flat=flat,targets=enemies),reach,stock,ba=ba,note=note,first=first,area_ok=True)
    cast("Magic Coin",attack(dice(1+(lv>=6)+(lv>=14),12),1,s.pb+s.stat("cha")),60,None,
         note="真实远程法术攻击。命中造成1点钝击及职业等级对应的雷鸣骰。")
    if "Depth Charge" in features and near:
        cast("Depth Charge",save(dice(3,6),8+s.pb+s.stat("str"),"str",targets=enemies),10,None,weapon_hit=not area,area_ok=True,
             note="Ghostwater Dive占一个动作，抵达后10尺范围触发；可在传送前后进行一次攻击。")
    sphere("Kinetic Artistry",s.dc,"dex",1,4,5,s.pb,False,True,s.mod,note="选择附赠疾走的Scorching Whirl，5尺内各一次DEX豁免。")
    sphere("Threatening Presence",8+s.pb+s.stat("con"),"wis",5,6,5,2+int(lv>=15),False,note="听见本人的30尺发散。目标须能听见。")
    sphere("The End is Nigh",s.dc,"wis",6,6,5,1+lv//6,note="以本人为中心30尺，原生每日一次；余次各占六术法点。")
    sphere("Sanguine Feast",s.dc,"con",5,8,5,1+lv//5,note="本人30尺以内可选择多名目标；不默认先前已耗尽血池。")
    sphere("Bloodstitch",s.dc,"dex",3,8,5,min(1,lv//3),note="本人30尺发散；短休一次且需支付三颗真实生命骰或血术骰，伤害没有击杀退款预支。")
    sphere("Eternal War Eruption",s.dc,"cha",8,10,120,1,note="同一次豁免结算4d10黯蚀与4d10光耀；目标只支付一次豁免。")
    sphere("Shifting the Odds",8+s.pb+s.stat("cha"),"dex",4,10,5,1,ba=True,note="本人10尺范围，发动当次附赠动作后才传送。")
    sphere("Light 'Em Up",8+s.pb+s.stat("dex"),"dex",12,6,30,1,ba=True,note="即时掷出的版本射程30尺、半径15尺；延后引爆不扩张初始射程。")
    if "Grandfather Paradox" in features and not area:
        cast("Grandfather Paradox",save(dice(10,6),s.dc,"int"),60,1,note="真实可见或可闻目标用INT豁免，单独的一次长休资源。")
    if "Brilliant Rage" in features:
        sphere("Brilliant Rage",8+s.pb+s.stat("str"),"con",1,12,5,1,ba=True,first=1,
               note="冷启动首轮附赠用于进入狂暴，下一回合可在狂暴中释放。")
    if "Petal Dance" in features and not area:
        cast("Petal Dance",attack(dice(1+(lv>=5)+(lv>=11)+(lv>=17),6),0,s.pb+s.stat("wis")),30,None,
             ba=True,first=1,note="第一回合的附赠和一次荒野形态用于创造花瓣。用后续回合的附赠攻击。")
    if "Abyssal Rupture" in features and not near:
        if not area:cast("Abyssal Rupture",attack(dice(1,8),0,s.pb+s.stat("cha")),30,None,ba=True,
             note="附赠启动固有术法时可立即作一次裂隙攻击；以后每回合继续须付附赠。裂隙中心在30尺内。")
        sphere("Abyssal Rupture",s.dc,"wis",1,4,30,None,False,True,
               note="以固有术法实际启动的裂隙为中心，选恐惧尖叫，10尺范围；与鞭挞互斥。")
    if "Abyssal Explosion" in features and near:
        accepts=1-monster_rate(targets()[lv,lane]["cr"],("fiend",))
        if accepts:
            e=save(dice(8,6),s.dc,"con",half=False,targets=enemies,extTargetTypeChance=float(accepts))
            cast("Abyssal Explosion",e,5,1+lv//7,area_ok=True,note="实际30尺球体的近距可行位置；按本级XMM参照去掉邪魔。额外使用每次须付7术法点。")
    if "Technovirus" in features and near and not area:
        kin=monster_rate(targets()[lv,lane]["cr"],("humanoid",))
        if kin:
            edge=attack([],0,s.pb+s.stat("cha"),castFeature="Technovirus",
                    link={"kind":"save","dice":dice(8,10),"dc":s.dc,"stat":"con","half":True,"targets":1})
            for spend in (0,1):
                # The creature's nature is selected once per encounter.
                event=conditional([edge],normal,kin,"XMM humanoid for Technovirus")
                if event is None:continue
                p=source_budget(1,0,spend,sustain)
                if p!=1:continue
                out.append(Route("Technovirus／人形生物与命中后豁免",[event,*[normal for _ in range(turns-1)]],Access(spend),5,
                    "一次长休。先实际命中符合种类的目标，再投CON。成功半伤。"))
    if "Intertwined Fate" in features and not near and not area:
        for spend in (0,1):
            slots=s.budget(sustain or not spend)
            if not slots:continue
            seq=[[save(dice(slots[i],8),s.dc,"con",castFeature="Intertwined Fate")] if i<len(slots) else normal for i in range(turns)]
            out.append(Route("Intertwined Fate／单目标伤害",seq,Access(spend,allies=1),30,
                "另需第二名实际在30尺内的生物；选择敌人为第一目标。敌人的豁免照常，第二名的治疗另计。"))
    if "Gunfighter Form" in features and not near and not area:
        chosen={e.get("choice") for e in s.effects if e["name"]=="Gunfighter Form"}
        # The printed lifetime choice is exclusive. A fixed sheet with no named
        # form can be split only by its real choice distribution.
        for form in chosen:
            if len(chosen)>1 and (("Sniper" in str(s.person.mode))!=(form=="Sniper")):continue
            if form not in ("Pistoleer","Sniper"):continue
            shots=1+sum(lv>=j for j in (5,11,20))
            n,die,count,reach=(1,6,shots,30) if form=="Pistoleer" else ((1,2,4,6)[shots-1],10,1,120)
            e=attack(dice(n,die),s.stat("dex"),s.pb+s.stat("dex"),count=count,castFeature="Gunfighter Form")
            for surge in (0,1):
                seq=[[dict(e,count=count*(1+int(surge and not i)))] for i in range(turns)]
                out.append(Route("Gunfighter Form／"+form,seq,Access(surge),reach,"独立的原文动作；额外攻击不叠乘。如潮另付。"))
    if s.key=="Wizard/Magic Missile Mage/ValdaPlayerPack2" and s.has("Magic Missile Savant") and not near and not area:
        extra=1+int(lv>=6)+int(lv>=10)+int(lv>=14);key="Magic Missile Savant/extra darts"
        # Retain the original spell's real slot in every already prepared
        # rotation. The extra darts are part of the cast, never a second action.
        for orig in existing:
            tr=[];changed=False
            for turn in orig.turns:
                next_turn=[]
                for e in turn:
                    if e.get("kind")=="auto" and e.get("castSpell")=="Magic Missile" and not e.get("simulacrumActor") and not e.get("missileDarts"):
                        n=sum(d[0] for d in e.get("dice",()) if d[1]==4)
                        if n>=3:
                            e=dict(e,dice=[*e["dice"],*dice(extra,4)],flat=e.get("flat",0)+extra,
                                   missileDarts=n+extra,castSlot=n-2,castFeature=key);changed=True
                    next_turn.append(e)
                tr.append(next_turn)
            if changed:out.append(orig.variant(name=orig.name+"／Magic Missile Savant",turns=tr,
                            ledger=orig.ledger+" 原本法术位，3/6/10/14级另加1/2/3/4枚。能绕过专门阻挡魔法飞弹的效果。"))
        budget=max(1,s.stat("int"));darts=3+extra
        free=auto(dice(darts,4),darts,missileDarts=darts,castSpell="Magic Missile",castSlot=0,freeCast=True,castFeature=key)
        for pay in (0,1):
            seq=[conditional([free],normal,source_budget(budget,i,pay,sustain),"Magic Missile Savant/LR across two fights") for i in range(turns)]
            out.append(Route("Magic Missile Savant／免槽施放",seq,Access(pay),120,
                       "智力调整值次数/长休，短休仅取回1次；这两场无居间短休。用一环的实值，免槽攻击不堵住该回合独立的有槽反应。","施法"))
    return out

def spell_damage(s,lane,existing):
    features={e["name"] for e in s.effects}&SPELL_RIDERS
    if not features:return []
    from extension_damage_weapons import rider
    from dpr.resource_matrix.model import spell_data
    source=spell_data();out=[];sust=lane.endswith("sustained")
    for r in existing:
        if r.deploy or r.access.gear or r.access.allies:continue
        for name in sorted(features):
            is_infusion=name=="Infusion of Eloquence";focus=name=="Focused Expression";psion=name=="Empowered Psionics"
            for pay in (r.access.spend,1) if is_infusion else (r.access.spend,):
                cap=(s.pb//2 if not pay or sust else s.pb) if is_infusion else len(r.turns)
                tr=[];change=False;spent=0
                for turn in r.turns:
                    group=[];applied=False;spells=set()
                    for e in turn:
                        n=e.get("castSpell") or ""
                        if not n and not focus or not owner(e) or e.get("kind") not in ("attack","auto","save") or spent>=cap:
                            group.append(e);continue
                        if not e.get("dice") and not e.get("flat",0)>0 and not e.get("onceBonus"):
                            group.append(e);continue
                        if psion:
                            types=source.get(n,({},()))[0].get("damageInflict",())
                            if not (set(types)&{"psychic","force"}):group.append(e);continue
                        if is_infusion and n in spells:
                            # Secondary damage events from the same spell do not
                            # pay another use; previously wounded targets get one bonus.
                            group.append(e);continue
                        if not is_infusion and applied and e["kind"]!="attack":group.append(e);continue
                        flat=s.pb if is_infusion else max(0,s.stat("int")) if psion else 0
                        dice_bonus=dice(1,6) if focus else []
                        if e["kind"]=="attack":
                            # Sharing this key across the attacks of one spell
                            # allows a later ray to hit when the initial ray misses.
                            e=rider(e,name,dice_bonus,flat=flat,crit=focus,eachHit=False)
                            group.append(e)
                        elif e["kind"]=="auto" or e.get("half") and sum(x[0]*(x[2] if len(x)>2 else 1) for x in e.get("dice",()))+e.get("flat",0)>=2:
                            count=e.get("targets",1) if is_infusion else 1
                            group.extend((e,auto(dice_bonus,flat,targets=count,castFeature=name)))
                        elif e["kind"]=="save" and not e.get("half"):
                            if is_infusion:e=dict(e,flat=e.get("flat",0)+flat)
                            else:
                                # One declared first target, sharing its actual save.
                                extra=dice_bonus or [[flat,1,1]]
                                e=dict(e,firstFailExtra=[*e.get("firstFailExtra",[]),*extra])
                            group.append(e)
                        else:group.append(e);continue
                        change=True;applied=True;spells.add(n)
                    if applied:spent+=1
                    tr.append(group)
                if change:
                    out.append(r.variant(name=r.name+"／"+name,turns=tr,access=replace(r.access,spend=pay),
                        ledger=r.ledger+" "+name+"：按原命中或豁免触发，同一法术的多束攻击共享次数。"))
    return out

def hit_options(s,lane,existing):
    from extension_damage_weapons import rider
    f={e["name"] for e in s.effects}&HITS
    if not f:return []
    lv=s.lv;near=lane.startswith("close");sustain=lane.endswith("sustained");area=lane.endswith("aoe")
    prime=single_class_resource(s);mod=max(1,s.stat(prime))
    out=[]
    for r in existing:
        if r.deploy or r.access.gear or r.access.allies:continue
        for key in sorted(f):
            if area and key not in ("Giga-Missile",):continue
            # Uses bought after this hit share a named charge across both weapons.
            # A persistent effect's triggering attack roll remains the critical roll.
            pools=[(r.access.spend,None)]
            if key in ("Witch Hunter's Strike","Priest of Zeal","Cleanse with Fire","Giga-Missile"):
                n=(mod+s.pb if key=="Cleanse with Fire" else 1 if key=="Giga-Missile" else mod)
                pools=[(pay,n if pay and not sustain else n//2) for pay in (r.access.spend,1)]
                if key=="Giga-Missile":
                    casts=[e for t in r.turns for e in t if e.get("castSpell")]
                    if casts and all(e.get("kind")=="auto" and e.get("castSpell")=="Magic Missile" for e in casts):
                        ranks=[e.get("castSlot",sum(p[0] for p in e.get("dice",()) if p[1]==4)-2) for e in casts]
                        pools=[(pay,cap+max(0,sum(k>=6 for k in s.budget(sustain or not pay))-sum(k>=6 for k in ranks))) for pay,cap in pools]
            for payment,cap in pools:
                if cap==0:continue
                seq=[];changed=False;uses=0;gate=Fraction(1)
                for i,turn in enumerate(r.turns):
                    t=[];extra=None
                    for event in turn:
                        e=event;is_weapon=weapon(event);is_unarmed=unarmed(event)
                        if not owner(e):t.append(e);continue
                        starts_bonus=key in ("Mark Prey","Venomous Mark","1st Manifestation") and (i==0 or key=="1st Manifestation")
                        if starts_bonus and bonus(e):continue
                        if key=="Priest of Zeal" and any(bonus(x) for x in turn):
                            if bonus(e):continue
                        if key=="Hellfire Claw" and is_weapon and not is_unarmed and near and not r.conc and not any(x.get("castSpell") for x in turn):
                            e=rider(e,key,dice(1,6),crit=True)
                        elif key in ("Piercing Thorns","Pin Down","Monster Kill") and is_weapon and (not is_unarmed or key=="Pin Down"):
                            n=10 if key=="Monster Kill" else 8 if key=="Pin Down" and lv>=11 else 6
                            e=rider(e,key,dice(1,n),crit=True)
                            if key=="Monster Kill":
                                gate=monster_rate(targets()[lv,lane]["cr"],("aberration","dragon","fey","fiend","monstrosity","ooze","undead"))
                        elif key=="Heavenborne" and is_weapon and is_unarmed:
                            e=dict(e,dice=[*e["dice"],*dice(1,4)])
                        elif key=="Mark Prey" and is_weapon and not is_unarmed:
                            e=dict(e,dice=[*e["dice"],*dice(1,6)])
                        elif key=="Venomous Mark" and e.get("kind")=="attack" and not is_weapon and (e.get("castSpell") or e.get("cantrip")):
                            e=rider(e,key,dice(1,6),crit=True)
                        elif key=="1st Manifestation" and is_weapon and not is_unarmed:
                            e=rider(e,key,dice(2+sum(lv>=n for n in (5,11,17)),4),crit=True)
                        elif key=="Witch Hunter's Strike" and is_weapon:
                            e=rider(e,key,dice(1+(lv>=14),8),crit=True,eachHit=True,charges=cap)
                        elif key=="Cleanse with Fire" and e["kind"]=="attack" and (is_weapon or e.get("cantrip")):
                            e=rider(e,key,dice(1,8),crit=True,eachHit=True,charges=cap)
                        elif key=="Priest of Zeal" and is_weapon and not is_unarmed and e.get("weapon")=="main" and uses<cap and not e.get("castSpell") and not e.get("cantrip"):
                            extra=dict(e,count=1,actionEconomy="bonus",castFeature=key)
                        elif key=="Giga-Missile" and e["kind"]=="auto" and e.get("castSpell")=="Magic Missile" and uses<cap:
                            # A Magic Missile event's original flat is one per
                            # projectile; other addends may be present on some variants.
                            darts=e.get("missileDarts",sum(p[0] for p in e.get("dice",()) if p[1]==4))
                            if darts:
                                e=dict(e,flat=e.get("flat",0)+max(1,s.stat("int"))*darts);uses+=1
                        if e is not event:changed=True
                        t.append(e)
                    if extra:t.append(extra);uses+=1;changed=True
                    if gate!=1 and changed:
                        t=conditional(t,turn,gate,key+"/XMM target family")
                        if t is None:break
                    seq.append(t)
                if changed and len(seq)==len(r.turns):
                    reach=min(r.reach,30 if key=="Venomous Mark" else 90) if key in ("Mark Prey","Venomous Mark") else r.reach
                    note=r.ledger+" "+key+"：保留本次命中、附赠、本人回合与实际可用次数。"
                    if key=="Monster Kill":note+=f" 同CR的XMM适用目标占{gate}，整场沿用同一目标。"
                    out.append(r.variant(name=r.name+"／"+key,turns=seq,reach=reach,ledger=note,
                                         access=replace(r.access,spend=max(r.access.spend,payment))))
    return out

def marked_attacks(s,lane,existing):
    from extension_damage_weapons import attack_event
    names={e["name"] for e in s.effects}&MARKS
    if not names or lane.endswith("aoe"):return []
    near=lane.startswith("close");sustain=lane.endswith("sustained");out=[]
    for name in sorted(names):
        for original in existing:
            # Do not double-pay a second bonus-action spell or a second Channel
            # option on launch. Ordinary attacks/cantrips and later real repeats
            # are enough to expose this feature's independent route.
            if original.conc or original.deploy or original.access.spend or original.access.allies or original.access.gear:continue
            if name=="Mark of the Heretic" and original.reach>30 and not near:reach=30
            else:reach=min(original.reach,120)
            channels=(1+(s.lv>=6)+(s.lv>=18)) if s.key.startswith("Wizard/Theurgy/") else (2+(s.lv>=6)+(s.lv>=18)) if s.cls=="Cleric" else 2+(s.lv>=11)
            pool=max(1,s.stat(single_class_resource(s))) if name=="Visions of Annihilation" else channels
            for spend in (0,1):
                seq=[];changed=False
                for i,turn in enumerate(original.turns):
                    repeat=name=="Visions of Annihilation"
                    p=source_budget(pool,i if repeat else 0,spend,sustain)
                    tr=[]
                    for e in turn:
                        if (i==0 or repeat) and bonus(e):continue
                        if e.get("kind")=="attack" and owner(e) and (name!="Mark of the Heretic" or weapon(e)):
                            e=dict(e,edge=True) if repeat else dict(e,crit=min(e.get("crit",20),19));changed=True
                        tr.append(e)
                    if sustain and near and name=="Mark of the Heretic" and (w:=attack_event(s,True)):
                        tr.append(dict(w[2],offTurn=True,actionEconomy="reaction",crit=19))
                    line=conditional(tr,turn,p,name+" activation over two battles")
                    if line is None:break
                    seq.append(line)
                if changed and len(seq)==len(original.turns):
                    out.append(original.variant(name=original.name+"／"+name,turns=seq,reach=reach,access=replace(original.access,spend=spend),
                       ledger=original.ledger+" "+name+"：在实距内标记同一生物，占所需附赠和引导或每日次数；目标回合反应仅入持续。"))
    return out

def foe_turn(s,lane,existing):
    features={e["name"] for e in s.effects}&STARTS
    if not features or not lane.endswith("sustained"):return []
    from extension_damage_spells import fallback
    near=lane.startswith("close");backup,_=fallback(s,lane);out=[]
    if "Halo of Spores" in features and near:
        n=4+2*sum(s.lv>=i for i in (6,10,14));e=save(dice(1,n),s.dc,"con",half=False,
                                                  offTurn=True,actionEconomy="reaction",castFeature="Halo of Spores")
        for row in existing:
            if row.deploy or any(y.get("offTurn") or y.get("actionEconomy")=="reaction" for t in row.turns for y in t):continue
            out.append(row.variant(name=row.name+"／Halo of Spores",turns=[[*t,e] for t in row.turns],
                reach=min(row.reach,10),ledger=row.ledger+" 同一存活近距目标的真实回合开始时，付本人反应，CON失败才造成伤害。"))
    if "Inky Shroud" in features and not near:
        e=auto(dice(2,10),offTurn=True,castFeature="Inky Shroud")
        for spend in (0,1):
            p=source_budget(1,0,spend,True)
            seq=[conditional(([e] if i==0 else [backup,e]),[backup],p,"Inky Shroud free cast in this fight") for i in range(3)]
            out.append(Route("Inky Shroud／免费黑暗术",seq,Access(spend),60,
                "主动作施放免费黑暗术并专注。该角色可视，只有仍在暗区的目标在它自己的回合开始时触发；普通法术位版本没有附伤。",
                "施法",conc=True))
    if "Vascular Corruption Aura" in features and near:
        # Here only the printed target families with affirmative organic blood
        # are claimed. Constructs, undead and elementals never receive a free trigger.
        eligible=monster_rate(targets()[s.lv,lane]["cr"],("beast","dragon","giant","humanoid"))
        if eligible:
            e=auto(dice(3,6),offTurn=True,castFeature="Vascular Corruption Aura")
            seq=[conditional(([e] if i==0 else [backup,e]),[backup],eligible,"organic target at start of its turn") for i in range(3)]
            out.append(Route("Vascular Corruption Aura／真实有血敌人",seq,Access(1),5,
                "主动作展开，30尺内敌人在自己回合开始触发。使用后需要休息，只收有肯定血液依据的XMM生物。","职业特性"))
    return out
