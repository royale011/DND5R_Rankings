"""AU p.41. A paid movement trace for each entrant; no general once-per-turn cap."""
from dataclasses import dataclass
from functools import lru_cache
from math import hypot

from dpr.resource_matrix.model import Access, Route, attack, auto, cantrip, dice, proficiency, save, slots, spell_data
from dpr.resource_matrix.subclasses.adoption import mod_for


SPELL="Lightning Ring"
SPELL_ORIGINS={"slots":"职业八／九环位","arcanum":"八环秘奥","arcana":"奥秘领域八环选法",
               "secrets":"魔法奥秘","siberys":"西伯瑞斯恩惠"}


def distance(a,b):
    return 5*max(abs(a[0]-b[0]),abs(a[1]-b[1]))


def crossings(start,steps,foes,speed):
    """Standard five-foot square grid. Never enter an enemy's occupied square."""
    if len(steps)*5>speed:raise ValueError("movement exceeds the paid speed")
    hits=[]
    for pos in steps:
        if distance(start,pos)!=5 or pos in foes:raise ValueError("invalid grid step")
        hits.append(tuple(i for i,t in enumerate(foes) if distance(start,t)>10>=distance(pos,t)))
        start=pos
    return tuple(hits)


def beam_targets(origin,direction,foes):
    """A 60 × 5 ft rectangular beam; coordinates are grid-square centers."""
    dx,dy=direction;scale=hypot(dx,dy)
    if not scale:raise ValueError("choose a nonzero heading")
    hits=[]
    for i,(x,y) in enumerate(foes):
        x=(x-origin[0])*5;y=(y-origin[1])*5
        along=(x*dx+y*dy)/scale;across=abs(x*dy-y*dx)/scale
        if 0<along<=60 and across<=2.5:hits.append(i)
    return tuple(hits)


@dataclass(frozen=True)
class Trace:
    start: tuple
    steps: tuple
    foes: tuple
    feet: int
    groups: tuple
    beam: tuple


@lru_cache(None)
def trace(count,layout,speed,first=True,leave=False):
    """Straight approach or explicitly open edge. Distances are actual paid squares."""
    if count not in (1,2) or layout not in ("ordinary","open","one_edge") or layout=="one_edge" and count!=2:
        raise ValueError((count,layout))
    if speed%5 or speed<10:raise ValueError(speed)
    # Ordinary foes stand on one line. The near caster passes both thresholds.
    # The open pair stands abreast. At (2,0) aim through the midpoint between
    # their centers, not due west. Each center is ~2.425 ft from that beam.
    foes=((0,0),) if count==1 else ((0,0),(1,0)) if layout!="open" else ((0,0),(0,1))
    inner=2;outer=4 if count==2 and layout!="open" else 3
    start=(outer if first else inner,0);x=start[0];steps=[]
    def walk(end):
        nonlocal x
        while x!=end:
            x+=1 if end>x else -1
            steps.append((x,0))
    if layout=="ordinary":
        if not first:walk(outer)
        walk(inner)
    elif layout=="one_edge":
        # First cross the nearer enemy at 15 ft from the far one. Repeated
        # 10-to-15 ft steps then touch only the far enemy's boundary.
        if not first:walk(outer)
        walk(inner)
        while (len(steps)+2)*5<=speed-(10 if leave else 0):
            walk(3);walk(inner)
    else:
        # First entry needs 5 ft from the outside. Later entries cost 10 ft.
        # End in the inner square for a stationary enemy's possible end trigger.
        if first:walk(inner)
        while (len(steps)+2)*5 <= speed-(5 if leave else 0):
            walk(outer);walk(inner)
    if leave:walk(outer)
    hits=crossings(start,steps,foes,speed)
    # An action may be taken between steps, before an optional final retreat.
    heading=(-4,1) if layout=="open" and count==2 else (-1,0)
    return Trace(start,tuple(steps),foes,len(steps)*5,tuple(g for g in hits if g),
                 beam_targets((inner,0),heading,foes))


def source_for(cls,level,spec=None,*,option="ordinary",source="native",selected_eighth=None):
    """A separately declared eighth-level choice locks Arcana and Mystic Arcanum."""
    if source=="siberys":
        return "siberys" if level>=19 and "+" not in option else None
    if source!="native":raise ValueError(source)
    if cls=="ValorTurret":return None  # the fixed progression chose a different eighth-level spell
    if cls=="Warlock":
        return "arcanum" if level>=15 and selected_eighth in (None,SPELL) else None
    if cls=="Cleric" and spec and spec.name=="Arcana Domain":
        return "arcana" if level>=17 and selected_eighth in (None,SPELL) else None
    if cls=="Bard":return "secrets" if level>=15 else None
    return "slots" if level>=15 and cls in spell_data()[SPELL][1] else None


def cast_resources(cls,level,origin,short_rest=False):
    """One distinct payment per fight, without assuming the 10-minute spell spans both."""
    if origin=="arcanum":return ("八环秘奥",)
    pool=() if cls in ("ValorTurret","EldritchKnight") and level<15 else slots(cls,level)
    high=sorted((rank for rank in pool if rank>=8))
    if origin=="siberys":
        if short_rest:return ("恩惠免位","短休后恩惠免位")
        return ("恩惠免位",*high)
    return tuple(high)


def _group(stat,dc,indices,origin,**extra):
    if not indices:return []
    if tuple(indices)!=tuple(range(min(indices),max(indices)+1)):raise ValueError("discontiguous target group")
    return [save(dice(6,6),dc,stat,target=min(indices),targets=len(indices),castSpell=SPELL,
                 spellVia="feature" if origin=="siberys" else "class",**extra)]


def _at_will(cls,level,spec,dc,area):
    n=cantrip(level);atk=dc-8
    if area:
        spell="Word of Radiance" if cls=="Cleric" else "Thunderclap"
        if cls not in spell_data()[spell][1]:return []
        return [save(dice(n,6),dc,"con",half=False,targets=2,cantrip=True,castSpell=spell)]
    if cls=="Warlock":
        # The corpus's standard Eldritch Blast loadout spends an invocation on
        # Agonizing Blast. The fallback uses precisely that same choice.
        return [attack(dice(1,10),atk-proficiency(level),atk,count=n,cantrip=True,castSpell="Eldritch Blast")]
    if cls=="Druid":return [attack(dice(n,6),0,atk,cantrip=True,castSpell="Thorn Whip")]
    if cls=="Bard":return [save(dice(n,6),dc,"wis",half=False,cantrip=True,castSpell="Vicious Mockery")]
    if cls=="Cleric":return [save(dice(n,8),dc,"dex",half=False,cantrip=True,castSpell="Sacred Flame")]
    if cls in spell_data()["Fire Bolt"][1]:
        return [attack(dice(n,10),0,atk,cantrip=True,castSpell="Fire Bolt")]
    return []  # a noncaster using an Eberron boon supplies their actual at-will profile


def _other_fight(cls,level,lane,dc):
    turns=3 if lane.endswith("sustained") else 1
    near=lane.startswith("close");area=lane.endswith("aoe")
    foes=(2 if near else 3) if area else 1
    if cls=="Warlock":
        if area:
            e=save(dice(8,6),dc,"int",targets=foes,castSpell="Synaptic Static")
            return "另场五环突触静爆",[[e]],"另场再消耗一枚五环契约位，突触静爆要求目标智力至少3。"
        atk=dc-8
        spell="Spirit Shroud" if near else "Hex"
        rider=dice(2,8) if near else dice(1,6)
        hit=attack(dice(1,10)+rider,atk-proficiency(level),atk,count=cantrip(level),cantrip=True,castSpell="Eldritch Blast")
        start=auto([],0,castSpell=spell)
        return ("另场五环魂灵环绕与苦痛魔能爆" if near else "另场脆弱诅咒与苦痛魔能爆",
                [[start,hit]]+[[hit] for _ in range(turns-1)],
                "另场消耗一枚五环契约位、首轮附赠并专注，使用已经选择的苦痛魔爆祈唤；近距维持10尺，远距用脆弱诅咒。")
    if (cls in spell_data()["Sunbeam"][1] or cls=="Bard") and 6 in slots(cls,level):
        spell=save(dice(6,8),dc,"con",targets=foes,castSpell="Sunbeam")
        return "另场六环阳炎射线",[[spell] for _ in range(turns)],"另场消耗一枚六环位，动作开阳炎射线并独立专注。每个后续动作才能再发一道真直线。"
    return None


def _weapon_actions(cls,level,spec,lane,base,dc):
    """At-will actions only; a five-foot attack has its own movement itinerary."""
    if lane.endswith("aoe") or not lane.startswith("close"):return {}
    turns=3 if lane.endswith("sustained") else 1
    kit=("长柄/重武器","双持","单手盾","契刃","基本武器","武器戏法")
    found={}
    for r in base:
        if r.conc or r.deploy or r.access!=Access() or r.loadout not in kit or not 0<r.reach<=15 or len(r.turns)!=turns:continue
        if r.name not in ("长柄","常备轻武器","原武器·双持"):continue
        if any(not e.get("weapon") or e["kind"]!="attack" for tr in r.turns for e in tr):continue
        if r.name=="原武器·双持" and not any(e.get("actionEconomy")=="bonus" for tr in r.turns for e in tr):continue
        rows=[]
        for i,tr in enumerate(r.turns):
            row=[e for e in tr if e.get("actionEconomy")!="reaction" and (i or e.get("actionEconomy")!="bonus")]
            if not row:break
            rows.append(tuple(row))
        if len(rows)==turns:found[r.name]=(min(r.reach,10),rows,False)
    sub=spec.name if spec else ""
    if sub in ("College of Valor","Bladesinger","Bladesinging"):
        mod=dc-8-proficiency(level);pb=proficiency(level);dex=3
        wizard=cls=="Wizard";legacy=sub=="Bladesinging"
        for blade_cantrip in ((False,True) if wizard else (False,)):
            rows=[]
            for i in range(turns):
                # First BA pays for the ring. A cold Bladesong uses the second
                # BA; only on turn three can the current Wizard use Victory.
                song=wizard and i>0;physical=mod if song and not legacy else dex
                dmg=mod if song and legacy and level>=14 else 0
                weapon=attack(dice(1,8),physical+dmg,pb+physical,weapon="main")
                if blade_cantrip:
                    spell=attack(dice(1,8)+dice(cantrip(level)-1,8),physical+dmg,pb+physical,
                                 weapon="main",cantrip=True,castSpell="Booming Blade")
                else:
                    spell=attack(dice(1,8)+dice(cantrip(level)-1,6),mod+dmg,pb+mod,
                                 weapon="main",cantrip=True,castSpell="True Strike")
                row=[spell,weapon]
                if level>=14 and not legacy and (i>=2 if wizard else i>=1):row.append(dict(weapon,actionEconomy="bonus"))
                rows.append(tuple(row))
            title=("剑歌额外攻击" if wizard else "勇气额外攻击")+("·轰雷剑" if blade_cantrip else "·克敌先机")
            found[title]=(5,rows,wizard)
    return found


def _adjacent_entries(budget,layout,first):
    # The actual rapier target is at x=0. Keep five feet at the end for
    # entering its x=5 adjacent square. On later turns start at that square.
    if layout=="ordinary" and not first:return ()  # stay and attack; no free in/out or opportunity attack
    x=3 if first else 1;start=(x,0);steps=[]
    def step(next_x):
        nonlocal x
        x=next_x;steps.append((x,0))
    step(2)
    while layout=="open" and (len(steps)+3)*5<=budget:step(3);step(2)
    step(1)
    return tuple(g for g in crossings(start,steps,((0,0),),budget) if g)


def _paired(a,b):
    if a==b:return a
    return [[*(dict(e,tableFace=1,tableSides=2,tableKey="闪电之环两场") for e in left),
             *(dict(e,tableFace=2,tableSides=2,tableKey="闪电之环两场") for e in right)]
            for left,right in zip(a,b)]


def _enemy_window(enemy,count,dc,origin):
    # Only the designated quarry moves in pursuit. A second creature is not
    # assumed to finish in range or to chase merely because it once took damage.
    if enemy=="none":return []
    inside=_group("con",dc,(0,),origin,ringTrigger="敌方结束")
    return _group("con",dc,(0,),origin,ringTrigger="敌方进入")+inside if enemy=="pursuit" else inside


def _plan(cls,level,spec,lane,origin,payment,layout,action,haste,enemy,dc,*,fallback,speed,mount,weapons):
    count=2 if lane.endswith("aoe") else 1;near=lane.startswith("close")
    turns=3 if lane.endswith("sustained") else 1
    if payment is None:return [list(fallback) for _ in range(turns)]
    out=[]
    for i in range(turns):
        choice=action if not (i and action in ("尖啸","突刺")) else "射线"
        if not i and choice in ("尖啸","突刺") and payment not in ("八环秘奥","恩惠免位","短休后恩惠免位"):
            choice="射线"  # the first-turn bonus spell already consumed that turn's slot
        # The Haste action can Dash; it cannot emit another beam or cast a spell.
        weapon=weapons.get(choice)
        extra=10 if weapon and weapon[2] and i>0 else 0
        budget=mount*2 if mount else (speed+extra)*(2 if haste else 1)*(1+int(haste)+int(choice=="疾走"))
        events=[]
        free_trace=None
        if near:
            # Pursuit case ends outside. If the designated enemy then follows
            # five feet and stays, translate the coordinate frame for next round.
            tr=trace(count,layout,budget,i==0,leave=enemy=="pursuit")
            entered=_adjacent_entries(budget,layout,i==0) if weapon and weapon[0]==5 else tr.groups
            # On both the group and its single-target alternative, hold the
            # physical endpoint fixed when ordinary movement suffices. A rider
            # does not pay a main action for the mount's or Haste-only Dash.
            ordinary=mount*2 if mount else (speed+extra)*(2 if haste else 1)*(1+int(haste))
            free_trace=trace(count,layout,ordinary,i==0,leave=enemy=="pursuit")
            free_entries=(_adjacent_entries(ordinary,layout,i==0) if weapon and weapon[0]==5
                          else free_trace.groups)
            if entered[:len(free_entries)]!=free_entries:
                raise ValueError("unpaid movement must have an actual matching crossing")
            for j,group in enumerate(entered):
                paid={} if j>=len(free_entries) else {"ringFree":True}
                events+=_group("con",dc,group,origin,ringTrigger="光环移入",**paid)
            line=tr.beam
        else:line=tuple(range(3 if lane.endswith("aoe") else 1))
        if choice=="射线":
            if count==1 or len(line)>1:events+=_group("dex",dc,line,origin,ringTrigger="魔法动作直线")
        elif choice in ("尖啸","突刺"):
            name="Psychic Scream" if choice=="尖啸" else "Synaptic Static"
            events.append(save(dice(14 if choice=="尖啸" else 8,6),dc,"int",targets=count,castSpell=name))
        elif choice=="戏法":events+=fallback
        elif weapon:events+=weapon[1][i]
        if enemy!="none":
            hostile=_enemy_window(enemy,count,dc,origin)
            if free_trace:
                end=free_trace.steps[-1] if free_trace.steps else free_trace.start
                quarry=free_trace.foes[0];separation=distance(end,quarry)
                # If pursuit is the actual condition, the quarry must be able
                # to take its real five-foot step from outside and then stay.
                possible=(10<separation<=15) if enemy=="pursuit" else separation<=10
                if possible:hostile=[dict(e,ringFree=True) for e in hostile]
            events+=hostile
        out.append(events)
    return out


def lightning_ring_routes(cls,level,lane,spec=None,*,option="ordinary",base=(),geometry=None,
                          support=None,enemy=None,source="native",selected_eighth=None,
                          selected_ninth=None,short_rest=False,casting_mod=None,speed=30,mount=None):
    """Conditional candidates. Call separately for each mutually exclusive map/resource state.

    Defaults enumerate funded alternatives with explicit deployment predicates.
    geometry='ordinary' includes one approach; 'open' uses a reproducible safe
    boundary. support=True means another caster supplied Haste. A 40 ft speed
    refers to an independently available Longstrider cast before the encounter.
    """
    near=lane.startswith("close");area=lane.endswith("aoe");sustain=lane.endswith("sustained")
    origin=source_for(cls,level,spec,option=option,source=source,selected_eighth=selected_eighth)
    if not origin:return []
    if geometry is None or support is None or enemy is None or mount is None:
        selected=[]
        maps=("ordinary","one_edge","open") if near and area else ("ordinary","open") if near else ("ordinary",)
        for g in ((geometry,) if geometry is not None else maps):
            for h in ((support,) if support is not None else ((False,True) if g!="ordinary" else (False,))):
                possible=("none","end","pursuit") if near and sustain else ("none","end") if near and area else ("none",)
                for enemy_state in ((enemy,) if enemy is not None else possible):
                    mounts=(0,100,110) if near and g!="ordinary" and not h and cls in ("Wizard","Bard") else (0,)
                    for horse in ((mount,) if mount is not None else mounts):
                        selected.extend(lightning_ring_routes(cls,level,lane,spec,option=option,base=base,geometry=g,
                               support=h,enemy=enemy_state,source=source,selected_eighth=selected_eighth,
                               selected_ninth=selected_ninth,short_rest=short_rest,casting_mod=casting_mod,speed=speed,mount=horse))
        if geometry is not None:return selected
        # A second paid copy of the same dice and action cost cannot improve
        # the score when the actual two-fight budget already bought it. Keep
        # explicit single-cell requests intact for auditing their two ledgers.
        ordinary={r.name:r for r in selected if not r.access.spend}
        return [r for r in selected if not r.access.spend or r.name not in ordinary
                or r.turns!=ordinary[r.name].turns or r.occupied!=ordinary[r.name].occupied]
    if geometry not in ("ordinary","open","one_edge") or enemy not in ("none","end","pursuit"):raise ValueError((geometry,enemy))
    if geometry=="one_edge" and not (near and area):return []
    if mount not in (0,100,110):raise ValueError("the controlled Phantom Steed speed must be 100 or 110")
    if mount and (cls not in ("Wizard","Bard") or not near or geometry=="ordinary" or support or speed!=30):return []
    if speed not in (30,40):raise ValueError("supported movement profiles are 30 ft or an explicitly funded 40 ft")
    if origin=="siberys" and casting_mod is None:raise ValueError("the Eberron boon requires a chosen casting ability")
    if enemy!="none" and (not near or lane.endswith("burst")):return []
    if enemy=="pursuit" and area:return []  # one fleeing lane does not bind two opponents' positions on later turns
    if not near and (support or geometry!="ordinary"):return []
    dc=8+proficiency(level)+(mod_for(cls,level,spec) if casting_mod is None else casting_mod)
    pool=cast_resources(cls,level,origin,short_rest=short_rest)
    if not pool:return []
    count=2 if area else 1
    actions=["射线"] if not near else (["移动","射线","戏法"] if not area else ["移动","射线"])
    if near and geometry!="ordinary" and not mount:
        actions.append("疾走")
    weapons=_weapon_actions(cls,level,spec,lane,base,dc)
    if enemy=="pursuit":weapons={}  # a quarry following to 10 ft is not adjacent for a 5-ft weapon
    actions+=list(weapons)
    if near and origin in ("arcanum","siberys"):
        if cls in spell_data()["Synaptic Static"][1] and any(v>=5 for v in slots(cls,level)):actions.append("突刺")
        if cls in spell_data()["Psychic Scream"][1] and level>=17 and selected_ninth in (None,"Psychic Scream"):
            actions.append("尖啸")
    fallback=_at_will(cls,level,spec,dc,area)
    if not near and area:fallback=[]  # no 5-foot cantrip backup against a line at 60 feet
    # A campaign-specific character can provide an already legal, resource-free
    # action instead of the source-qualified at-will above (especially a boon).
    for r in base:
        if r.name!="闪电之环无位后备":continue
        if r.conc or r.access!=Access() or len(r.turns)!=1:raise ValueError("fallback must be one at-will action")
        fallback=r.turns[0]
    answer=[]
    for expend in (0,1):
        two=sustain or not expend
        prepaid=(pool[0],pool[1] if len(pool)>1 else None) if two else (pool[0],)
        for action in actions:
            if action=="戏法" and not fallback:continue
            if action in ("尖啸","突刺") and two:
                # Expenditure is per day. Never spend the same 9th arcanum
                # or same ninth-level slot on the two separate opening turns.
                first=action
                second=action if action=="突刺" and (cls=="Warlock" or slots(cls,level).count(5)>=2) else "射线"
            else:first=second=action
            seq=[_plan(cls,level,spec,lane,origin,pay,geometry,act,support,enemy,dc,fallback=fallback,speed=speed,mount=mount,weapons=weapons)
                 for pay,act in zip(prepaid,(first,second))]
            # For a one-use daily spell, only the ring fight has an area action
            # cost when the fallback has no area action at all.
            occupied=1. if action!="移动" else 0.
            if two and prepaid[1] is None and area:occupied=(occupied+bool(fallback))/2
            notes=("从光环外开始。普通双敌前后成线。开放两敌并排同边，入环后从(10,0)向(0,2.5)瞄准，五尺宽的斜线同时覆盖两敌。"
                   if near else "目标在60尺直线；范围限三名真正同线的目标，角色未靠近。")
            funding="、".join(str(p) if p is not None else "以已列无位动作替代" for p in prepaid)
            info=f"{SPELL_ORIGINS[origin]}。施法用附赠并专注至多10分钟。本窗口支付 {funding}。{notes}"
            info+=f"实际基础速度{speed}尺。"+("队友事先维持加速，速度加倍，额外动作只疾走。" if support else "")
            info+=" 每次光环进入独立体豁，一次命中线独立敏豁。"
            if origin=="arcanum":info+=" 本表选八环秘奥闪电之环，每长休仅一次；九环秘奥不能升放它。"
            if cls=="Warlock" and not area:info+=" 苦痛魔爆祈唤已选魔能爆，备用的各道射束使用本人的魅力调整值。"
            if action in ("尖啸","突刺"):info+=" 免位开环才在同回合施展动作法术。尖啸占唯一九环选法、每日一次，突刺使用另一个真实五环位，两者均要求目标智力至少3。"
            tags=[]
            if origin in ("arcanum","arcana","siberys"):
                tags.append({"arcanum":"ring_arcanum","arcana":"ring_mastery","siberys":"ring_siberys"}[origin])
            if geometry!="ordinary":tags.append("ring_pair" if area and geometry=="open" else "ring_edge")
            if mount:
                tags.append("ring_steed")
                if mount==110:tags.append("ring_steed_longstrider")
            if enemy!="none":tags.append("ring_hold")
            if enemy=="pursuit":tags.append("ring_chase")
            words={"射线":"动作发射直线","移动":"保留主要动作","戏法":"动作戏法","疾走":"动作疾走","尖啸":"心灵尖啸","突刺":"突触静爆"}
            mode={"ordinary":"普通接近","one_edge":"单敌边界及第二目标","open":"可往返边界"}[geometry]
            name=f"闪电之环／{SPELL_ORIGINS[origin]}／"+mode+"／"+words.get(action,action)
            if action in weapons:
                info+=" 保留当级已取得的武器攻击动作。五尺武器要走入相邻格；首轮附赠已开环，剑歌最早第二轮开，不能同轮再取附赠一击。"
            if geometry=="one_edge":
                info+=" 两敌(0,0)/(5,0)。乘者或本人从(20,0)接近，随后只在(10,0)与(15,0)往返；一敌反复进入，另一敌仅在首次移入，真实直线可贯穿两敌。"
            if mount:
                name+=f"／幻影驹{mount}尺"
                info+=" 战前已用十一分钟仪式取得幻影驹，须在一小时内到场且仍未受伤。控制坐骑在本人回合移动并用自己的动作疾走。"
                info+=f" 坐骑本速{mount}尺，可走{mount*2}尺。大型十尺占地向远离敌人侧展开；光环从骑手固定方格起算，骑手保留主要动作。"
                if mount==110:info+=" 另需准备大步奔行并在战前实付一个一环位与动作，目标为坐骑。两场均需马时须在同一小时内保持术效，或分别付款准备。"
            if support:name+="／队友加速"
            if enemy!="none":name+="／"+("首敌追入并留下" if enemy=="pursuit" else "首敌留在环内")
            r=Route(name,seq[0] if len(seq)==1 else _paired(*seq),
                         Access(spend=expend,allies=int(support),special=int(speed>30)),10 if near else 60,
                         info,"施法",conc=True,occupied=occupied,deploy="+".join(tags),boon=origin!="siberys")
            answer.append(r)
            if two and prepaid[1] is None and (other:=_other_fight(cls,level,lane,dc)):
                title,later,note=other
                ledger=info.replace("以已列无位动作替代",title)
                answer.append(r.variant(name=name+"／"+title,turns=_paired(seq[0],later),
                                        occupied=(float(action!="移动")+1)/2 if area else 1.,
                                        ledger=ledger+note))
    return answer


def replace_lightning_ring(cls,level,lane,spec,base,**conditions):
    """Replace only the earlier one-trigger assumption when attaching the new model."""
    kept=[r for r in base if r.name not in ("闪电环·光环与射线","闪电之环·光环与射线")]
    return kept+lightning_ring_routes(cls,level,lane,spec,base=kept,**conditions)
