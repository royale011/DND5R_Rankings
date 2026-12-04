"""Same-target alternative actions used to price a real multi-target effect."""
from .model import Access, Route, attack, cantrip, dice, primary, proficiency


def requirement(route):
    """Only non-deployment context may be used to price an owner's main action."""
    from dpr.area_conditions import CONDITIONS
    tags=set(filter(None,getattr(route,"conditions","").split("+")))
    tags.update(t for t in route.deploy.split("+") if t in CONDITIONS)
    return "+".join(sorted(tags))


def independent_owner(route):
    from dpr.area_conditions import CONDITIONS
    return not set(filter(None,route.deploy.split("+")))-CONDITIONS


def action_costs(opportunities,high,scope):
    from .subclasses.deployment import allowed
    permitted=[(r,k,i) for r,k,i in opportunities if allowed(requirement(r),scope)]
    return {(reach,kind):max(((high[i][1],r.name) for r,k,i in permitted if k==kind and r.reach>=reach),
                             default=(0,"无")) for reach in (0,60) for kind in (False,True,"两击","三击")}


def weapon_alternatives(routes):
    """Price a free Attack action or one repeatable main-hand swing on this target."""
    seen=set()
    for r in routes:
        if r.access!=Access() or not independent_owner(r) or len(r.turns)!=1:
            continue
        turn=r.turns[0]
        fixed=any("weaponSheet" in e for e in turn)
        if r.loadout not in ("双持","长柄/重武器") and not (fixed and r.loadout in ("单手盾","弓","投掷")):continue
        # Older unmarked routines can contain a butt-end or other bonus attack.
        # The existing chassis benchmark remains available for those routines.
        if not fixed and not any("actionEconomy" in e or "lightAttack" in e or "gwmBonus" in e for e in turn):
            continue
        attacks=[e for e in turn if e.get("kind")=="attack" and e.get("weapon")
                 and e.get("actionEconomy","attack")=="attack" and not e.get("whenCrit")
                 and not e.get("offTurn") and not e.get("pet")]
        if not attacks:continue
        if "猎人印记" in r.name:
            attacks=[dict(e,focusLocked=True) for e in attacks]
        options=[(attacks,False)]
        for e in attacks:
            if e.get("weapon")!="main" or e.get("cantrip") or e.get("ifRolled") or e.get("lightAttack") or e.get("spiritGate"):continue
            # Losing one swing need not lose an entire first-hit or once-per-turn
            # rider. The remaining attacks can still deliver it.
            single={k:v for k,v in e.items() if k not in ("first","onceBonus","count")}
            options.append(([single],True))
        for events,one in options:
            tag=requirement(r)
            key=(r.reach,one,repr(events),tag)
            if key in seen:continue
            seen.add(key)
            text="可被替换的一击" if one else "同组目标攻击动作"
            yield Route(text+"／"+r.name,[events],Access(),r.reach,loadout="机会成本",deploy=tag,conditions=tag),one


def alternatives(cls,lv,lane,native_routes):
    """Comparable main action and one replaced Attack-action attack on a group member.
    The replacement comparison is rolled separately; no division of e.g. Sneak Attack.
    Only the owner acts. Shared independent pets, BA attacks and one-use loot are removed.
    """
    close=lane.startswith("close")
    pb=proficiency(lv); mod=primary(lv); step=cantrip(lv)
    rows=[]
    fixed_paladin=cls=="Paladin" and any("weaponSheet" in e for r in native_routes for tr in r.turns for e in tr)
    def add(name,seq,reach,one=False,tag=""):
        rows.append((Route(name,[seq],Access(),reach,loadout="机会成本",deploy=tag,conditions=tag),one))
    if cls in ("Fighter","Barbarian","Monk","Ranger","Paladin","Rogue","Warlock") and not fixed_paladin:
        num=1+int(lv>=5 and cls!="Rogue")+int(cls=="Fighter" and lv>=11)+int(cls=="Fighter" and lv==20)+int(cls=="Warlock" and lv>=12)
        agi=mod+2*int(lv==20 and cls in ("Monk","Barbarian"))
        reach=5 if close else 20 if cls in ("Monk","Barbarian","Paladin") else 90
        style=2 if not close and (cls=="Fighter" or cls=="Ranger" and lv>=2) else 0
        if cls=="Fighter":
            dmg=dice(1,10 if close or lv>=12 else 8,3 if close else 1)
            a=attack(dmg,agi+(pb if lv>=4 else 0),pb+agi+style,studied=lv>=13,graze=agi if close else 0)
        elif cls=="Rogue":
            dmg=dice(1,8)+(dice(step-1,8 if close else 6) if lv>=12 or close else [])
            a=attack(dmg,agi,pb+agi,first=dice((lv+1)//2,6),edge=lv>=3,elf=lv>=4,sneakAdv=True)
        elif cls=="Monk":
            a=attack(dice(1,(6,8,10,12)[step-1]),agi,pb+agi)
        elif cls=="Barbarian":
            a=attack(dice(1,10 if close else 6),agi+2+(lv>=9)+(lv>=16)+(pb if close and lv>=4 else 0),
                     pb+agi,edge=lv>=2,graze=agi if close else 0)
        elif cls=="Paladin":
            a=attack(dice(1,6)+dice(1,4)+(dice(1,8) if lv>=11 else []),agi,pb+agi,mastery="vex")
        elif cls=="Ranger":
            a=attack(dice(1,6 if close else 8)+dice(1,10 if lv==20 else 6),
                     agi+(pb if not close and lv>=8 else 0),pb+agi+style,edge=lv>=17,elf=lv>=17)
        else:
            a=attack(dice(1,10 if close else 8)+dice(1,6),mod,pb+mod)
        add("本职攻击动作", [a]*num,reach)
        add("被替换的一击",[a],reach,True)
        if not close and reach<60:
            bow=attack(dice(1,6),agi if cls=="Monk" else 2,pb+(agi if cls=="Monk" else 2))
            add("随身短弓攻击动作",[bow]*num,80);add("短弓单击",[bow],80,True)
    if cls=="ValorTurret":
        from .model import turret_levels
        _,w,b=turret_levels(lv);cha=3+(b>=4)+(b>=8)
        weap=attack(dice(1,6 if close else 8),cha if close else 3,pb+(cha if close else 3))
        ray=attack(dice(1,10),cha if w>=2 else 0,pb+cha,count=cantrip(lv))
        add("勇气攻击动作",([weap,ray] if b>=6 else [ray] if w and not close else [weap]),5 if close else 80)
        add("勇气单击",[weap],5 if close else 80,True)
    if cls in ("Barbarian","Fighter","Paladin","Ranger"):
        rows.extend(weapon_alternatives(native_routes))
    for r in native_routes:
        if r.access!=Access() or r.loadout not in ("施法","武器戏法","魔能爆","自制造物") or len(r.turns)!=1:continue
        tr=r.turns[0]
        # An autonomously acting creature's turn remains available with either option.
        own=[e for e in tr if not e.get("pet") and not e.get("ringFree")]
        if own:
            add("本职单目标·"+r.name,own,r.reach,tag=requirement(r))
    fallback=attack(dice(1,6),2,pb+2)
    add("基础武器动作",[fallback],5 if close else 80)
    add("基础单击",[fallback],5 if close else 80,True)
    return rows


def universal(route):
    # Such a move gives a common user the whole measured result even after replacing
    # their chassis. Character-created items are part of that character's budget.
    return route.access.gear>0 and route.loadout in ("独立物品","形态")


def exchange(route):
    if "仆从代喷龙息" in route.name:return "主仆各一动作" if "＋主人" in route.name else "仆从动作"
    if "两换＋一换" in route.name:return "三击"
    if "两换" in route.name:return "两击"
    if "一换" in route.name or "龙裔吐息" in route.name:return "单击"
    if "棘雹术" in route.name:return "命中后附赠"
    if route.occupied<1:return "摊销动作"
    return "动作"


def deployment(damage,opportunity):
    """Vary the break-even value of focused HP uniformly from 0.75 to 1.25.
    A free marginal effect has full deployment probability. HP itself is never
    multiplied by its own letter grade."""
    if damage<=0:return 0.
    if opportunity<=0:return 1.
    return min(1.,max(0.,(damage/opportunity-.75)/.50))
