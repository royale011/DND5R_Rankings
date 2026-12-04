"""Fixed Pact Seeker martial careers. Acquisition is decided before the fight."""
from dataclasses import replace
from .resource_matrix.model import Access,Route,attack,dice,primary,proficiency,save
from .resource_matrix.subclasses.martial_common import without_ba

CHOICES=("shadow_pact","fey_pact")
def mix(cls,lv,spec,weights):
    if cls not in ("Fighter","Paladin") or "ordinary" not in weights:return weights
    name=getattr(spec,"name","") if lv>=3 else ""
    if name in ("Eldritch Knight","Arcane Archer","Oath of Vengeance"):return weights
    # For Paladin, the literal ordinary key already means its paid, enduring
    # heavy career. No percentage is taken from a shield, dual, or late pivot.
    shade,fey=(.025,.012) if cls=="Fighter" else (.065,.022)
    if name=="Samurai":shade*=.4
    if name in ("Oath of the Noble Genies","Oath of the Ebon Blade"):shade*=.60;fey*=.60
    out=weights.copy();before=out["ordinary"]
    out["ordinary"]=before*(1-shade-fey)
    out["shadow_pact"]=before*shade;out["fey_pact"]=before*fey
    return out

def sheet(cls,lv,kind,spec=None):
    fighter=cls=="Fighter";sorrow=getattr(spec,"name","")=="Sorrow Knight"
    # Fighter: Str 15, Dex 14, Con 15, Int 8, Wis 10, Cha 8; +2 Con,
    # +1 Int. Sorrow can instead buy 15/13/13/9/14/8 before its background.
    # Paladin: 15/8/14/8/10/15, +2 Cha and +1 Con; both are 27-point buys.
    strength=15+int(lv>=4);gate=6 if fighter else 8;pam=8 if fighter else 12
    if lv>=gate and kind=="shadow_pact":strength+=1
    if lv>=pam:strength+=1
    for g in ((12,14) if fighter else (16,19)):
        if lv>=g:strength+=2 if g!=19 else 1
    dex=1 if fighter and sorrow else 2 if fighter else -1
    cha=-1 if fighter else 3+int(lv>=gate and kind=="fey_pact")
    wis=(2+int(lv>=14)) if sorrow else 0
    return dict(strength=(min(20,strength)-10)//2,strength_score=min(20,strength),dex=dex,cha=cha,wis=wis,
                gate=gate,pam=lv>=pam,gwm=lv>=4,style=lv>=(1 if fighter else 2))

def reprice(event,cls,lv,s):
    e=dict(event)
    if e.get("weapon") and not (e.get("pet") or e.get("deployedActor")):
        a=e.get("attackAbility","str")
        old=e.get("weaponAbilityMod",primary(lv))
        new=s["dex"] if a=="dex" else s["strength"]
        shift=new-old;e["bonus"]+=shift
        if e.get("usesAbilityDamage",True):e["flat"]+=shift
        if e.get("graze"):e["graze"]=max(0,new)
        e["weaponAbilityMod"]=new
    if cls=="Paladin" and e.get("kind")=="save" and not e.get("pet") and e.get("dc")==8+proficiency(lv)+3:
        e["dc"]+=s["cha"]-3
    if "link" in e:e["link"]=reprice(e["link"],cls,lv,s)
    return e

def plain(cls,lv,lane,s):
    near=lane.startswith("close");sus=lane.endswith("sustained")
    if lane.endswith("aoe"):return []
    pb=proficiency(lv);n=1+int(lv>=5)+int(cls=="Fighter" and lv>=11)+int(cls=="Fighter" and lv==20)
    turns=3 if sus else 1;result=[]
    # Melee glaive and the separately mastered halberd are mundane alternatives.
    # A ranger's Mark is never cloned to a second creature by this selector.
    arms=(("长柄",10,s["strength"],10,"glaive"),) if near else tuple(
        [("标枪",6,s["strength"],30,"javelin"),("短弓",6,s["dex"],80,"shortbow")]+
        ([("长弓",8,s["dex"],150,"longbow")] if s["dex"]>=1 else []))
    for label,face,a,reach,weapon in arms:
        heavy=weapon in ("glaive","longbow")
        plus=pb if heavy and s["gwm"] else 0
        extra=dice(1,8) if cls=="Paladin" and lv>=11 and weapon in ("glaive","javelin") else []
        event=attack(dice(1,face,3 if near and s["style"] else 1)+extra,a+plus,pb+a,weapon="main",gwmBonus=plus,
                     weaponAbilityMod=a,usesAbilityDamage=True,weaponType=weapon,weaponObject="main",actionEconomy="attack",
                     graze=a if weapon=="glaive" else 0,studied=cls=="Fighter" and lv>=13)
        for surge in ((False,True) if cls=="Fighter" and lv>=2 and (not sus or lv>=17) else (False,)):
            seq=[]
            for i in range(turns):
                r=[dict(event,count=n*(1+int(surge and i==0)))]
                if near and s["pam"]:
                    r.append(dict(event,dice=dice(1,4,3 if s["style"] else 1)+extra,
                                  flat=a,gwmBonus=0,actionEconomy="bonus"))
                elif near and s["gwm"]:r.append(dict(event,flat=a,gwmBonus=0,whenCrit=True,actionEconomy="bonus"))
                seq.append(r)
            result.append(Route("契约固定武器／"+label+("／动作如潮" if surge else ""),seq,Access(spend=int(surge and lv<17)),
                reach,"已付契约追寻者背景、依次取得的专长与真实力量。","长柄/重武器" if near else "弓" if weapon.endswith("bow") else "投掷"))
    return result

def legal_extras(cls,lv,lane,kind,spec,rows):
    """Inspect the same printed class grants while preserving this background's statistics."""
    s=sheet(cls,lv,kind,spec);near=lane.startswith("close");out=[]
    for r in rows:
        if r.portable_area or r.loadout in ("法术学徒","龙裔","武器戏法") or r.access.build:continue
        turns=[]
        for tr in r.turns:
            turn=[]
            for e in tr:
                if e.get("weapon") and e.get("cantrip") and not e.get("pet"):
                    a=s["strength"] if near else s["dex"]
                    e=attack(dice(1,10 if near else 6),a,proficiency(lv)+a,weapon="main")
                else:e=reprice(e,cls,lv,s)
                turn.append(e)
            turns.append(turn)
        out.append(r.variant(turns=turns))
    return out

def enhanced(event,kind):
    e=dict(event)
    if e.get("kind")=="attack" and e.get("weapon") in ("main","off") and not e.get("pet"):
        if kind=="shadow_pact":e.update(edge=True,withinFive=True)
        elif kind=="fey_pact":e["dice"]=[*e.get("dice",[]),*dice(1,6)]
    return e

def paired(active,idle):
    def part(turn,face):
        return [dict(e,tableFace=face,tableSides=2,tableKey="圣武士两战资源") for e in turn
                if not e.get("tableFace") or e.get("tableKey")=="圣武士两战资源" and e["tableFace"]==face]
    return [[*part(a,1),*part(b,2)] for a,b in zip(active,idle)]

def chassis(cls,lv,lane,kind,spec,existing):
    s=sheet(cls,lv,kind,spec);near=lane.startswith("close");sus=lane.endswith("sustained");area=lane.endswith("aoe")
    own=plain(cls,lv,lane,s)
    if cls=="Paladin":
        from .resource_matrix.spells import spell_routes
        # Duskling Pact Seeker has no incidental wizard or dragonborn grant.
        # The character took GWF instead of Blessed Warrior.
        for r in spell_routes(cls,lv,lane,casting_modifier=s["cha"]):
            if r.loadout!="施法" or r.portable_area:continue
            seq=[]
            for turn in r.turns:
                changed=[]
                for e in turn:
                    if e.get("weapon") and e.get("cantrip"):
                        a=s["strength"] if near else s["dex"]
                        e=attack(dice(1,10 if near else 6),a,proficiency(lv)+a,weapon="main")
                    changed.append(e)
                seq.append(changed)
            own.append(r.variant(turns=seq))
        for r in existing:
            if r.loadout!="长柄/重武器" or "协同战斗" in r.name or not near or area:continue
            if not any(any(e.get("weaponSheet") for e in t) for t in r.turns):continue
            if not s["pam"] and any(e.get("actionEconomy")=="bonus" and e.get("dice",[[]])[0][1]==4 for t in r.turns for e in t if e.get("dice")):continue
            own.append(r.variant(turns=[[reprice(e,cls,lv,s) for e in t] for t in r.turns]))
    if not near or area or lv<s["gate"]:return own
    modes=[]
    for r in own:
        if r.loadout!="长柄/重武器" or not all(e.get("kind")=="attack" for t in r.turns for e in t):continue
        # A prewarned shroud can be on before a paid smite. The cold branch is
        # restricted to the printed plain schedule, where the bonus is removable.
        if any(e.get("tableFace") and e.get("tableKey")!="圣武士两战资源" for t in r.turns for e in t):continue
        for warned in ((False,True) if kind=="shadow_pact" else (False,)):
            if not warned and not r.name.startswith("契约固定武器"):continue
            if kind=="fey_pact" and r.conc:continue
            active=[]
            for i,t in enumerate(r.turns):
                t=without_ba(list(t),i,r,lv,cls) if not warned and i==0 else list(t)
                active.append([enhanced(e,kind) for e in t])
            # A slotless use covers just one of two fights. A paladin can pay
            # a second 1st-level slot on an otherwise slot-free plain Hex plan.
            twice=cls=="Paladin" and kind=="fey_pact" and r.name.startswith("契约固定武器")
            for premium in ((False,) if sus or twice else (False,True)):
                seq=active if twice or premium else paired(active,r.turns)
                a=replace(r.access,spend=max(r.access.spend,int(premium)),special=max(r.access.special,int(warned)))
                modes.append(r.variant(name=("暗影诱捕者" if kind=="shadow_pact" else "妖精咒虐者／脆弱诅咒")+
                    ("／预启" if warned else "／冷启")+"／"+r.name,turns=seq,reach=min(5,r.reach) if kind=="shadow_pact" else r.reach,
                    access=a,conc=r.conc or kind=="fey_pact",ledger=r.ledger+" 首个附赠或战前预警已计，有限使用按实付两战日程。"))
        if kind=="fey_pact" and r.name.startswith("契约固定武器"):
            # The rider chooses a mental increase. The Fighter can raise its
            # initial Int 9 to 10; the paladin raises Cha 17 to 18.
            stat=s["cha"] if cls=="Paladin" else max(0,s["wis"])
            pulse=save([],8+proficiency(lv)+stat,"wis",half=False,pactWarpStart=True)
            active=[[pulse,*without_ba(list(r.turns[0]),0,r,lv,cls)],*r.turns[1:]]
            modes.append(r.variant(name="妖精咒虐者／时流扭曲／"+r.name,turns=paired(active,r.turns),
                                  ledger=r.ledger+" 首轮附赠，首敌感知失败则自身至下一回合末针对它的攻击对较低AC结算。"))
            if not sus:modes.append(r.variant(name="妖精咒虐者／关键场时流扭曲／"+r.name,turns=active,access=replace(r.access,spend=1)))
    return own+modes

