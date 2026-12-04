"""Legal weapon and unarmed sequences. An attack, a hand and an auxiliary action are explicit."""
from functools import cache
import math
import re
from dpr.resource_matrix.model import Access,Route,attack,dice,save,targets
from dpr.resource_matrix.drops import match_cr
from extension_damage_sources import Sheet
from parity_profiles import profile,PUG_WEAPONS
from books import assets
from library import plain


@cache
def opponent(level,lane,types=(),caster=False):
    rows=match_cr(targets()[level,lane]["cr"])
    def eligible(r):
        kind=r.get("type","");kind=kind.get("type") if isinstance(kind,dict) else kind
        return (not types or kind in types) and (not caster or bool(r.get("spellcasting")))
    return sum(map(eligible,rows))/len(rows)


def amount(s,d):
    if isinstance(d,(int,float)):return [],int(d)
    st=str(d or "").replace(" ","").lower()
    if st in ("str","dex","con","int","wis","cha"):return [],s.stat(st)
    if st in ("prime","max1prime"):return [],s.mod
    if st=="pb":return [],s.pb
    if st.startswith("table:"):
        from casting_book import base_subject,raw_table
        from body_pools import dice_value
        n,face=dice_value(raw_table(base_subject(s.cls),s.lv,str(d).partition(":")[2]))
        return dice(n,face) if n and face else [],0
    pool=[];flat=0
    for part in st.split("+"):
        match=re.fullmatch(r"(\d*)d(\d+)",part)
        if match:pool+=dice(int(match[1] or 1),int(match[2]))
        elif part in ("str","dex","con","int","wis","cha"):flat+=s.stat(part)
        elif part in ("prime","max1prime"):flat+=s.mod
        elif part.isdigit():flat+=int(part)
        elif part:return [],0
    return pool,flat


def rider(event,key,pool,flat=0,**kw):
    if not pool and not flat:return event
    v=event.get("onceBonus",[]);v=[v] if isinstance(v,dict) else list(v)
    return dict(event,onceBonus=[*v,dict(key=key,dice=pool,flat=flat,**kw)])


def attack_event(s,near):
    w=s.printed_weapons[near]
    if not w or not w.get("range") or not w.get("dice"):return None
    name=w["name"];unarmed=w.get("unarmed",False) or name in ("Fisticuffs","Unarmed Strike","Bite","Radiant Flame")
    stat=s.stat(w["weaponAbility"]) if w.get("weaponAbility") else s.stat("str") if near and s.cls in ("Pugilist","Champion","Captain","Illrigger") or w.get("thrown") and s.cls=="Illrigger" else s.stat("dex")
    if s.cls=="Illrigger" and near and profile(s.person)["mastery"]=="Lies":stat=s.stat("cha")
    pool=dice(w["dice"],w["die"])+(dice(1,w["bonusDie"]) if w.get("bonusDie") else [])
    e=attack(pool,w["flat"],w["hit"],crit=w.get("crit",20),edge=w.get("edge",0)>0,
             actionEconomy="attack",weaponAbilityMod=stat,attackAbility="str" if stat==s.stat("str") and near else "dex",
             usesAbilityDamage=True,weaponSheet=s.person.mode or s.cls)
    if not unarmed:e.update(weapon="main",weaponObject="main",weaponType=name.casefold())
    if w.get("edge",0)<0:e["disadv"]=True
    if w.get("mastery")=="Vex":e["mastery"]="vex"
    if w.get("packTactics"):e.update(conditionalEdge=.65,edgeKey="pack-ally")
    if w.get("overkill"):e["dice"]+=dice(1,8)
    return name,w["range"],e


def native_mods(s,near,lane,e):
    if s.cls=="Monster Hunter" and s.lv>=6:
        types=("undead","fiend","monstrosity")+(("dragon",) if s.lv>=13 else ())
        e.update(extFavored=opponent(s.lv,lane,types),extFavoredCrit=18 if s.lv>=20 else 19)
        if s.lv>=20:e["extGrave"]=max(1,s.stat("int"))
    if s.cls=="Illrigger" and s.lv>=11:e["dice"]+=dice(1,8)
    if s.cls=="Gunslinger" and not near and s.has("Headshot"):e["extHead"]=1
    if s.cls in ("Treasure Hunter","Messenger") and s.data.get("sneak"):
        n,face=s.data["sneak"]
        if n:e.update(first=dice(n,face),sneakAdv=True)
    if s.cls=="Expert Sidekick" and s.lv>=6:
        e=rider(e,"Coordinated Strike",dice(2,6),chance=.65)
    if s.cls=="Ranger (Revised)":
        e.update(extCreatureChance=opponent(s.lv,lane,("humanoid","fiend") if s.lv>=6 else ("humanoid",)),
                 extCreatureFlat=4 if s.lv>=6 else 2)
    return e


def ordinary_rows(s,lane):
    near=lane.startswith("close");sustained=lane.endswith("sustained");nround=3 if sustained else 1
    if lane.endswith("aoe"):return []
    base=attack_event(s,near)
    if not base:return []
    name,reach,e=base;e=native_mods(s,near,lane,e)
    if s.cls=="Pugilist" and near and e.get("weaponObject"):
        # The separately acquired enchantment is offered with a gear gate below.
        w=s.printed_weapons[near];bonus=PUG_WEAPONS.get(name,(0,0,0))[2]
        e=dict(e,flat=e["flat"]-bonus,bonus=e["bonus"]-bonus);name="普通拳套"
    count=s.person.attacks
    e=dict(e,count=count)
    if not near and (e.get("weaponType")=="light crossbow" or s.printed_weapons[False].get("loading")):e["count"]=1
    kit="徒手" if e.get("weapon") is None else "单手盾" if near else "弓"
    out=[]
    def put(label,turns,**kw):
        out.append(Route(label,turns,kw.pop("access",Access()),reach,kw.pop("ledger","本职主动作，逐击结算。"),kit,**kw))
    def sequence(event):return [[dict(event)] for _ in range(nround)]
    if s.arm=="heavy" and near:
        if s.has("Fighting Style"):e["dice"]=[[n,d,3] for n,d,*_ in e["dice"]]
        if s.lv>=4:e["flat"]+=s.pb
    if s.arm=="dual" and near:
        off=dict(e,weapon="off",weaponObject="off",weaponType="scimitar",mastery="",count=1,actionEconomy="attack",
                 usesAbilityDamage=s.has("Fighting Style"),flat=s.stat("dex") if s.has("Fighting Style") else 0)
        if s.lv>=4:
            bonus=dict(off,actionEconomy="bonus")
            put(name+"＋迅击弯刀＋双持客",[[e,off,bonus] for _ in range(nround)])
        else:put(name+"＋迅击弯刀",[[e,off] for _ in range(nround)])
    put(name,sequence(e))
    if s.cls=="Blood Hunter" and s.lv>=2:
        q=profile(s.person);hemo=s.data["hemo"]
        fixed=near==q["primaryNear"]
        empowered=dict(e,extHemo=hemo,extHemoMaster=s.lv>=20,extFiendRite=s.subject.branch=="The Fiend")
        # A held bow carries the rite. Nonreturning thrown daggers are different
        # objects and receive no free transfer from the one imbued weapon.
        if e.get("weaponType") in ("dagger","javelin") and not near:
            turns=[[dict(empowered,count=1),*( [dict(e,count=e["count"]-1)] if e["count"]>1 else [])],*sequence(e)[1:]]
        else:turns=sequence(empowered)
        put(name+"／猩红仪式",turns,ledger="持该实物启动，承受一枚血术骰坏死伤害，直到下次休息。非预定主武器须用当轮附赠启动。")
        if "Blood Curse of the Marked" in q["curses"] and fixed:
            start=dict(empowered,extHemo=hemo,extDoubleHemo=True)
            if s.subject.branch=="The Hexblade":start=rider(start,"Rite Focus: The Hexblade",[],s.pb)
            put(name+"／血印咒与猩红仪式",[[start],*turns[1:]],access=Access(1),
                ledger="另付附赠与一次血咒；该回合伤害生效，事先已在这件主武器上开仪式。")
    if s.cls=="Illrigger":
        pool=s.data["seals"];n,face=s.data["sealDice"]
        for spend in (0,1):
            if reach>30 and not near:continue
            seal=rider(e,"Baleful Interdict",dice(n,face),crit=False,charges=pool)
            put(name+"／命中时敷印并焚印",sequence(seal),access=Access(spend),ledger="30尺内每回合至多一枚，焚印独立造成伤害，不加倍重击骰。")
            if s.lv>=17 and spend:
                power=dict(seal,dice=seal["dice"]+dice(1,8))
                put(name+"／炼狱威仪＋焚印",sequence(power),access=Access(1),ledger="首轮附赠行动，10分钟，一日一次。")
    if s.cls=="Pugilist" and near:out+=pugilist(s,lane,e)
    if not near and reach<60<=s.printed_weapons[False].get("longRange",0):
        picked=[]
        for route in out:
            picked.append(route.variant(name=route.name+"［近投］"))
            if "焚印" in route.name:continue
            tr=[[dict(e,longThrowDisadv=True) if e.get("weapon") else e for e in turn] for turn in route.turns]
            picked.append(route.variant(name=route.name+"［长投］",reach=s.printed_weapons[False]["longRange"],turns=tr))
        out=picked
    return out


def trained_area(s,lane):
    if s.arm!="heavy" or lane!="close_aoe":return []
    from dpr.cleave import cleave_route
    w=s.printed_weapons[True]
    if w.get("mastery")!="Cleave":return []
    a=attack_event(s,True)
    if not a:return []
    _,reach,e=a;e=native_mods(s,True,lane,e);mod=s.stat("str")
    if s.has("Fighting Style"):e["dice"]=[[n,d,3] for n,d,*_ in e["dice"]]
    if s.lv>=4:e["flat"]+=s.pb
    label="已训长戟／横扫"
    return [cleave_route(label,e,mod,s.person.attacks,reach,weapon="Halberd",tags=("cleave_pair10",),
             ledger="角色固定持有并精通长戟。首敌与次敌相邻且都在十尺触及内，首击命中后另掷攻击。")]


def pugilist(s,lane,ordinary):
    sus=lane.endswith("sustained");rounds=3 if sus else 1
    pool=s.data.get("moxie",0);main=dict(ordinary);main.pop("weapon",None)
    main.pop("weaponObject",None);main.pop("weaponType",None)
    fist=dict(main,actionEconomy="bonus",count=1);fist["flat"]=s.stat("str");fist["bonus"]=s.pb+s.stat("str")
    if s.lv>=9:
        main=rider(main,"School of Hard Knocks",dice(1,12));fist=rider(fist,"School of Hard Knocks",dice(1,12))
    gear=[("徒手",main,Access())]
    if s.person.mode=="拳套进攻":
        printed=assets(s.subject.book,"item")
        rare={"uncommon":1,"rare":2,"very rare":3,"legendary":4}
        for name,(_,trigger,enhancement) in PUG_WEAPONS.items():
            item=printed[name];price=rare[item["rarity"]];budget=1 if price<=tier_for_items(s.lv) else 2
            hand=dict(main,flat=main["flat"]+enhancement,bonus=main["bonus"]+enhancement)
            if trigger=="fiendUndeadRadiant":hand.update(extCreatureChance=opponent(s.lv,lane,("fiend","undead")),extCreatureDice=dice(1,12))
            elif trigger=="casterForce":
                raw=plain(item.get("entries",[]));m=re.search(r'extra (\d+)d(\d+)',raw,re.I)
                if m:hand.update(extCreatureChance=opponent(s.lv,lane,caster=True),extCreatureDice=dice(int(m[1]),int(m[2])))
            elif trigger=="lightningCrit":hand["extCritDice"]=dice(2,6)
            elif trigger=="necroticCrit":hand["extCritDice"]=dice(2,4)
            elif trigger=="hitDieDrain":hand=rider(hand,"Yggdrasil's Tap",dice(1,10),crit=False,eachHit=True,charges=s.lv)
            gear.append((name,hand,Access(gear=budget)))
    out=[]
    for name,hand,opportunity in gear:
        for flurry in ([False,True] if pool else [False]):
            for hay in ([False,True] if s.has("Haymaker") else [False]):
                def tag(e):return dict(e,extMoxie=pool,extHay=hay) if pool else e
                seq=[tag(hand),tag(dict(fist,extFlurryStart=True)) if flurry else tag(fist)]
                if flurry:seq.append(tag(dict(fist,extFlurrySecond=True)))
                label=name+"／"+("连续拳" if flurry else "附赠徒手")+("＋Haymaker" if hay else "")
                out.append(Route(label,[list(seq) for _ in range(rounds)],opportunity,5,
                    "拳套加值仅主手该物品，附赠来自徒手；每击先付勇气，命中回还并最大化该次伤害。","徒手",boon=True))
                if name=="徒手" and s.lv>=1:
                    for warned in ((False,True) if sus else (True,)):
                        infused=[[dict(e,dice=e["dice"]+dice(6,8)) for e in tr] for tr in out[-1].turns] if not out[-1].conc else [[dict(e,dice=e["dice"]+dice(6,8)) for e in seq] for _ in range(rounds)]
                        if not warned:infused[0]=[]
                        out.append(Route("八环微元素插件／"+label,infused,Access(gear=2,special=int(warned)),5,
                            "魔咒武器占一同调位；本人专注。冷启动第一轮的动作施法，预警可以先施。","徒手",conc=True))
    return out


def tier_for_items(lv):return 1+sum(lv>=l for l in (5,11,17))
