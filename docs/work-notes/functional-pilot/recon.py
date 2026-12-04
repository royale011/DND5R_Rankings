"""六个可取得九环法术的席位，1–20 级情报实测。通过 --check 验证随文数据。"""
import argparse
from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache
from itertools import product

from measure import HERE, WEIGHTS, band, check, score
from recon_cards import (NAMES, SHEETS, WINDOWS, TIERS, SPELLS, ARCANA, access,
                         native, pb, prepared, primary, tier, validate_cards, wizard_book, wizard_extra)
from seats import csvdata

OBS_DC=(12,15,17,19)
DOC_DC=(15,20,22,24)


@dataclass(frozen=True)
class Result:
    p: F
    how: str
    expense: int=0


def best(options):
    return max(options,key=lambda row:(row.p,-row.expense))


def delegated(cls,lv,skill):
    """政府文员（+2）可以替考。诗人必须把激励给另一个生物。"""
    stat=primary(lv) if (skill=="察觉" and cls in ("Cleric","Druid")) or (skill=="调查" and cls=="Wizard") else (
        1 if skill=="察觉" or cls in ("Cleric","Druid") else 0)
    expert=(cls=="Wizard" and lv>=2 and skill=="调查") or (
        cls=="Bard" and lv>=(2 if skill=="察觉" else 9))
    return [("本人",stat+(1+expert)*pb(lv),expert),("文员",2,False)]


@lru_cache(None)
def chance(dc,modifier,adv=False,guidance=False,die=0):
    total=F(0)
    aids=range(1,die+1) if die else (0,)
    guides=(1,2,3,4) if guidance else (0,)
    for die_roll,guide in product(aids,guides):
        p=check(dc,modifier+die_roll+guide)
        total+=1-(1-p)**2 if adv else p
    return total/(len(aids)*len(guides))


def checks(cls,lv,sheet,window,skill,*,no_ninth=False,task_tier=None,own_reader=None,access_now=None,wish_now=None,
           familiar_now=None,guide_now=None):
    daily=skill=="调查"
    count=3 if daily else 1
    ready=daily or window!=WINDOWS[0]
    dc=(DOC_DC if daily else OBS_DC)[(task_tier or tier(lv))-1]
    readers=delegated(cls,lv,skill)
    if own_reader is not None:readers[0]=own_reader
    familiar=(cls in ("Wizard","Warlock") or (cls=="Druid" and lv>=2)) if familiar_now is None else familiar_now
    if not daily and familiar:
        readers.append(("鹰" if sheet==SHEETS[1] else "猫头鹰",6 if sheet==SHEETS[1] else 5,False))
    has_guide=ready and (cls in ("Cleric","Druid","Warlock") if guide_now is None else guide_now)
    inspiration=(6+2*(lv>=5)+2*(lv>=10)+2*(lv>=15)) if cls=="Bard" and ready else 0

    def roll(reader,*,adv=False,guide=has_guide,expert_bonus=0):
        who,mod,_=reader
        return chance(dc,mod+expert_bonus,adv,guide,inspiration if who!="本人" else 0)

    def abilities(name):
        if access_now is not None:return access_now(name,ready)
        direct=access(cls,lv,sheet,name,window)
        if direct and (not no_ninth or SPELLS[name]["level"]!=9):
            return direct
        wish=bool(access(cls,lv,sheet,"Wish",window)) or (cls=="Cleric" and lv==20)
        if ready and not no_ninth and wish and SPELLS[name]["level"]<=8 and name!="Moment of Prescience":
            return "祈愿复制"
        return ""

    mastery=ready and abilities("Enhance Ability")=="法术精通"
    ordinary=[Result(roll(r),r[0]+("＋神导" if has_guide else "")+
                     ("＋诗人激励" if r[0]!="本人" and inspiration else "")) for r in readers]
    if mastery:
        ordinary.extend(Result(roll(r,adv=True,guide=False),r[0]+"＋随用强化属性") for r in readers)
    normal=best(ordinary)
    options=[normal]
    def add_buff(name,mode,reader,max_uses,value):
        uses=min(count,max_uses)
        total=(uses*value+(count-uses)*normal.p)/count
        notes=("＋激励" if inspiration and reader[0]!="本人" else "")
        if name=="Foresight" and has_guide:notes+="＋神导"
        options.append(Result(total,f"{reader[0]} {mode} {name}{notes}（{uses}/{count}）",9 if mode=="祈愿复制" else SPELLS[name]["level"]))

    if ready:
        for spell in ("Enhance Ability","Foresight"):
            mode=abilities(spell)
            if mode:
                uses=count if spell=="Foresight" or mode=="法术精通" else 2 if cls=="Sorcerer" and sheet==SHEETS[1] and mode!="祈愿复制" else 1
                for reader in readers:
                    value=roll(reader,adv=True,guide=has_guide and spell=="Foresight")
                    add_buff(spell,mode,reader,uses,value)
        # 借祈愿重现 XGE 技能强化。已有专精不能再加一次。文员 +2 来自属性。
        wish=(access(cls,lv,sheet,"Wish",window) or (cls=="Cleric" and lv==20)) if wish_now is None else wish_now
        if wish and not no_ninth and not readers[0][2]:
            value=roll(readers[0],guide=False,expert_bonus=pb(lv))
            options.append(Result((value+(count-1)*normal.p)/count,"本人 祈愿复制技能强化（1次）",9))
        if not daily and (access_now("Polymorph",ready) if access_now is not None else access(cls,lv,sheet,"Polymorph",window)):
            # 变为鹰占专注，形态数据中的察觉为 +6。选择文员受术时可以另领诗人激励。
            hawk=chance(dc,6,die=inspiration)
            options.append(Result(hawk,"变形术让文员以鹰的感官观察",4))

    # 当即能用的反应。限定一次有环效果时，三份文件只在实际失败后消费机会。
    moment=abilities("Moment of Prescience")
    if moment and 20+readers[0][1]>=dc:
        _,mod,_=readers[0]
        own=max(roll(readers[0]),roll(readers[0],adv=True,guide=False)) if mastery else roll(readers[0])
        remaining=F(0)
        for n in range(1,count+1):
            hold=normal.p+remaining
            try_self=own*(1+remaining)+(1-own)*(1+(n-1)*normal.p)
            remaining=max(hold,try_self)
        options.append(Result(remaining/count,"本人 "+moment+" Moment of Prescience，失败后改骰",8))
    return best(options)


def route(cls,lv,sheet,window,name,*,ritual=False,no_ninth=False,focus=True):
    mode=access(cls,lv,sheet,name,window,ritual_time=ritual)
    if mode and ((focus or mode=="神圣干预") and (SPELLS[name]["level"]<9 or not no_ninth)):
        return mode
    if cls=="Cleric" and lv>=10 and native(cls,name) and SPELLS[name]["level"]<=5:
        return "神圣干预"
    wish=access(cls,lv,sheet,"Wish",window)
    if (wish or (cls=="Cleric" and lv==20)) and not no_ninth and SPELLS[name]["level"]<=8:
        return "祈愿复制" if wish else "进阶神圣干预复制"
    return ""


def missions(cls,lv,sheet,window,*,unknown_oracle=False,no_ninth=False,no_hourglass=False,
             clear_divination=False,extra_book=False,ritual_training=False,task_tier=None):
    t=task_tier or tier(lv)
    zero=Result(F(0),"当前卡在时限内没有取得证据的路线")
    opts_b=[zero]
    opts_c=[zero]
    def spell(options,name,*,ritual=False,focus=True,prob=F(1)):
        mode=route(cls,lv,sheet,window,name,ritual=ritual,no_ninth=no_ninth,focus=focus)
        if mode:
            cost=9 if "复制" in mode else 6 if "神圣干预" in mode else (
                0 if ritual and SPELLS[name].get("meta",{}).get("ritual") or mode in ("联络宗主","坟茔殁语") else SPELLS[name]["level"])
            if ritual and SPELLS[name].get("meta",{}).get("ritual") and mode in ("常备","长休换备","从书换备","重结书契","德鲁伊语常备"):
                mode+="仪式"
            options.append(Result(prob,mode+" "+name,cost))

    if t==1:
        if cls in ("Wizard","Warlock") or (cls=="Druid" and lv>=2):
            opts_b.append(Result(F(1),"已到岗的使魔实地查看"))
        spell(opts_b,"Speak with Animals",ritual=True)
    elif t==2:
        spell(opts_b,"Clairvoyance")
        spell(opts_b,"Scrying",focus=False)  # 此阶段有100 GP玻璃眼，同一预算没有千金探知法器。
        if extra_book and cls=="Wizard" and window in WINDOWS[2:] and lv>=5:
            opts_b.append(Result(F(1),"已从导师法术书抄录，换备 Clairvoyance",3))
    elif t==3:
        spell(opts_b,"Speak with Dead")
        if cls=="Cleric":
            opts_b.append(Result(F(1),"神圣干预以一个动作还魂并询问",7))
    else:
        spell(opts_b,"Scrying")  # 同位面1500英里外，施术者本人到访过的地点。

    if t<=2:
        # 通晓语言作用于自身，能提前施放；两分钟的现场不足以从头开始仪式。
        spell(opts_c,"Comprehend Languages",ritual=(t==1 or window!=WINDOWS[0]))
        if ritual_training and cls=="Druid" and lv>=4:
            opts_c.append(Result(F(1),"仪式施法者常备通晓语言，可用快速仪式"))
    elif t==3:
        spell(opts_c,"Commune with Nature",ritual=True)
        if not unknown_oracle:
            spell(opts_c,"Commune",ritual=True)
            if cls=="Warlock" and lv>=9:
                opts_c.append(Result(F(1),"联络宗主，自动通过异界探知的豁免",5))
            else:
                mode=route(cls,lv,sheet,window,"Contact Other Plane",ritual=True,no_ninth=no_ninth)
                if mode:
                    # 法师和德鲁伊有智力豁免熟练。祈愿复制也须结算效果里的豁免。
                    intelligence=primary(lv) if cls=="Wizard" else 1 if cls in ("Cleric","Druid") else 0
                    bonus=intelligence+(pb(lv) if cls in ("Wizard","Druid") else 0)
                    opts_c.append(Result(check(15,bonus),mode+" Contact Other Plane，智力豁免",5))
            if clear_divination:spell(opts_c,"Divination",ritual=True)
    elif not no_hourglass:
        spell(opts_c,"Hindsight")
    return (checks(cls,lv,sheet,window,"察觉",no_ninth=no_ninth,task_tier=t),best(opts_b),best(opts_c),
            checks(cls,lv,sheet,window,"调查",no_ninth=no_ninth,task_tier=t))


def baseline(lv,task_tier=None):
    t=(task_tier or tier(lv))-1
    return (check(OBS_DC[t],2),F(0),F(0),check(DOC_DC[t],2))


def summarize(rows,cls,t,sheet,window,task_tier=None):
    base,actual=zip(*[(baseline(lv,task_tier),tuple(x.p for x in row)) for lv,row in rows])
    b,u=(tuple(sum(col)/len(group) for col in zip(*group)) for group in (base,actual))
    value=score(b,u)
    return [NAMES[cls],f"T{t}",sheet,window,*map(str,b),*map(str,u),str(value),f"{float(value):.3f}",band(value)]


def joint_file():
    rows=[]
    for lv in range(5,11):
        for buffer in (False,True):
            known="Clairvoyance" in wizard_book(lv,SHEETS[0])
            fixed="Clairvoyance" in prepared("Wizard",lv,SHEETS[0])
            # 两项都已告诉人物。只可换一道。通晓语言是作用于本人的不专注仪式。
            both=known and (fixed or buffer)
            method=("换备鹰眼术，先用书中仪式读文" if buffer and known and not fixed else
                    "留常备鹰眼术，换备通晓语言" if fixed else "换备通晓语言或只查远室")
            rows.append(["T2远室与译文","法师",lv,SHEETS[0],"短休后留12分钟" if buffer else "短休结束立即接题",
                         method,1+int(both),int(both)])
    for cls in NAMES:
        for lv in range(17,21):
            for sheet in SHEETS:
                accessible=bool(route(cls,lv,sheet,WINDOWS[3],"Hindsight"))
                rows.append(["T4两地历史现场",NAMES[cls],lv,sheet,WINDOWS[3],"同一日，两次间隔超过一小时",
                             int(accessible),0])
    return csvdata(["同日任务","职业","等级","投入","时机","分配","能完成几项（共2项）","两项均成"],rows)


def output():
    levels=[]
    stages=[]
    loadouts=[]
    sensitivity=[]
    fixed=[]
    for cls in NAMES:
        for sheet in SHEETS:
            for lv in range(1,21):
                extra=[]
                if cls=="Wizard":
                    mastery,signature=wizard_extra(lv,sheet)
                    extra=[*("精通 "+x for x in mastery),*("招牌 "+x for x in signature)]
                if cls=="Druid":extra=["德鲁伊语 Speak with Animals"]
                if cls=="Warlock":
                    extra=["书契 Find Familiar / Detect Magic / Guidance（短或长休可重选）"]
                    if lv>=9:extra.append("宗主 Contact Other Plane")
                    if sheet==SHEETS[1] and lv>=7:extra.append("坟茔殁语 Speak with Dead")
                if cls=="Bard" and lv==20:extra=["Power Word Heal","Power Word Kill"]
                loadouts.append([NAMES[cls],lv,sheet," / ".join(prepared(cls,lv,sheet))," / ".join(extra),
                                 " / ".join(wizard_book(lv,sheet)) if cls=="Wizard" else "",
                                 " / ".join(v for k,v in ARCANA.items() if k<=lv) if cls=="Warlock" else ""])
            for t,(lo,hi) in enumerate(TIERS,1):
                for window in WINDOWS:
                    group=[]
                    for lv in range(lo,hi+1):
                        result=missions(cls,lv,sheet,window)
                        group.append((lv,result))
                        levels.append([NAMES[cls],f"T{t}",lv,sheet,window,*map(str,baseline(lv)),
                                       *(str(x.p) for x in result),*(x.how for x in result)])
                    stages.append(summarize(group,cls,t,sheet,window))
                    if sheet==SHEETS[0]:
                        same=[(lv,missions(cls,lv,sheet,window,task_tier=2)) for lv in range(lo,hi+1)]
                        fixed.append(summarize(same,cls,t,sheet,window,2))
                    variants={2:([("抄书已付费",{"extra_book":True})] if cls=="Wizard" else
                                 [("4级选择仪式施法者",{"ritual_training":True})] if cls=="Druid" else []),
                              3:[("神祇与宗主不知答案",{"unknown_oracle":True}),("预言术给出可核验地点",{"clear_divination":True})],
                              4:[("九环另有用途",{"no_ninth":True}),("未获500GP沙漏",{"no_hourglass":True})]}
                    for label,options in variants.get(t,()):
                        variant=[(lv,missions(cls,lv,sheet,window,**options)) for lv in range(lo,hi+1)]
                        sensitivity.append([label,*summarize(variant,cls,t,sheet,window)])
    headers=["职业","Tier","投入","时机",*"bA bB bC bD uA uB uC uD".split(),"缺口精确分","显示分","试档"]
    return {"recon-levels.csv":csvdata(["职业","Tier","等级","投入","时机",*"bA bB bC bD uA uB uC uD".split(),"观察手段","取证手段","权限手段","调查手段"],levels),
            "recon-tiers.csv":csvdata(headers,stages),
            "recon-stress.csv":csvdata(["条件",*headers],sensitivity),
            "recon-loadouts.csv":csvdata(["职业","等级","投入","普通名额内的固定常备","相关职业特给","已有法术书","已选秘奥"],loadouts),
            "recon-fixed-t2.csv":csvdata(headers,fixed),
            "recon-joint.csv":joint_file()}


def verify():
    validate_cards()
    for cls in NAMES:
        for lv in range(1,21):
            for sheet in SHEETS:
                values=[tuple(x.p for x in missions(cls,lv,sheet,w)) for w in WINDOWS]
                assert all(0<=b<=a<=1 for result in values for b,a in zip(baseline(lv),result))
                assert all(x<=y for prev,nxt in zip(values,values[1:]) for x,y in zip(prev,nxt)),(cls,lv,sheet,values)
    # 逐级复现首轮同一张法师卡的两个端点。
    from seats import Card,batteries
    for lv in range(5,11):
        for w,notice in ((WINDOWS[0],False),(WINDOWS[2],True)):
            want=batteries(Card("法师",lv),notice,False)[2]
            got=missions("Wizard",lv,SHEETS[0],w)
            assert tuple(x.p for x in got)==want[1] and baseline(lv)==want[0]


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check",action="store_true")
    opts=parser.parse_args()
    verify()
    for name,content in output().items():
        raw=content.encode("utf-8-sig")
        path=HERE/name
        if opts.check:
            if path.read_bytes()!=raw:raise SystemExit(f"{name} 需复算")
        else:path.write_bytes(raw)
        print(f"{name}: {len(content.splitlines())-1}")
