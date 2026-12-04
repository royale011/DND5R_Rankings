"""Reproducible named EX tests; numeric screening and stage decisions are separate."""
import argparse
import csv
import gzip
import math
import re
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from ..model import CN,LANES,ROOT,TIER_LEVELS,read,targets,tier
from ..scoring import RAW_EX_SCREEN_PERCENT, VIEWS

DEST=ROOT/"docs/work-notes/dpr-class-matrix/official"
COLUMNS=("记录","身份","Tier","分项","等级","任务","目标","资源／路线","单场或单回合成功率","两战均成功率",
         "期望原始HP","期望有效HP","阶段下界","阶段上界","判定","依据","本体先手有效HP","部署对余血的有效HP","部署预先退场的群灭率","所有长期部署路线的阶段机会界","其余无部署状态至少需要的成功率","同峰最简投影")
STAGE_PROOFS=()  # Complete named stage dossiers only; conditional cases are maintained below.


@lru_cache(None)
def monster(name):
    return next(m for m in read("bestiary/bestiary-xmm.json")["monster"] if m["source"]=="XMM" and m["name"]==name)


def cr(m):
    v=m["cr"]
    return v["cr"] if isinstance(v,dict) else v


def has_trait(m,name):
    return any(e["name"].startswith(name) for e in m.get("trait",()))


def modifier(m,ability):
    return int(m.get("save",{}).get(ability,(m[ability]-10)//2))


@lru_cache(None)
def dice_pmf(n,sides,minimum=1):
    cur=[1.]
    for _ in range(n):
        nxt=[0.]*(len(cur)+sides)
        for x,p in enumerate(cur):
            for face in range(1,sides+1):nxt[x+max(face,minimum)]+=p/sides
        cur=nxt
    return tuple((i,p) for i,p in enumerate(cur) if p)


def typed(m,kind,amount,extra_vulnerability=None):
    if kind in m.get("immune",()):return 0
    if kind in m.get("resist",()):amount//=2
    if kind in m.get("vulnerable",()) or kind==extra_vulnerability:amount*=2
    return amount


@lru_cache(None)
def _meteor_joint(enemy,vulnerability):
    m=monster(enemy)
    if has_trait(m,"Fire Absorption"):
        raise ValueError("需要另建火焰吸收治疗顺序，此处不可当作普通火免")
    matrix=defaultdict(float)
    for f,p in dice_pmf(20,6):
        for b,q in dice_pmf(20,6):
            full=typed(m,"fire",f,vulnerability)+typed(m,"bludgeoning",b,vulnerability)
            half=typed(m,"fire",f//2,vulnerability)+typed(m,"bludgeoning",b//2,vulnerability)
            matrix[full,half]+=p*q
    return tuple((a,b,p) for (a,b),p in matrix.items())


def meteor_clear(enemy,count,casts=2,dc=19,vulnerability=None):
    """Exact P(every actual enemy falls); the whole group shares each spell's damage."""
    if casts not in (1,2):raise ValueError("一次或两名行动者各施展一次")
    m=monster(enemy);hp=m["hp"]["average"]
    fail=max(0.,min(1.,(dc-modifier(m,"dex")-1)/20))
    if has_trait(m,"Magic Resistance"):fail=fail**2
    if has_trait(m,"Legendary Resistance"):
        uses=next(int(re.search(r"\((\d+)/Day",t["name"]).group(1)) for t in m["trait"] if t["name"].startswith("Legendary Resistance"))
        if uses<casts:raise ValueError("不得将不足次数的传奇抗性用于所有检定")
        fail=0.
    pool=_meteor_joint(enemy,vulnerability)
    second=pool if casts==2 else ((0,0,1.),)
    success=raw=capped=0.
    for a,b,p in pool:
        for c,d,q in second:
            outcomes=((a+c,fail**2),(a+d,fail*(1-fail)),(b+c,(1-fail)*fail),(b+d,(1-fail)**2))
            clear=sum(w for dmg,w in outcomes if dmg>=hp)
            success+=p*q*clear**count
            raw+=p*q*sum(w*dmg for dmg,w in outcomes)*count
            capped+=p*q*sum(w*min(hp,dmg) for dmg,w in outcomes)*count
    return success,raw,capped


def goristro_two_fights(enemy,advantage=False,vulnerability=None,*,dodge=False):
    """Two fresh identical High enemies. No slot, surge or limited use in either fight."""
    m=monster(enemy);hp=m["hp"]["average"];ac=m["ac"][0];ac=ac["ac"] if isinstance(ac,dict) else ac
    p_hit=max(.05,min(.95,(21+13-ac)/20))
    if dodge and not advantage:hit=p_hit**2;crit=.05**2
    else:
        rolls=2 if advantage and not dodge else 1
        hit=1-(1-p_hit)**rolls;crit=1-.95**rolls
    total={0:1.}; raw=0.
    for _ in range(3):
        for kind,n in (("piercing",6),("bludgeoning",4),("bludgeoning",4)):
            outcomes=defaultdict(float);outcomes[0]=1-hit
            for size,pr in ((n,hit-crit),(2*n,crit)):
                for pts,p in dice_pmf(size,10):
                    outcomes[typed(m,kind,pts+7,vulnerability)]+=pr*p
            raw+=sum(v*p for v,p in outcomes.items())
            nxt=defaultdict(float)
            for x,p in total.items():
                for y,q in outcomes.items():nxt[min(hp,x+y)]+=p*q
            total=nxt
    one=total.get(hp,0.)
    return one,one**2,raw,sum(x*p for x,p in total.items())



def _convolve(a,b,limit=None):
    result=defaultdict(float)
    for x,p in a.items():
        for y,q in b.items():
            value=x+y if limit is None else min(limit,x+y)
            result[value]+=p*q
    return dict(result)


@lru_cache(None)
def _typed_packet(enemy,packet,critical):
    """Combine dice and modifiers of one damage type before applying resistance."""
    m=monster(enemy);dist={0:1.}
    for kind,pools,flat in packet:
        component={flat:1.}
        for n,s in pools:
            component=_convolve(component,dict(dice_pmf(n*(1+int(critical)),s)))
        adjusted=defaultdict(float)
        for amount,p in component.items():adjusted[typed(m,kind,amount)]+=p
        dist=_convolve(dist,adjusted)
    return dist


def turret_weapon_vs_carapace(level,enemy,*,foresight=True):
    """The fixed Fighter2/Warlock2/Valor Bard's wand + scimitar, one real turn."""
    from ..holdouts import turret
    from ..resources import assistance
    route=next(r for r in turret(level,"close_burst") if "职业位／战法师魔杖／龙怒／护臂" in r.name)
    label="队友加速＋预警术" if foresight else "队友加速"
    buffed=next(r for r in assistance("ValorTurret",level,"close_burst",route) if r.name==route.name+"／"+label)
    m=monster(enemy);hp=m["hp"]["average"];armor=m["ac"][0]
    if isinstance(armor,dict):armor=armor["ac"]
    # A legal order leaves a free hand for all somatics: spell action, Extra
    # Attack's cantrip before drawing the weapon, Haste weapon strike and
    # stow, then the Bracers' bonus Eldritch Blast. Preserve printed roll counts.
    counts=Counter()
    raw=0.;uncapped_max=0;dist={0:1.}
    for e in buffed.turns[0]:
        copies=e.get("count",1)
        if e.get("weapon"):
            counts["weapon"]+=copies
            assert e["dice"][0]==[1,6,1] and e["dice"][-1]==[2,6,1] and e["dice"][2]==[3,6,1],e
            packet=(("slashing",((3,6),),e["flat"]),("cold",((e["dice"][1][0],8),(3,6)),0))
        else:
            is_beam=bool(e.get("cantrip"))
            counts["eldritch" if is_beam else "scorching"]+=copies
            if has_trait(m,"Reflective Carapace"):continue
            first=e["dice"][0]
            packet=(("force" if is_beam else "fire",((first[0],first[1]),),e["flat"]),
                    ("cold",((e["dice"][1][0],8),),0))
        p=max(.05,min(.95,(21+e["bonus"]-armor)/20))
        rolls=2 if e.get("edge") else 1
        hit=1-(1-p)**rolls;crit=1-.95**rolls
        on={0:1-hit}
        for big,w in ((False,hit-crit),(True,crit)):
            for amount,chance in _typed_packet(enemy,packet,big).items():on[amount]=on.get(amount,0.)+w*chance
        # The additional five-point Dragon's Wrath effect on a natural 20 is
        # voluntarily declined. Reflected spells can only reduce the Tarrasque
        # case's remaining weapon damage, already below its full HP.
        uncapped_max+=copies*max(on);raw+=copies*sum(value*q for value,q in on.items())
        for _ in range(copies):dist=_convolve(dist,on,hp)
    if level in (19,20) and counts!=dict(weapon=2,eldritch=8,scorching=8):
        raise ValueError(("炮台实际攻击时序发生变化",level,counts))
    return dist.get(hp,0.),raw,sum(v*q for v,q in dist.items()),uncapped_max


def certificate(levels,conditional):
    """Exact coverage-aware probability interval for a *single registered task*.

    conditional[level] contains disjoint (weight,lower,upper) triples. Missing
    probability mass has [0,1]. Levels themselves retain the Tier's equal weights.
    Use the maximum over feasible policies within a state before supplying the
    triple. A single route's upper bound does not bound a whole class.
    """
    if not levels:raise ValueError("缺少阶段等级")
    lower=upper=0.
    for lv in levels:
        pieces=conditional.get(lv,())
        if any(not(0<=p<=1 and 0<=lo<=hi<=1) for p,lo,hi in pieces):raise ValueError("概率区间错误")
        mass=math.fsum(p for p,_,_ in pieces)
        if mass>1+1e-10:raise ValueError("情形重叠或超出1")
        lower+=math.fsum(p*lo for p,lo,_ in pieces)
        upper+=max(0.,1-mass)+math.fsum(p*hi for p,_,hi in pieces)
    return lower/len(levels),upper/len(levels)


def verified_keys(proofs):
    passed=set()
    for identity,stage,lane,task,states in proofs:
        if not task or lane not in LANES or not 1<=stage<=4:raise ValueError("必须指定同一实名任务、阶段和分项")
        start,end=TIER_LEVELS[stage-1]
        if set(states)-set(range(start,end+1)):raise ValueError("证据跨阶段")
        lo,_=certificate(tuple(range(start,end+1)),states)
        if lo>=.5:passed.add((identity,stage,lane))
    return frozenset(passed)


verified_ex=verified_keys(STAGE_PROOFS)


def _row(kind,identity,t,lane,lv,task,target,setup,one="",both="",raw="",cap="",lo="",hi="",status="",note="",owner="",unit="",removed="",deployment_bound="",nondeployment_floor="",cheapest_peak=""):
    return dict(zip(COLUMNS,(kind,identity,t,lane,lv,task,target,setup,one,both,raw,cap,lo,hi,status,note,owner,unit,removed,deployment_bound,nondeployment_floor,cheapest_peak)))


def interruption_bound():
    """Upper P(slaying the registered form before its last attack), in its prepared arena."""
    # Up to 24 Rends in two three-round fights: normal Multiattack (3), plus
    # one Pounce when the only opponent ends its turn. Poison, charm and psychic
    # cannot interfere. With 310 THP + 104 HP, at least sixteen criticals are
    # needed even if all other hits deliver max damage against Stoneskin.
    return sum(math.comb(24,k)*(.05**k)*(.95**(24-k)) for k in range(16,25))


def _status(p):
    return "条件EX" if p>=.5 else "该条件未达EX"


def named_rows():
    out=[]
    task="双九环流星爆同回合清场"
    # Same measurement -- publish separately for Wizard and Bard spell access.
    tests=((17,"Archmage"),(17,"Erinyes"),(18,"Death Tyrant"),(19,"Mummy Lord"),(20,"Githyanki Dracomancer"))
    for lv,enemy in tests:
        assert cr(monster(enemy))==targets()[lv,"ranged_aoe"]["cr"]
        one,raw,cap=meteor_clear(enemy,3)
        solo,rs,cs=meteor_clear(enemy,3,casts=1)
        for owner in ("Wizard","Bard","Cleric/Arcana Domain/AU"):
            access_note=("；AU奥秘领域固定选择七环拟像术与九环流星爆。该配置不能同时从领域选择七环死亡一指或九环祈愿。" if owner.startswith("Cleric/") else "")
            out.append(_row("具名路线",owner,4,"远程范围",lv,task,"3 × "+enemy+"（XMM）",
                          "原生七环制造的自身拟像，两个真实九环位，DC19，户外300尺",
                          one,"",raw,cap,status=_status(one),owner=cs,unit=cap-cs,removed=solo,
                          note="本体和副本各一个动作。两次四簇爆区各敌只中一次；能反制者均在60尺外。逐敌独立豁免，整组共享两次各自伤害掷骰。"+access_note))
        out.append(_row("撤去条件","Wizard",4,"远程范围",lv,"撤去拟像的单次流星爆","3 × "+enemy+"（XMM）",
                        "一个九环位、同DC、同站位",solo,"",rs,cs,status=_status(solo)))
    # An emissary called with Gate takes a different turn. Its own two bursts
    # cannot change this one-actual-caster-turn clearance probability.
    one,raw,cap=meteor_clear("Archmage",3,1)
    out.append(_row("独立回合反例","Wizard",4,"远程范围",17,"异界之门使者与本人首回合","3 × Archmage（XMM）",
                    "星天神使已经应约到场；本体单次流星爆",one,"",raw,cap,status=_status(one),
                    note="使者的两次神圣爆发在自己的先攻回合。不能并入施术者的一个实际计分回合。"))
    # Newly recorded sustained form test: both encounters use mundane physical
    # attacks, no disposable items and exactly one persistent preceding form.
    lv=17;enemy="Ancient Green Dragon"
    assert cr(monster(enemy))==targets()[lv,"close_burst"]["cr"]
    for adv,ward in ((False,None),(True,None),(True,"bludgeoning")):
        one,both,raw,cap=goristro_two_fights(enemy,adv,ward)
        if adv and ward:both=max(0.,both-interruption_bound())
        out.append(_row("具名路线","Wizard",4,"近距持续",17,"同一形态连续两战各三轮","两场各1 × "+enemy+"（XMM）",
          "完全变形巨牛魔；"+("既有8小时预见术" if adv else "无队友增益")+("、圣居指定龙类钝击易伤" if ward else ""),
          one,both,raw/3,cap/3,status="限定地形／进攻策略的送验见证" if adv and ward else _status(both),
          note="预存形态跨两战。龙采取输出、无躲闪；封闭战区确保每轮10尺内。心灵屏障＋石肤术防反制，资源与伤害上限证明见工作文档。角击不能击倒超巨型目标。"))
    one,both,raw,cap=goristro_two_fights(enemy,True,"bludgeoning",dodge=True)
    out.append(_row("防守策略反例","Wizard",4,"近距持续",17,"同一形态连续两战各三轮","两场各1 × "+enemy+"（XMM）",
                    "同一预见术与圣居；绿龙在执行主要攻击窗口前已采取躲闪",one,both,raw/3,cap/3,
                    status=_status(both),note="躲闪使预见优势相消；真正战斗的防守策略出现率未测，因此不授持续EX。"))
    for lv,enemy,benefit in ((19,"Colossus",True),(19,"Colossus",False),(20,"Tarrasque",True)):
        if int(cr(monster(enemy)))<=int(targets()[lv,"close_burst"]["cr"]):raise ValueError("未超本级高难预算")
        p,raw,cap,maximum=turret_weapon_vs_carapace(lv,enemy,foresight=benefit)
        out.append(_row("单一角色具名复核","ValorTurret",tier(lv),"近距爆发",lv,"固定勇气炮台一回合超预算",
                        enemy+"（XMM）","本体提前八环CME、七环灼热射线、如潮与护臂两次魔能爆、加速一击"+
                        ("、预见术" if benefit else "；撤去预见术"),p,"",raw,cap,status=_status(p),owner=cap,unit=0.,
                        note=f"两次武器攻击与16束射线。10尺站位，武器触及由巨化延伸；此配置可达最高{maximum}。泰拉斯奎对射线毫发无伤，忽略反弹时也不能击杀。"))
    # The published FRHoF long-circle ambush has a deterministic minimum and
    # zero general-encounter weight. Recheck both real creatures explicitly.
    for who,enemy,n,amount,kind,category in (
        ("Wizard / Sorcerer","Planetar",3,622,"fire","远程范围"),
        ("Sorcerer","Tarrasque",1,14424,"thunder","远程爆发")):
        m=monster(enemy);hp=m["hp"]["average"]
        fail=max(0.,min(1.,(19-modifier(m,"dex")-1)/20))
        if has_trait(m,"Magic Resistance"):fail*=fail
        if has_trait(m,"Legendary Resistance"):fail=0.
        if typed(m,kind,amount//2)<hp:raise ValueError("结阵最低半伤已不够清场")
        avg=3.5*amount
        mean=n*(fail*avg+(1-fail)*(avg-.5)/2)
        identities=who.split(" / ")+( ["Bard","Cleric/Arcana Domain/AU"] if enemy=="Planetar" else [])
        for identity in identities:
            access_note=(" 吟游诗人藉魔法奥秘准备七环延迟爆裂火球。" if identity=="Bard" else
                         " AU奥秘领域把七环法师选择用于延迟爆裂火球，独立于双流星的七环拟像配置。" if identity.startswith("Cleric/") else "")
            out.append(_row("旧结阵实名复测",identity,4,category,20,"恒久结阵预设伏击／延迟爆裂火球",
                            f"{n} × {enemy}（XMM）",f"{amount}d6，{kind}；已蓄满，真正处于范围。",
                            1.,"",mean,n*hp,0.,0.,status="条件EX",
                            note="即使伤害全为1且全部豁免成功也通过。通用遭遇的长时预设伏击权重为0。"+access_note))
    # Re-run the exact established setup from the publicly versioned routine.
    from ..boundaries import checks
    prior=checks(160000)
    for row in prior[:4]:
        p=row[11]
        out.append(_row("旧例复测","Fighter",4,"近距爆发",20,"单回合击杀超预算满血目标","Tarrasque（XMM，CR30）",
                        "巨化药水="+str(row[3])+"、预见术="+str(row[4])+"、神圣武器="+str(row[5])+
                        "、加速术="+str(row[6])+"、八环CME="+str(row[7]),p,"",row[9],row[10],
                        status=_status(p),note="原实名表同种子16万次；满血697、AC25。此表重新报告成功概率。"))
    from dpr.tarrasque_melee import ex_witnesses
    for proof in ex_witnesses():
        subjects=[proof["subject"]]
        if subjects==["EldritchKnight"]:subjects.append("Fighter/Eldritch Knight/XPHB")
        for identity in subjects:
            out.append(_row("20级泰拉斯奎近战实测",identity,4,"近距爆发",20,proof["task"],
                            "Tarrasque（XMM，CR30）",proof["loadout"],proof["prob"],"",
                            proof["raw"],proof["effective"],status=_status(proof["prob"]),
                            note=proof["note"]+" 具名对照 "+proof["evidence_id"]+"。",
                            owner=proof["owner_effective"],unit=proof["unit_effective"]))
    return out


def stage_rows():
    from .party_model import party_states
    out=[]
    for lvls,who,lane,task,predicate in (
        ((17,18,19,20),"Wizard / Bard","ranged_aoe","新制拟像的双九环流星爆",lambda s:s.spend and s.gear>=2 and s.special>=1),
        ((17,18,19,20),"Fighter","close_burst","泰拉斯奎／斩首刺青巨化预见全套",lambda s:s.spend and s.gear>=2 and s.special>=1 and s.allies>=2)):
        states={}
        for lv in lvls:
            w=math.fsum(p for state,p in party_states(lv,lane) if predicate(state))
            states[lv]=[(1-w,0.,0.),(w,0.,1.)]
        lo,hi=certificate(lvls,states)
        out.append(_row("特定路线的阶段界",who,4,CN[lane],"17–20",task,"同条件每一级均先宽放成功率=1",
                        "其余状态无此路线。已宽放所有常规构筑；未乘拟像选择率、存量或必需的队友先手等。",
                        lo=lo,hi=hi,status="该路线不足以给阶段EX",
                        note="此上界约束这条路线的整段贡献。身份的其他合法打法须用同一任务另行评估。"))
    # Only total level 19 simultaneously has the witnessed natural 8th slot
    # and a Colossus above that level's High CR. Level 20 has High CR 25.
    level19=math.fsum(p for state,p in party_states(19,"close_burst")
                      if state.spend and state.gear>=2 and state.special>=1 and state.allies>=1)
    turret={lv:[(w,0.,1.),(1-w,0.,0.)] for lv in range(17,21) for w in (level19 if lv==19 else 0.,)}
    lo,hi=certificate(tuple(turret),turret)
    out.append(_row("特定路线的阶段界","ValorTurret",4,"近距爆发","17–20","固定炮台八环CME一回合击杀超预算巨神兵",
                    "Colossus（XMM）","只在19级兼有八环且目标严格超预算。每个资源齐备状态宽放为必杀。",lo=lo,hi=hi,
                    status="该路线不足以给阶段EX",note="即使将所有资源机会也宽放到100%，仍最多1/4阶段等级。其他打法另核。"))
    # A self-copy retaining its ninth slot must have been created using the
    # seventh-level spell or its free boon use. Even universal adoption leaves
    # the ruby and twelve-hour opportunity from the central resources model.
    paid={lv:[(p,0.,1.),(1-p,0.,0.)] for lv in range(17,21) for p in
          ((.62 if lv<19 else .70)*.56,)}
    lo,hi=certificate(tuple(paid),paid)
    out.append(_row("独立制作的宽放界","Wizard / Bard",4,"远程范围","17–20","同一自身拟像保留两份九环",
                   "任意整组实名任务","假定所有人选对法术，已完成制作的复制人仍有九环且每次必杀，取消装备及先手门槛。",
                   lo=lo,hi=hi,status="该路线不足以给阶段EX",note="祈愿制作自身快照时已花掉复制人的九环。读法与费用参数见拟像工作文档。"))
    from .transformation import form_deployment_weight
    mass={lv:[(p,0.,1.),(1-p,0.,0.)] for lv in range(17,21)
          for p in (form_deployment_weight("Wizard",lv,None,"base"),)}
    lo,hi=certificate(tuple(mass),mass)
    out.append(_row("特定路线的阶段界","Wizard",4,"近距持续","17–20","预存完全变形巨牛魔＋圣居／预见术",
                    "任意同一高难两战任务","先宽放所有已部署形态均有正确形态、场地与队友。",lo=lo,hi=hi,
                    status="该路线不足以给阶段EX",note="实际拟像与形态选择互斥，且圣居与预见术还有独立费用。"))
    from .adoption import probabilities
    from dpr.simulacrum_funding import funding_weights
    levels=range(17,21)
    chances={}
    for level in levels:
        pool=probabilities("EldritchKnight",level)
        p=math.fsum(w*funding_weights("EldritchKnight",level,None,build).get("boon",0.)
                    for build,w in pool.items() if build.endswith("+simulacrum"))
        chances[level]=[(p,0.,1.),(1-p,0.,0.)]
    lo,hi=certificate(tuple(levels),chances)
    out.append(_row("特定路线的阶段界","EldritchKnight",4,"近距爆发","17–20","本人与自身拟像同回合击杀泰拉斯奎",
                    "Tarrasque（XMM，CR30）","按各等级的幻术恩惠选择率及该来源已制作拟像的机会。",lo=lo,hi=hi,
                    status="该路线不足以给阶段EX",note="上界宽放所有已制副本均有足够法术位、动作如潮、装备、先攻及支援。单人武器等其他路线可在其各自条件下成立。"))
    # Bound only these named mounted group-wipe routes. Other ways to defeat
    # the same targets remain separate and need their own stage evidence.
    from dpr.area_conditions import condition_distribution
    for cls in ("Bard","Wizard"):
        for t in (3,4):
            left,right=TIER_LEVELS[t-1]
            attainable={}
            for lv in range(left,right+1):
                windows=condition_distribution((cls,lv,None,"ordinary"),{"ring_pair","ring_steed"},"base","close_aoe")
                p=math.fsum(w for scope,w in windows.items() if lv>=15 and {"ring_pair","ring_steed"}<=scope)
                attainable[lv]=[(p,0.,1.),(1-p,0.,0.)]
            lower,upper=certificate(tuple(attainable),attainable)
            out.append(_row("特定路线的阶段界",cls,t,"近距范围",f"{left}–{right}","幻影驹搭载闪电之环，在同一前缘清场",
                            "T3 两名吸血鬼／T4 两条远古白龙","该角色已取得闪电之环、有可用幻影驹且两敌共边。",lo=lower,hi=upper,
                            status="该路线不足以给阶段EX",note="宽放所有合格场况均获胜。真实先攻、光照、目标身份、额外移动和支援会进一步限制兑现。"))
    return out


def expected_hp_ceiling(target_hp,expected_effective,per_target=None):
    """Markov necessity for a named action, using HP in the *same* actual task."""
    if target_hp<=0 or expected_effective<0:raise ValueError("需要正的任务血池与非负期望")
    bounds=[1.,expected_effective/target_hp]
    if per_target is not None:
        for hp,value in per_target:
            if hp<=0 or value<0:raise ValueError("逐敌血池或期望非法")
            bounds.append(value/hp)
    return min(bounds)


@lru_cache(None)
def long_deployment_bound(identity,stage):
    """Upper contribution of all routes that require a nonempty long deployment.

    This is not an upper bound on an unassisted class. If the initial deployment
    is absent, the same named break might still be accomplished via other moves.
    """
    from .adoption import probabilities
    from .catalog import catalog
    from .deployment import preparation
    spec=next((s for s in catalog() if s.key==identity),None)
    cls=(spec.cls if spec is not None else identity)
    if spec is not None and spec.name=="Eldritch Knight":cls="EldritchKnight"
    a,b=TIER_LEVELS[stage-1];level_mass=[]
    needed={"simulacrum","form","binding","ally","gate","hallow_site","magen"}
    if cls=="Artificer":
        from .artificer_elements import TIMING
        needed.update(tag for (_,lead,carry),tag in TIMING.items() if lead or carry)
    for lv in range(a,b+1):
        q=math.fsum(w*math.fsum(p for state,p in preparation(cls,lv,spec,opt)["base"].items()
                               if state & needed or any(tag.startswith("sim_") for tag in state))
                    for opt,w in probabilities(cls,lv,spec).items())
        if not 0<=q<=1+1e-12:raise ValueError((identity,lv,q))
        level_mass.append(min(1.,q))
    bound=math.fsum(level_mass)/len(level_mass)
    return bound,(max(0.,(.5-bound)/(1-bound)) if bound<1. else 0.)


def screen_rows(profiles,*,deployment=False):
    """All shipped individual numeric tiers/lanes crossing the raw-output screen.

    Keep concrete triggering view and source profile. A mixed deployment
    projection refers back to its condition rows; reaching a raw line is not a
    stage certificate. Unverified parts of a stage are deliberately [0,1].
    """
    rev={name:lane for lane,name in CN.items()}
    cells={}
    opener=gzip.open if str(profiles).endswith(".gz") else open
    with opener(profiles,"rt",encoding="utf-8-sig",newline="") as f:
        reader=csv.DictReader(f)
        views=("N","own","A","Xt","sacrifice") if deployment else tuple(VIEWS)
        required={"身份","等级","分项"}
        if deployment:
            required.update(("固定构筑","部署条件",*(v+"本体原始HP" for v in views),*(v+"部署原始HP" for v in views)))
        else:required.update(("配置",*(v+"原始DPR" for v in views)))
        if not required<=set(reader.fieldnames or ()):raise ValueError("待筛文件缺少逐级条件原始DPR列")
        for row in reader:
            level=int(row["等级"]);lane=rev[row["分项"]];kind=lane.rsplit("_",1)[1]
            ref=targets()[level,lane];size=ref["hp"]*ref["count"]
            key=(row["身份"],tier(level),lane)
            if key not in cells:cells[key]={"seen":set(),"hits":0,"levels":set(),"peak":None,"cheap":None}
            cell=cells[key];cell["seen"].add(level)
            for view in views:
                raw=(float(row[view+"本体原始HP"])+float(row[view+"部署原始HP"]) if deployment else float(row[view+"原始DPR"]))
                if not math.isfinite(raw) or raw<0:raise ValueError((key,view,raw))
                pct=100*raw/size
                if pct<RAW_EX_SCREEN_PERCENT[kind]:continue
                cell["hits"]+=1;cell["levels"].add(level)
                config=(row["固定构筑"]+"／"+row["部署条件"]) if deployment else row["配置"]
                route=row[view+"路线"]
                peak=(pct,level,view,config,route,raw)
                prior=cell["peak"]
                # Preserve the published, independently audited canonical tie.
                # Cite the least demanding equal peak in its own column.
                inexpensive=(views.index(view),level,config,route)
                if prior is None or pct>prior[0]:cell["cheap"]=inexpensive
                elif pct==prior[0]:cell["cheap"]=min(cell["cheap"],inexpensive)
                if prior is None or peak>prior:cell["peak"]=peak
    for (who,t,lane),cell in sorted(cells.items()):
        a,b=TIER_LEVELS[t-1]
        if not deployment and cell["seen"]!=set(range(a,b+1)):raise ValueError(("等级覆盖不齐",who,t,lane,cell["seen"]))
        peak=cell["peak"]
        if peak is None:continue
        pct,lv,view,config,route,raw=peak
        bound,floor=long_deployment_bound(who,t)
        ix,cheap_level,cheap_config,cheap_route=cell["cheap"]
        yield _row("逐部署原始送验" if deployment else "全表原始送验",who,t,CN[lane],",".join(map(str,sorted(cell["levels"]))),
                   "预筛：同类正式原始送验线","该级标准HP，不是实名复核",f"峰值{lv}级／{view}／{config}／{route}",
                   raw=raw,lo=0.,hi=1.,status="阶段待实证",deployment_bound=bound,nondeployment_floor=floor,
                   cheapest_peak=f"{cheap_level}级／{views[ix]}／{cheap_config}／{cheap_route}",
                   note=f"{cell['hits']}个配置×等级×资源投影达线；最高原始{pct:.8f}%。个人物品/牺牲投影仍要验证归因与可重现性。")



# These are audited, compatible source versions, indexed by the actual subclass
# shortName. A new publication or a hero's substituted chassis is checked anew.
INHERITANCE={
    "Wizard":{
        "XPHB":("Abjurer","Diviner","Evoker","Illusionist"),"FRHoF":("Bladesinger",),
        "TCE":("Scribes",),"AU":("Conjurer","Enchanter","Necromancer","Transmuter"),
        "EGW":("Chronurgy","Graviturgy"),"XGE":("War",)},
    "Bard":{
        "TCE":("Creation","Eloquence"),"XPHB":("Dance","Glamour","Lore","Valor"),
        "RHW":("Spirits",),"XGE":("Swords","Whispers"),"FRHoF":("Moon",)},
    "Sorcerer":{
        "XPHB":("Aberrant","Clockwork","Draconic","Wild Magic"),"XGE":("Divine Soul","Storm"),
        "RHW":("Shadow",),"FRHoF":("Spellfire",),"DSotDQ":("Lunar",)},
    "Fighter":{
        "AU":("Arcane Archer",),"FRHoF":("Banneret",),
        "XPHB":("Battle Master","Champion","Eldritch Knight","Psi Warrior"),"EGW":("Echo Knight",),
        "DnDBeyondDrops":("Sorrow Knight",),"TCE":("Rune Knight",),"XGE":("Cavalier","Samurai",)},
}
ZH_CLASS={"Wizard":"法师","Bard":"吟游诗人","Sorcerer":"术士","Fighter":"战士"}


def inherited_conditions(direct):
    """Publish compatible lower bounds as distinct, attributable CSV witnesses."""
    from .catalog import catalog
    for row in direct:
        parent=row["身份"]
        if row["判定"]!="条件EX" or parent not in INHERITANCE:continue
        task=row["任务"];target=row["目标"]
        swarm=(parent in ("Wizard","Bard") and task=="双九环流星爆同回合清场" and
               target in ("3 × Archmage（XMM）","3 × Mummy Lord（XMM）"))
        prelaid=(parent in ("Wizard","Sorcerer","Bard") and task=="恒久结阵预设伏击／延迟爆裂火球"
                 and ("Planetar" in target or parent=="Sorcerer" and "Tarrasque" in target))
        fighter=parent=="Fighter" and task=="单回合击杀超预算满血目标" and "Tarrasque" in target
        if not (swarm or prelaid or fighter):continue
        recipients=[s.key for s in catalog() if s.cls==parent and s.file_class==parent.lower() and
                    s.short in INHERITANCE[parent].get(s.source,())]
        if fighter:recipients.append("EldritchKnight")  # separate comparison identity in the matrix
        for child in recipients:
            desc="该版本可使用相同的职业施法、准备选择与真实资源，战斗中可不发动会妨碍此路线的自选特性。"
            if parent=="Fighter":desc="保留战士20攻击四次、动作如潮和原装备／支援。额外伤害与扩大重击范围只可能提高本职保守结果。"
            if child=="Wizard/War Magic/XGE":desc+=" 不在本回合受先前奥术偏转限制。"
            if child=="Sorcerer/Wild Magic Sorcery/XPHB":desc+=" 不选该次可选的狂野魔法浪涌。"
            yield {**row,"记录":"本职见证继承","身份":child,
                   "任务":f"继承本职条件EX（{ZH_CLASS[parent]}） · {task}",
                   "依据":f"原证人 {parent}／{row['等级']}级／{row['分项']}。"+desc+" 沿用可达下界，不授予阶段EX。"}


def named_burst_reference(path):
    """Keep a reproducible qualifying cold action even when a different action clears more HP on average."""
    best={}
    with gzip.open(path,"rt",encoding="utf-8-sig",newline="") as stream:
        for r in csv.DictReader(stream):
            p=float(r["满血一回合击杀率"])
            if p<.5:continue
            key=r["身份"],r["正式分项"]
            candidate=(p,float(r["有效削血HP"]))
            if key not in best or candidate>best[key][0]:best[key]=(candidate,r)
    for (subject,lane),((p,cap),r) in best.items():
        yield _row("20级泰拉斯奎当轮实测",subject,4,lane,20,"本人冷启动一回合击杀超预算满血目标",
                   "Tarrasque（XMM，CR30）",r["打法"],p,"",float(r["截断前期望HP"]),cap,
                   status=_status(p),note=r["动作与资源"]+" 站位 "+r["具名站位（尺）"]+" 尺，源自 "+r["来源"]+"。")


def write_records(path=DEST/"deployment-ex.csv",profiles=DEST/"profiles.csv.gz",deployment_profiles=None):
    import hashlib
    direct=named_rows()
    named_target=Path(path).with_name("tarrasque-20-routes.csv.gz")
    if named_target.is_file():direct.extend(named_burst_reference(named_target))
    from dpr.lightning_ring_ex import ex_witnesses as ring_witnesses
    rows=[*direct,*inherited_conditions(direct),*ring_witnesses(),*stage_rows()]
    if profiles is not None:
        profiles=Path(profiles)
        if not profiles.is_file():raise FileNotFoundError(profiles)
        digest=hashlib.sha256(profiles.read_bytes()).hexdigest()
        rows.extend(screen_rows(profiles))
        rows.append(_row("输入校验","","","","","逐级条件输入SHA256",profiles.name,digest,
                         status="同版数据定位",note="官方发布数值变更时用新profiles重新筛查。"))
    if deployment_profiles is None and profiles is not None:
        adjacent=Path(profiles).with_name("deployment-profiles.csv.gz")
        if adjacent.is_file():deployment_profiles=adjacent
    if deployment_profiles is not None:
        deployment_profiles=Path(deployment_profiles)
        rows.extend(screen_rows(deployment_profiles,deployment=True))
        rows.append(_row("输入校验","","","","","逐部署条件输入SHA256",deployment_profiles.name,
                         hashlib.sha256(deployment_profiles.read_bytes()).hexdigest(),status="同版数据定位"))
    path=Path(path);tmp=path.with_suffix(".csv.part")
    with tmp.open("w",encoding="utf-8-sig",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=COLUMNS);writer.writeheader();writer.writerows(rows)
    tmp.replace(path)
    return Counter(r["记录"] for r in rows)


def published_certificates(path):
    """Read only named proofs, never promote a raw screen to a rank."""
    levels={};stages={}
    if Path(path).is_file():
        with Path(path).open(encoding="utf-8-sig",newline="") as f:
            for row in csv.DictReader(f):
                if row["判定"]!="条件EX":continue
                lv=int(row["等级"]);category=row["分项"];stage=int(row["Tier"])
                if category not in CN.values() or lv not in range(1,21) or tier(lv)!=stage:
                    raise ValueError(("实名证明的等级／阶段／分项不一致",row["身份"],lv,stage,category))
                chance=row.get("两战均成功率") if category.endswith("持续") else row.get("单场或单回合成功率")
                if not chance or not .5<=float(chance)<=1.:raise ValueError(("条件EX缺少达标成功率",row["身份"],chance))
                target=f"{row['任务']} · {row['目标']}"
                # Earlier results encoded a shared routine as "Wizard / Sorcerer".
                # Bare slashes inside genuine class/subclass/source keys belong
                # to one rules object and are deliberately preserved.
                for owner in dict.fromkeys(s.strip() for s in row["身份"].split(" / ")):
                    if not owner:raise ValueError("实名证明没有角色身份")
                    by_level=levels.setdefault((owner,lv,category),[])
                    by_stage=stages.setdefault((owner,stage,category),[])
                    if target not in by_level:by_level.append(target)
                    entry=f"{lv}级 {target}"
                    if entry not in by_stage:by_stage.append(entry)
    return ({k:" / ".join(v) for k,v in levels.items()},
            {k:" / ".join(v) for k,v in stages.items()},verified_keys(STAGE_PROOFS))


def main():
    parser=argparse.ArgumentParser(description="具名DPR破界见证、资源上界与全表原始送验")
    parser.add_argument("--profiles",type=Path,default=DEST/"profiles.csv.gz")
    parser.add_argument("--deployment-profiles",type=Path,default=None)
    parser.add_argument("--output",type=Path,default=DEST/"deployment-ex.csv")
    args=parser.parse_args()
    print(dict(write_records(args.output,args.profiles,args.deployment_profiles)))


if __name__=="__main__":
    main()
