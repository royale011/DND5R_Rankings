"""Mutually exclusive bonus actions, investments and real caster origins for the fixed multiclass builds."""
from dataclasses import replace
from dpr.resource_matrix.model import Access,Route,attack,auto,dice,proficiency
from .named_weapons import event

def route(sheet,name,turns,reach,*,spend=0,special=0,gear=0,conc=False,kit="职业特性",note="",deploy=""):
    return Route(name,turns,Access(spend,0,gear,0,special),reach,note or "授权于固定生涯的实际职业等级；已支付本回合动作与资源。",
                 kit,boon=sheet.has("Boon of Combat Prowess"),conc=conc,deploy=deploy)

def beams(sheet,rank=0,*,cme=0,hexed=False,disadv=False):
    from dpr.resource_matrix.model import cantrip
    rays=1+rank if rank else cantrip(sheet.lv)
    pool=dice(2,6) if rank else dice(1,10)
    pool+=dice(cme,8)+dice(int(hexed),6)
    name="Scorching Ray" if rank else "Eldritch Blast"
    return attack(pool,0 if rank or not sheet.has("Agonizing Blast (Eldritch Blast)") else sheet.stat("cha"),
                  sheet.pb+sheet.stat("cha"),count=rays,castSpell=name,cantrip=not rank,disadv=disadv,
                  castingSlot=rank,actionEconomy="main spell" if rank else "cantrip")

def barrage(sheet,lane):
    near=lane.startswith("close");sus=lane.endswith("sustained")
    if lane.endswith("aoe") or "Eldritch Blast" not in sheet.known:return []
    c=sheet.raw;s=c["action_economy"];lv=sheet.lv;rounds=3 if sus else 1;out=[]
    valor=s["valor_cantrip_replacement"];magic=s["valor_bonus_weapon_after_action_time_spell"]
    surge=c["resource_pools"].get("action_surge",{}).get("short",0)>0
    pistol=sheet.slug=="Pistolero 中程炮手"
    dist=5 if near else 120
    # Within 15 feet, a ranged weapon at 10 feet does not incur point-blank
    # disadvantage. The caster must still be able to make the actual weapon attack.
    positions=(10,5) if near else (20,60) if pistol and valor else (60,)
    for distance in positions:
        close_in=near and distance==5
        point_blank=close_in and not sheet.has("Spell Sniper")
        suffix=("［近投］" if distance==20 else "［长投］") if not near and pistol and valor else ""
        reach=distance if near else 30 if suffix=="［近投］" else 120
        if near and not close_in:
            w={"name":"Dagger","dice":1,"die":4,"flat":sheet.stat("dex"),"hit":sheet.pb+sheet.stat("dex"),
                "mastery":"","weaponAbility":"dex"}
            weapon=event(sheet,False,weapon=w)
        else:weapon=event(sheet,near)
        if pistol and not near and not sheet.has("Sharpshooter") and distance>30:weapon=dict(weapon,disadv=True)
        def sequence(damage,hexed=False):
            hit=beams(sheet,cme=damage,hexed=hexed,disadv=point_blank)
            w=dict(weapon,dice=weapon["dice"]+dice(damage,8)+dice(int(hexed),6))
            return ([dict(w),hit] if valor else [hit]),w
        for tagged in (False,True) if "Hex" in sheet.known and sheet.pool else (False,):
            main,w=sequence(0,tagged);t=[]
            for i in range(rounds):
                t.append([*main,*([dict(w,actionEconomy="bonus")] if magic and (i or not tagged) else [])])
            out.append(route(sheet,("Pistolero" if pistol else "Eldritch Blast")+"／职业攻击"+("、Hex" if tagged else "")+suffix,t,
                          reach,conc=tagged,note="一次替换只换掉一击，整道魔能爆按总等级射束数结算；首次施放Hex会占掉附赠武器攻击。"))
            if surge:
                z=[[*t[0],*main],*t[1:]]
                out.append(route(sheet,"Action Surge／攻击动作内替换戏法"+suffix,z,reach,spend=1,conc=tagged))
        if not near or not valor or "Conjure Minor Elementals" not in sheet.known:continue
        for spend in (0,1):
            basepool=sheet.budget(sus or not spend)
            for gear in (0,2):
                for warned in (False,True):
                    stock=list(basepool);rank=8 if gear else (stock.pop(0) if stock else 0)
                    if rank<4:continue
                    add=rank-2
                    main,w=sequence(add)
                    for rays in (False,True) if "Scorching Ray" in sheet.known else (False,):
                        for rush in (False,True) if surge and spend else (False,):
                            slots=stock[:];tr=[]
                            for i in range(rounds):
                                bonus=[dict(w,actionEconomy="bonus")] if magic else []
                                if i==0 and not warned:
                                    # The first action is the spell. A real fighter extra
                                    # action may Attack, never cast a second levelled spell.
                                    seq=([*main] if rush else [])+bonus
                                else:
                                    shot=slots[0] if slots and slots[0]>=2 else 0
                                    if rays and shot:
                                        slots.pop(0);seq=[beams(sheet,shot,cme=add,disadv=point_blank)]
                                    else:seq=list(main)
                                    if rush and i==0:seq.extend(main)
                                    seq.extend(bonus)
                                tr.append(seq)
                            out.append(route(sheet,"CME／"+("Scorching Ray" if rays else "Eldritch Blast")+
                                      ("／真实动作如潮" if rush else "")+("／预警" if warned else "／冷启")+("／八环附法武器" if gear else ""),
                                      tr,distance,spend=spend,special=int(warned),gear=gear,conc=True,kit="勇气契刃",
                                      note="CME逐命中仅15尺；启动占前一回合或本回合动作。武器、正常施法与动作如潮的攻击动作分别验算，只有正常施法能用位。"))
    return out

def monk(sheet,lane):
    near=lane.startswith("close");sus=lane.endswith("sustained")
    if lane.endswith("aoe") or not near or sheet.slug!="高速多段攻击猎手":return []
    s=sheet.raw;cap=s["resource_pools"]["martial_arts"];n=3 if sus else 1
    face=cap["die"];main=s["action_economy"]["weapon_attacks_per_Attack"];ki=s["levels"].get("Monk",0)
    draft=event(sheet,True);off=dict(draft,weapon="off",weaponObject="off",weaponType="dagger",flat=0,mastery="",
                                   dice=dice(1,face),usesAbilityDamage=False,actionEconomy="Nick")
    fist=attack(dice(1,face),sheet.stat("dex"),sheet.pb+sheet.stat("dex"),actionEconomy="bonus",attackAbility="dex")
    result=[]
    for marked in (False,True) if "Hunter's Mark" in sheet.known else (False,):
        for flurry in (False,True) if ki>=2 else (False,):
            for pay in (0,1) if flurry else (0,):
                remain=ki if pay else ki//2;turns=[]
                for i in range(n):
                    tr=[dict(draft,count=main)]
                    if s["levels"].get("Ranger",0):tr.append(off)
                    if not marked or i:
                        num=cap["flurry_unarmed"] if flurry and remain else 1
                        if num>1:remain-=1
                        tr.append(dict(fist,count=num))
                    if marked:tr=[dict(e,dice=e["dice"]+dice(1,6)) for e in tr]
                    turns.append(tr)
                result.append(route(sheet,"武器与徒手"+("／实际迅击" if s["levels"].get("Ranger") else "")+
                                    ("／Hunter's Mark" if marked else "")+("／Flurry" if flurry else ""),turns,5,spend=pay,conc=marked))
    return result

def quicken(sheet,lane,spells):
    if sheet.slug!="Sorlock 爆发炮台" or lane.endswith("aoe") or "Eldritch Blast" not in sheet.known:return []
    near=lane.startswith("close");sus=lane.endswith("sustained");n=3 if sus else 1;p=sheet.raw["resource_pools"].get("sorcery_points")
    if not p:return []
    out=[];eb=beams(sheet,disadv=near and not sheet.has("Spell Sniper"))
    for spend in (0,1):
        cnt=(p["long"] if spend else p["long"]//2)//2
        if not cnt:continue
        turns=[[eb,*([dict(eb,actionEconomy="bonus Quickened Spell")] if i<cnt else [])] for i in range(n)]
        out.append(route(sheet,"Quickened Spell／双魔能爆",turns,5 if near else 120,spend=spend))
    for r in spells:
        if r.access.gear or r.access.allies or r.deploy:continue
        stock=p["long"] if r.access.spend else p["long"]//2
        tr=[];real=False
        for line in r.turns:
            used=[e for e in line if e.get("castSpell") and not e.get("cantrip") and not e.get("offTurn") and not e.get("pet")]
            if stock>=2 and used and not any(e.get("actionEconomy")=="bonus" for e in line):
                real=True;stock-=2;tr.append([eb,*[dict(e,actionEconomy="bonus Quickened Spell") if e in used else e for e in line]])
            else:tr.append(line)
        if real:out.append(r.variant(name=r.name+"／瞬发这一道环法＋正常魔能爆",turns=tr,ledger="先将唯一一道用槽法术改作附赠；主动作只能作为戏法魔能爆。"+r.ledger))
    return out

def moon(sheet,lane):
    if sheet.slug!="形态防御游击" or not lane.startswith("close") or lane.endswith("aoe"):return []
    stock=sheet.raw["resource_pools"].get("wild_shape",{});name=stock.get("fixed_form")
    if not name:return []
    level=sheet.raw["levels"]["Druid"];monk_lv=sheet.raw["levels"].get("Monk",0)
    # Selected XMM stat blocks. A single creature's Multiattack is one action;
    # it does not include Monk Extra Attack, which this career never acquires.
    from dpr.resource_matrix.model import read
    import re
    block=next(x for x in read("bestiary/bestiary-xmm.json")["monster"] if x["name"]==name and x["source"]=="XMM")
    pattern={"Dire Wolf":(("Bite",1),),"Saber-Toothed Tiger":(("Rend",2),),"Giant Scorpion":(("Claw",2),("Sting",1)),
             "Elephant":(("Gore",2),),"Giant Crocodile":(("Bite",1),("Tail",1)),"Mammoth":(("Gore",2),)}[name]
    attacks=[];flat=(block["str"]-10)//2
    for move,number in pattern:
        printed=next(e for e in block["action"] if e["name"]==move)["entries"][0]
        b=int(re.search(r"\{@hit (\d+)\}",printed)[1]);pieces=re.findall(r"\{@damage (\d+)d(\d+)(?: \+ (\d+))?\}",printed)
        if not pieces:raise ValueError((name,move,"dice not found"))
        actual=[*sum((dice(int(q),int(d)) for q,d,_ in pieces),[])];plus=sum(int(z or 0) for _,_,z in pieces)
        attacks.append(attack(actual,plus,b,count=number,selfForm=True))
    creature,*extra=attacks
    fist=attack(dice(1,6),flat,creature["bonus"],selfForm=True,actionEconomy="bonus")
    n=3 if lane.endswith("sustained") else 1;out=[]
    buffs=[("",0),*[(s,r) for s,r in (("Fount of Moonlight",4),("Conjure Minor Elementals",4)) if s in sheet.known]]
    for spell,minrank in buffs:
        for spend in (0,1):
            res=sheet.budget(n==3 or not spend);rank=max(res,default=0)
            if rank<minrank:continue
            for warning in (False,True):
                tr=[]
                for i in range(n):
                    if i==0 and spell and not warning:
                        tr.append([]);continue
                    line=[creature,*extra]
                    if monk_lv and (warning or i):
                        k=2 if monk_lv>=2 and spend and i<2 else 1
                        line.append(dict(fist,count=k))
                    if spell:
                        more=dice(2,6) if spell=="Fount of Moonlight" else dice(rank-2,8)
                        line=[dict(e,dice=e["dice"]+more) for e in line]
                    tr.append(line)
                out.append(route(sheet,name+("／"+spell if spell else "")+("／准备" if warning else "／冷启"),tr,5,spend=spend,
                                 special=int(warning),conc=bool(spell),kit="本人武器／形态",note="亲自变形归本体。启用/维持法术、附赠变形与附赠徒手分开，武僧2不授额外攻击。"))
    return out
