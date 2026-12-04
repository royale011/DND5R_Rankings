"""EFA and RHW artificer chassis, independent servants, and real bonus-action commands."""
from ..model import attack, auto, cantrip, dice, primary, proficiency, save, slots
from .hybrid_common import basic, budgets, candidates, native_route, no_bonus_spell, prepare, repeat, rounds, victims


AUDITS = {
    "Alchemist":"勇毅实验性灵药消耗附赠，指定效果要预制并付法术位；5级炼金术掌握增一发共享伤害骰，15级炼金专家仅一个目标额外2d8。",
    "Armorer":"守护、潜入、无畏三种型号按休息选，单条路线不切换。5级额外攻击，9级特制武器+1，15级潜入武器2d6；17级原生力场墙。",
    "Artillerist":"首轮动作造魔能炮台、附赠开火；已有一小时炮台单列。5级奥法火器增一次法术伤害骰，9级炮弹3d8，15级同一附赠指挥两台。火球术9级、力场墙17级原生。",
    "Battle Smith":"魔法武器改智力，5级两击；钢铁守卫须附赠或替一击命令，只能用它自己的一次动作。9／15级奥能震荡共用每日智力次数。",
    "Cartographer":"光导箭、心灵尖刺、召雷术可触发5级精准引导；召雷重复耗主动作。妖火优势要先施法并由目标豁免，地图先攻另归控制。",
    "Reanimator":"伙伴拍击用附赠，5级凶猛或奥术导体（二择一），9级才可并用。导体拓展奇械师塑能／死灵法术的施法原点和一发伤害。",
}


def _hom(level, near):
    if level<5:return []
    return [attack(dice(1,6),slots("Artificer",level)[0],primary(level)+proficiency(level),pet=True)]


def _tool_spell(r):
    return r.loadout in ("施法","职业戏法") and not r.access.gear and not r.access.build


def _relevant_spell(r, pool):
    return any(r.name.startswith(x) or r.name.startswith("子职／"+x) for x in pool)


def _bonus_rolls(name, level, rs):
    if level<5:return []
    acidfire=("火焰箭","Acid Splash","Tasha's Caustic Brew","火球术","燃烧之手","Dragon's Breath",
              "火墙术","Cloudkill","毒云术","致病射线","强酸球","Scorching Ray","Vitriolic Sphere")
    conduit=(*acidfire,"粉碎音波","闪电束","雷鸣波","Thunderclap","Word of Radiance","枯萎术","Sword Burst")
    result=[]
    for r in rs:
        if not _tool_spell(r) or (name!="Artillerist" and not _relevant_spell(r,acidfire if name=="Alchemist" else conduit)):
            continue
        if "＋" in r.name and not r.name.endswith("＋两轮戏法"):continue
        if "·三轮自行维持" in r.name or r.conc and "两轮戏法" not in r.name:
            continue
        seq=[]
        for t in r.turns:
            row=list(t)
            eligible=[i for i,e in enumerate(row) if not e.get("pet") and not e.get("weapon") and e["kind"] in ("attack","save","auto")]
            if eligible:
                i=eligible[0]
                e=dict(row[i]); row[i]=e
                if name=="Artillerist":
                    e["oneRollRider"]=dice(1,8)
                    e["oneRollRiderCrit"]=False
                else:
                    if e["kind"]=="attack" and e.get("count",1)>1:
                        e["onceBonus"]=dict(flat=primary(level),key="工具")
                    else:
                        e["flat"]=e.get("flat",0)+primary(level)
                if name=="Alchemist" and level>=15:
                    if e["kind"]=="attack":
                        e["onceBonus"]=dict(dice=dice(2,8),crit=False,key="炼金专家")
                    if e["kind"]=="save" and e.get("half",False):
                        row.append(auto(dice(2,8)))
            seq.append(row)
        if seq!=r.turns:
            title={"Artillerist":"奥法火器","Alchemist":"炼金术掌握","Reanimator":"奥术导体"}[name]
            result.append(prepare(r,title,seq,"只改一次该法术伤害骰；共享范围骰及15级炼金师的单目标喷发分别结算。"))
    return result


def _stored(level, lane, name, rs):
    if level<11 or lane.startswith("close"):return []
    spells={"Armorer":("闪电束",8,6,"dex",100),"Artillerist":("火球术",8,6,"dex",150),
            "Battle Smith":("箭雨术",5,8,"dex",60),"Cartographer":("召雷术",3,10,"dex",120),
            "Reanimator":("闪电束",8,6,"dex",100)}
    if name not in spells:return []
    label,num,die,stat,reach=spells[name]
    count,mod,pb=victims(lane),primary(level),proficiency(level)
    hit=save(dice(num,die),8+mod+pb,stat,targets=count,pet=True)
    result=[]
    # The independent homunculus holds the sole stored item. The owner's slots
    # and its own activation have distinct actions, the same item cannot fire twice.
    for r in candidates(rs,lambda x:_tool_spell(x) and "储法" not in x.name,
                        level=level,lane=lane):
        seq=[[e for e in t if not e.get("pet") or e.get("classCompanion")]+[hit] for t in r.turns]
        result.append(prepare(r,"仆从储法"+label,seq,
                     "上一日以100 GP宝石召人工生命仆从。它持单件储法物品，每轮只激活一次；本人正常施法，15级前后均无第二份同件充能。",
                     reach=min(r.reach,reach)))
    # The servant can also fire while the owner's main action is available elsewhere.
    result.append(native_route("仆从独自储法"+label,repeat([hit],lane),reach,
                              "仆从自己的魔法动作，储法次数2×智力；6次可跨两场，主人主动作保留。",occupied=0))
    return result


def artificer(spec,level,lane,base):
    if level<3:return base
    name=spec.short
    near, count = lane.startswith("close"), victims(lane)
    mod,pb=primary(level),proficiency(level)
    atk,dc=mod+pb,8+mod+pb
    nturn=rounds(lane)
    base=[r for r in base if r.name!="储法物品·粉碎音波"]
    result=list(base)
    if name in ("Alchemist","Artillerist","Reanimator"):
        result.extend(_bonus_rolls(name,level,base))
    if name in ("Alchemist","Cartographer","Reanimator") and not near:
        for spend,pool in budgets("Artificer",level,lane):
            rank=pool[0]
            per=[]
            if name=="Alchemist":
                if count==1:
                    e=attack(dice(rank+1,8),mod if level>=5 else 0,atk)
                    if level>=15:e["onceBonus"]=dict(dice=dice(2,8),key="喷发",crit=False)
                    per.append(("致病射线",e,60,False))
                if level>=5 and rank>=2:
                    # Do not assume a stationary enemy suffers both ram and end ticks.
                    per.append(("炽焰法球",save(dice(rank,6),dc,"dex",flat=mod if level>=5 else 0,targets=count),60,True))
                if level>=13 and rank>=4:
                    e=save(dice(10+2*(rank-4),4),dc,"dex",flat=mod,targets=count)
                    per.append(("强酸球·首轮",e,150,False))
                if rank>=5 and level>=17:
                    per.append(("毒云术",save(dice(rank,8),dc,"con",flat=mod,targets=count),120,True))
            if name=="Cartographer":
                if count==1:
                    per.append(("光导箭",attack(dice(rank+3,6),mod if level>=5 else 0,atk),120,False))
                    if rank>=2:per.append(("心灵尖刺",save(dice(rank+1,8),dc,"wis",flat=mod),120,False))
                if rank>=3 and level>=9:
                    per.append(("召雷术",save(dice(rank,10),dc,"dex",flat=mod,targets=count),120,True))
            if name=="Reanimator" and count==1:
                e=attack(dice(rank+1,12),mod if level>=5 else 0,atk)
                seq=[[e]]+[[auto(dice(1,12)),basic("Artificer",level,False)] for _ in range(nturn-1)]
                result.append(native_route("巫术箭＋动作戏法",seq,60,"第一轮动作电击；后续附赠追加1d12，不论首次攻击是否命中。",spend=spend,conc=True))
            for label,event,reach,ongoing in per:
                if name=="Cartographer" and label=="召雷术":
                    # Guided Precision is once when cast, not every later call.
                    seq=[[event]]+[[dict(event,flat=0)] for _ in range(nturn-1)]
                elif ongoing:
                    later=[dict(event,flat=0)]
                    if count==1:later.append(basic("Artificer",level,False))
                    seq=[[event]]+[list(later) for _ in range(nturn-1)]
                else:
                    seq=[[event]]+[[basic("Artificer",level,False)] for _ in range(nturn-1)]
                if name=="Alchemist" and level>=15 and event["kind"]=="save" and event.get("half"):
                    seq[0].append(auto(dice(2,8)))
                result.append(native_route(label,seq,reach,
                    "使用一个实际法术位；需持续场地的法术每轮至多一次，强酸球的延迟伤害不进首轮。",
                    spend=spend,conc=ongoing))
    if name=="Armorer" and count==1:
        missile=(dice(2,6) if level>=15 else dice(1,10 if near else 6))
        bonus=int(level>=9)
        e=attack(missile,mod+bonus,atk+bonus,weapon="main",count=1+int(level>=5))
        if not near:e["first"]=dice(1,6)
        for pet in (False,True) if level>=5 else (False,):
            row=[e]+(_hom(level,near) if pet else [])
            result.append(native_route("无畏装甲·强力打桩" if near else "潜入装甲·闪电发射器",repeat(row,lane),
                       10 if near else 30 if pet else 90,"特制武器智力攻击，5级二击、9级+1，15级型号伤害骰2d6。人工生命另行动，仅在它自己的30尺射程合算。",kit="特制武器"))
    if name=="Battle Smith" and count==1:
        bonus=1+int(level>=10)
        weapon=attack(dice(1,10 if near else 8),mod+bonus,atk+bonus,count=1+int(level>=5),weapon="main")
        rend=attack(dice(1,8),2+mod,atk,pet=True,ownTurn=True,classCompanion=True)
        for mode in (0,1) if level>=9 else (0,):
            seq=[]
            for i in range(nturn):
                primary_hit=dict(weapon)
                if mode and i<(mod//2 if nturn>1 else 1):
                    primary_hit["first"]=dice(2 if level<15 else 4,6)
                seq.append([primary_hit,rend])
            result.append(native_route("智力魔法武器＋钢铁守卫"+("·奥能震荡" if mode else ""),seq,
                     5 if near else 40,"复制魔法武器；附赠命令40尺速度的钢铁守卫攻击。日震荡次数按两场平分。",spend=mode,kit="武器与钢铁守卫"))
        result.append(native_route("智力魔法长弓" if not near else "智力魔法长柄",repeat([weapon],lane),
                                   10 if near else 150,"不借守卫移动，保留武器本来的射程。",kit="魔法武器"))
    if name in ("Artillerist","Reanimator","Battle Smith"):
        if name=="Artillerist":
            dice_count=2+int(level>=9)
            cannon_count=1+int(level>=15)
            pet=save(dice(dice_count,8),dc,"dex",targets=count,classCompanion=True,ownTurn=True) if count>1 or near else attack(dice(dice_count,8),0,atk,pet=True,classCompanion=True,ownTurn=True)
            extra=[pet]*cannon_count
            reach=15 if near else 30 if count>1 else 120
        else:
            extra=[attack(dice(1,8 if name=="Battle Smith" else 6 if level>=5 else 4),
                    mod+(2 if name=="Battle Smith" else 0),atk,pet=True,classCompanion=True,ownTurn=True)]
            reach=5 if near else (40 if name=="Battle Smith" else 30)
        if count==1 or name=="Artillerist":
            sources=candidates(result,lambda x:no_bonus_spell(x) and
                 (not x.access.special and not x.name.startswith(("奥术导体","仆从"))) and
                 (x.loadout!="武器戏法" or not near),level=level,lane=lane,limit=2)
            if not sources or count>1:
                sources=sources+[native_route("保留主动作",[[] for _ in range(nturn)],reach,"主动作空置。",occupied=0)]
            for r in sources:
                if name=="Artillerist":
                    for warned in (False,True):
                        seq=[([] if i==0 and not warned else list(t))+extra for i,t in enumerate(r.turns)]
                        precast="一小时内已造炮，首轮留有主动作。" if warned else "首轮动作造炮，同轮附赠可开火。"
                        working_reach=75 if warned and not near and count>1 else reach
                        effective_reach=working_reach if r.name=="保留主动作" else min(r.reach,working_reach)
                        result.append(prepare(r,"双炮台" if level>=15 else "魔能炮台",seq,
                            precast+"预置时炮台至多离本人60尺，15尺锥；15级一附赠指挥两台。第二场重造须付低环位。",warn=warned,
                            reach=effective_reach,occupied=r.occupied if warned else max(r.occupied,1/len(seq))))
                else:
                    result.append(prepare(r,"钢铁守卫" if name=="Battle Smith" else "凶猛伙伴",
                         [list(t)+extra for t in r.turns],"附赠命令一次，伙伴用自己的动作；近战伙伴从本人附近移动到目标。",
                         reach=min(r.reach,reach)))
    if name=="Alchemist" and count==1:
        for r in candidates(base,lambda x:no_bonus_spell(x) and all(any(e["kind"]=="attack" and not e.get("pet")
                             for e in t) for t in x.turns),level=level,lane=lane):
            seq=[[dict(e,attackRollDie=4) if e["kind"]=="attack" and not e.get("pet") else e for e in t] for t in r.turns]
            result.append(prepare(r,"勇毅灵药",seq,"战后先用一环位指定制成勇毅；当轮饮用占附赠，对本人的攻击增加1d4。",spend=True))
    if name=="Reanimator" and level>=5 and not near:
        # Origin can be the companion, not just the artificer's own location.
        # A stationary companion can already start next to the group if forewarned.
        # A cold start uses the creature's actual walk before the owner's cast.
        from ..engine import native
        source=native("Artificer",level,lane.replace("ranged","close"))
        for r in candidates(source,lambda x:_tool_spell(x) and x.loadout=="职业戏法" and
                            r_can_originate(x),level=level,lane=lane):
            for warned in (False,True):
                reach=(120+r.reach) if warned else (45 if level>=9 else 30)+r.reach
                seq=[[dict(e,flat=e.get("flat",0)+mod,targets=count) if e["kind"]=="save" else e
                      for e in t] for t in r.turns]
                result.append(prepare(r,"奥术导体·伙伴原点",seq,"选择奥术导体。伙伴先移到敌群，用自身感官从伙伴位置施法；由主人动作施放的塑能法术一骰加智力。",warn=warned,reach=reach))
    result.extend(_stored(level,lane,name,result))
    return result


def r_can_originate(route):
    # Thunderclap is an artificer Evocation cantrip. Sword Burst is Conjuration.
    return route.name=="Thunderclap"
