"""同一卡在 T2 四种控场任务上的目标达成率，使用有理数精确计算。"""
from fractions import Fraction as F

from measure import HERE, WEIGHTS, ALTERNATIVES, score, band, check, saving_throw, attack_chance
from seats import LEVELS, SUBJECTS, Card, advantage, batteries, csvdata, exact

CASTERS = ("法师", "剑咏者", "重力魔法")
PEOPLE = (*SUBJECTS, "牧师", "武僧")
SCENES = ("中心", "速度30", "速度40", "发令者免疫魅惑且非类人", "治疗者另备治愈真言", "治疗者已用传奇抗力", "三名游荡者均带制毒工具")
BASE = (F(0), F(0), F(0), F(1,2))
TASKS = ("原地发令", "三人过道", "阻止救治", "两次校准")


def passes_resistance(probs, charges):
    """每个事件成功都足以否决敌方任务。对手可在已知失败后花 LR。"""
    mass = [F(1)]
    for p in probs:
        old=mass
        mass=[F(0)]*(len(old)+1)
        for n,v in enumerate(old):
            mass[n]+=v*(1-p)
            mass[n+1]+=v*p
    return sum(mass[charges+1:],F(0))


def at_least_one(p,n):
    return 1-(1-p)**n


def fail(dc,bonus):
    return 1-saving_throw(dc,bonus)


def pick(options):
    # 同值依顺序取较少消耗或较简单的有效路线。
    return max(options,key=lambda item:item[0])


def control_baseline(level,scene):
    # 普通替补也能用一次徒手打击擒抱。对方还能花一次传奇抗力时无法单独破防。
    grapple=fail(8+(2+(level-1)//4)-1,2) if scene=="治疗者已用传奇抗力" else F(0)
    return (F(0),F(0),grapple,BASE[3])


def runner(name,level,fast,pb,primary):
    if name in SUBJECTS:
        return batteries(Card(name,level),False,False,fast_runner=fast)[1][1][1], (
            "轻弩瞄准＋摔绊" if fast and name in SUBJECTS[:3] else
            "轻弩瞄准" if name in SUBJECTS[:3] else "蛛网封三道")
    if name=="牧师":
        if level>=9:
            return F(1),"疫病虫群的困难地形"
        return fail(8+pb+primary,2),"三环命令术令三人停下"
    # 两次投掷匕首，至多一次震慑拳。成功豁免的走卒仍减半速度。
    return at_least_one(attack_chance(16,primary+pb),2)/3,"两次投匕，震慑一次"


def tasks(name,level,scene,*,intervention=True):
    pb=2+(level-1)//4
    primary=4+(level>=8)
    dc=8+pb+primary
    rogue=name in SUBJECTS[:3]
    monk=name=="武僧"
    cleric=name=="牧师"
    charm_immune=scene=="发令者免疫魅惑且非类人"
    heal_bonus=scene=="治疗者另备治愈真言"
    charges=int(scene!="治疗者已用传奇抗力")
    wis=fail(dc,2)
    con=fail(dc,3)
    cha=fail(dc,0)
    hit=attack_chance(16,primary+pb)
    empty=(F(0),"本卡不能及时阻断")
    if rogue:
        a=empty
    elif monk:
        # 本卡感知16。震慑 DC 用感知，擒抱 DC 可用敏捷。
        stun=fail(8+pb+3,3)
        a=(at_least_one(hit,4+(level>=10))*stun,"近身多次攻击，命中后震慑")
    elif cleric:
        a=pick([(wis,"命令停下"),(cha,"放逐术")] if level>=7 else [(wis,"命令停下")])
    else:
        a=empty if charm_immune else (wis,"催眠图纹")
    slow=runner(name,level,False,pb,primary)
    fast=runner(name,level,True,pb,primary)
    b=slow if scene=="速度30" else fast if scene=="速度40" else ((slow[0]+fast[0])/2,slow[1]+"／"+fast[1] if slow[1]!=fast[1] else slow[1])

    # 对手一旦无法用动作接触伤员就支付传奇抗力。变体中有附赠远距治疗时，
    # 单独擒抱带离不再迫使其付抗力，单反应也防不住两次施法。
    grapple=fail(8+pb+(primary if monk else -1),2)
    counter=level>=6 and name in CASTERS
    reflex=[con] if counter and not heal_bonus else []
    tries=4+(level>=10) if monk else 2 if name=="剑咏者" and level>=6 else 1
    attempts=[grapple]*tries
    c_options=[empty]
    if not heal_bonus:
        c_options.append((passes_resistance(attempts+reflex,charges),"擒抱并拖离"+("，另留反制" if reflex else "")))
    if monk:
        # 单次震慑只可能消耗一份 LR；另备远距治疗时普通擒抱允许对手保留它。
        c_options.append((passes_resistance([a[0]],charges),"震慑治疗者"))
    elif not rogue:
        control=cha if cleric and level>=7 else wis
        c_options.append((passes_resistance([control]+reflex,charges),
                          ("命令／放逐" if cleric else "催眠图纹")+("，另留反制" if reflex else "")))
    if cleric and not heal_bonus:
        c_options.append((F(1),"沉默覆盖固定伤员"))
    if cleric and level>=10 and heal_bonus and intervention:
        # 圣居触地点在固定伤员处。治愈真言要求施术者离伤员不超过 60 尺。
        c_options.append((F(1),"当日神圣干预，伤员处60尺静默圣居"))
    if name in CASTERS and level>=9:
        c_options.append((F(1),"力场墙封住伤员"))
    c=pick(c_options)
    baseline=BASE[3]
    if rogue and (name=="刺客" or scene=="三名游荡者均带制毒工具"):
        # 已处于稳定瞄准位置。淬毒要先命中，再败体质豁免，第一回合末可重豁免。
        p=advantage(hit)*con
        d=(baseline+F(1,4)*p*(1+con)/2,"诡诈打击淬毒，保留第二轮重豁免")
    elif monk:
        p=at_least_one(hit,3)*stun
        d=(baseline+(1-baseline)*p/2,"一功力震慑，覆盖第一回合")
    elif cleric:
        d=(baseline+(1-baseline)*wis/2,"一环命令，覆盖第一回合")
    else:
        d=(baseline,"保留原有专注，沿用普通失败率")
    return a,b,c,d


def products():
    levels=[]
    stages=[]
    for name in PEOPLE:
        for scene in SCENES:
            results=[]
            for level in LEVELS:
                choices=tasks(name,level,scene)
                u=tuple(F(p) for p,label in choices)
                results.append(u)
                base=control_baseline(level,scene)
                levels.append([name,level,scene,*map(exact,base),*map(exact,u),
                               *[label for _,label in choices],exact(score(base,u))])
            avg=tuple(sum(c)/len(LEVELS) for c in zip(*results))
            base=tuple(sum(c)/len(LEVELS) for c in zip(*(control_baseline(lv,scene) for lv in LEVELS)))
            raw=sum(w*x for w,x in zip(WEIGHTS,avg))
            value=score(base,avg)
            stages.append([name,"T2",scene,*map(exact,avg),exact(raw),exact(value),f"{float(value):.3f}",band(value),
                           *(f"{float(v):.3f} {band(v)}" for weights in ALTERNATIVES for v in [score(base,avg,weights)])])
    return {"control-levels.csv":csvdata(["人物","等级","情形",*"bA bB bC bD uA uB uC uD".split(),*TASKS,"缺口分"],levels),
            "control-tiers.csv":csvdata(["人物","Tier","情形",*"uA uB uC uD".split(),"队伍达成%","缺口精确分","显示分","试档","50/20/15/15","30/25/30/15"],stages)}


def archers(name,lv,helper=False,kit=False):
    """三名弓手各射一箭。自然失手已由对照交付。己方全身掩护能挡实体箭。"""
    primary=4+(lv>=8)
    pb=2+(lv-1)//4
    dc=8+pb+primary
    hit=attack_chance(16,6)
    miss=1-hit
    own_hit=attack_chance(16,pb+primary)
    if name in SUBJECTS[:3]:
        if name=="刺客" or kit:
            poisoned=advantage(own_hit)*fail(dc,3)
            return miss+poisoned*(hit-hit**2)/3,"淬毒使一名弓手攻击劣势"
        return miss,"弓手起立后仍可射箭"
    if name=="武僧":
        stun=at_least_one(own_hit,2)*fail(8+pb+3,3)
        return miss+hit*stun/3,"投匕震慑一人"
    p=fail(dc,2)
    if name=="牧师":
        return miss+hit*p,"三环命令停下"
    stopped=p-(1-(1-p)**3)/3 if helper else p
    options=[(miss+hit*stopped,"催眠图纹"+("，援手摇醒一人" if helper else "")),
             (miss+(hit-hit**2)*fail(dc,2),"蛛网束缚使射击劣势")]
    if lv>=9:options.append((F(1),"力场墙给目标全身掩护"))
    return pick(options)


def walking_pair(name,lv):
    """A 给单个走卒完整资源，D 给同速的三次任务合计一份余量。"""
    if name in SUBJECTS:
        rows=[batteries(Card(name,lv),False,False,fast_runner=f)[1][1] for f in (False,True)]
        return tuple((rows[0][i]+rows[1][i])/2 for i in (0,3))
    primary=4+(lv>=8)
    pb=2+(lv-1)//4
    if name=="牧师":
        wis=fail(8+pb+primary,2)
        once=F(1) if lv>=9 else fail(8+pb+primary,0) if lv>=7 else wis
        return once,wis/3
    two=at_least_one(attack_chance(16,pb+primary),2)
    # 三次投掷机会中，整轮均未命中时并未消费那一点功力。
    return two,at_least_one(two,3)/3


def balanced_files():
    raw=[]
    summary=[]
    modes=(("等值配对",F(1,2),False,False),("地面偏少",F(1,4),False,False),
           ("地面偏多",F(3,4),False,False),("弓手有援手",F(1,2),True,False),
           ("游荡者补齐工具",F(1,2),False,True),("干预已用或已有圣居",F(1,2),False,False))
    for name in PEOPLE:
        for mode,share,helper,kit in modes:
            bases=[]
            values=[]
            for lv in LEVELS:
                ground,repeat=walking_pair(name,lv)
                core=tasks(name,lv,"三名游荡者均带制毒工具" if kit else "中心")
                healer=tasks(name,lv,"治疗者另备治愈真言",intervention=mode!="干预已用或已有圣居")[2][0]
                bow,label=archers(name,lv,helper,kit)
                components=(ground,core[0][0],core[1][0],bow,core[2][0],healer,repeat,core[3][0])
                u=(share*ground+(1-share)*core[0][0],share*core[1][0]+(1-share)*bow,
                   (core[2][0]+healer)/2,share*repeat+(1-share)*core[3][0])
                b=(F(0),(1-share)*(1-attack_chance(16,6)),F(0),(1-share)*BASE[3])
                bases.append(b)
                values.append(u)
                raw.append([name,lv,mode,*map(exact,components),label,*map(exact,b),*map(exact,u),exact(score(b,u))])
            b,u=(tuple(sum(col)/len(rows) for col in zip(*rows)) for rows in (bases,values))
            g=score(b,u)
            summary.append([name,"T2",mode,exact(sum(w*x for w,x in zip(WEIGHTS,b))),
                            exact(sum(w*x for w,x in zip(WEIGHTS,u))),exact(g),f"{float(g):.3f}",band(g)])
    return {"control-paired-levels.csv":csvdata(["人物","等级","题组","单体拦路","原地发令","三人过道","三人射击",
             "仅接触治疗","兼有远距治疗","三次拦路","两次校准","射击题手段",*"bA bB bC bD uA uB uC uD".split(),"缺口分"],raw),
            "control-paired-tiers.csv":csvdata(["人物","Tier","题组","共同参照达成%","人物达成%","缺口精确分","显示分","试档"],summary)}


def holdouts():
    # 单独改变地形、援手或反应时点，不从附题推导职业字母。
    archer_hit=attack_chance(16,6)
    hit=attack_chance(16,7)
    flat=1-archer_hit
    wizard=archers("法师",7)[0]
    aide=archers("法师",7,True)[0]
    cases=[("重力魔法","7级保留原专注，冷冻射线对一名弓手，后方平地",flat,flat),
           ("重力魔法","同一箭位后是深井，后推5尺后当轮不能返回或射击",flat,flat+archer_hit*hit),
           ("法师","三名弓手中有一名额外援手在齐射前摇醒一人",wizard,aide),
           ("牧师","7级保留专注，阻止敌人在自己下回合前用预备反应发令，长休换入 WoW Psychic Horror",0,fail(15,2)),
           ("牧师","同一反应，目标免疫恐慌或为该豁免留有传奇抗力",0,0),
           ("牧师","10级双治疗路线，比较当日干预已用与可开60尺静默圣居",tasks("牧师",10,"治疗者另备治愈真言",intervention=False)[2][0],tasks("牧师",10,"治疗者另备治愈真言")[2][0])]
    return {"control-holdouts.csv":csvdata(["席位","条件","参照完成率","本条件完成率","差pp"],
            [[n,case,exact(b),exact(u),exact(100*(u-b))] for n,case,b,u in cases])}


def verify():
    assert passes_resistance([F(3,5)]*4,1)==1-F(2,5)**4-4*F(3,5)*F(2,5)**3
    assert tasks("法师",7,"中心")[2][0]==F(3,5)*F(11,20)
    assert tasks("法师",7,"治疗者另备治愈真言")[2][0]==0
    assert tasks("法师",9,"治疗者另备治愈真言")[2][0]==1
    assert tasks("牧师",9,"治疗者另备治愈真言")[2][0]==0
    assert tasks("牧师",10,"治疗者另备治愈真言")[2][0]==1
    for lv in LEVELS:
        for name in PEOPLE:
            normal=[p for p,_ in tasks(name,lv,"中心")]
            assert all(b<=u<=1 for b,u in zip(BASE,normal))
            assert tasks(name,lv,"治疗者已用传奇抗力")[2][0]>=normal[2]
            assert tasks(name,lv,"治疗者另备治愈真言")[2][0]<=normal[2]
            assert archers(name,lv,True)[0]<=archers(name,lv)[0]


if __name__=="__main__":
    import argparse
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    check_files=parser.parse_args().check
    verify()
    for name,content in (products()|balanced_files()|holdouts()).items():
        raw=content.encode("utf-8-sig")
        path=HERE/name
        if check_files:
            if path.read_bytes()!=raw:raise SystemExit(f"{name} 需复算")
        else:
            path.write_bytes(raw)
        print(f"{name}: {len(content.splitlines())-1}")
