"""Costed alternatives on the same ability checks; all die faces are enumerated."""
from collections import Counter
from functools import cache
from math import prod
from pathlib import Path
import json
from official_func_controls import HERE,ROOT,export
from cards import Card,attributes,ATTR
from common import tier,chassis
from dpr.published_sources import drops

def distribution(mod,floor,dc,guided):
    p=Counter()
    for die in range(1,21):
        for bonus in range(1,5) if guided else (0,):p[dc-(max(die,floor)+mod+bonus)]+=1/(80 if guided else 20)
    return tuple(p.items())

def sequence(stages,wind=0,tactical=False,fey=False,refresh=False,joint=False):
    """A failed Tactical Mind die is refunded. Honeyed Words locks on a rescue."""
    @cache
    def step(i,wind_left,tac_left,fey_left):
        if i==len(stages):return 1. if joint else 0.
        pool,eligible=stages[i]
        def advance(w,t,f,success):
            tail=step(i+1,w,tactical if refresh else t,f)
            return (tail if success else 0.) if joint else success+tail
        @cache
        def repair(gap,w,t,f,used_wind=False):
            if gap<=0:return advance(w-int(used_wind),t,f,True)
            options=[advance(w,t,f,False)]
            if t:options.append(sum(repair(gap-d,w,False,f,used_wind) for d in range(1,7))/6)
            if w and not used_wind:
                options.append(sum(advance(w-1,t,f,True) if d>=gap else repair(gap-d,w,t,f,True)
                                   for d in range(1,11))/10)
            if f and eligible:
                # The check is rerolled, including its usual floor and applicable
                # bonus. Only a failure converted to success expends the use.
                success=sum(p for deficit,p in pool if deficit<=0)
                options.append(success*advance(w,t,False,True)+(1-success)*advance(w,t,f,False))
            return max(options)
        return sum(p*repair(gap,wind_left,tac_left,fey_left) for gap,p in pool)
    result=step(0,wind,tactical,fey)
    return result if joint else result/len(stages)

def fighter_wind(lv):
    if lv<2:return 0
    row=next(t for t in chassis("Fighter")["classTableGroups"] if "Second Wind" in t.get("colLabels",[]))
    return int(row["rows"][lv-1][row["colLabels"].index("Second Wind")])

def raw_attr(cls,lv,attr,paid):
    return (attributes(cls,lv,4 if paid else 0)[ATTR.index(attr)]-10)//2

def tactical_book():
    src={r["name"]:r for r in drops()["feat"]}
    assert src["Tactical Combatant"]["category"]=="G"
    assert {v.get("level") for v in src["Tactical Combatant"]["prerequisite"]}=={4}
    world=json.loads((HERE.parent/"tier-adventure-days/field-trial/field-settings.json").read_text())
    out=[]
    for cls in ("Fighter","Rogue","Ranger"):
        for lv in range(1,21):
            t=tier(lv);c=Card(cls,lv);dc=(12,15,17,19)[t-1]
            for paid in (False,True):
                active=paid and lv>=4
                wind=fighter_wind(lv) if cls=="Fighter" else 0
                stats=[]
                for sk,a in (("Perception","wis"),("Stealth","dex"),("Survival","wis")):
                    mod=c.mod(sk,a)+raw_attr(cls,lv,a,active)-c.stat(a)
                    floor=10 if cls=="Rogue" and lv>=7 and c.trained(sk) else 1
                    stats.append((distribution(mod,floor,dc,False),False))
                for timed in (False,True):
                    unit=sequence(tuple(stats),wind=wind,tactical=active,refresh=timed)
                    whole=sequence(tuple(stats),wind=wind,tactical=active,refresh=timed,joint=True)
                    fixed=sequence(tuple(stats),wind=wind);fixed_whole=sequence(tuple(stats),wind=wind,joint=True)
                    ac=world["threats"][t-1][0]["ac"]
                    atk=raw_attr(cls,lv,"dex",active)+c.prof+(2 if cls=="Fighter" or cls=="Ranger" and lv>=2 else 0)
                    hit=max(.05,min(.95,(21+atk-ac)/20));die=8
                    # First successful longbow hit; Sneak Attack and spell rider
                    # dice are not weapon damage dice.
                    shield=sum((1-hit)**j*((hit-.05)*(die+1)/2+.05*(die+1)) for j in range(c.attacks)) if active else 0
                    vicious=shield*((die+1)/2+7)/((die+1)/2)
                    cost=lv*(raw_attr(cls,lv,"con",active)-c.stat("con"))
                    out.append([cls,lv,t,"四级战术斗士" if paid else "原ASI","同一段战间" if not timed else "各任务间有真实先攻",
                                dc,wind,int(active),cost,100*unit,100*whole,shield,ac,100*fixed,100*fixed_whole,vicious])
    export("official-tactical-feat.csv",("本职 等级 Tier 固定选择 三检定的重置情形 DC 共享回气初始次数 专长可用 "
           "与原卡生命上限差 三检定平均达成% 三检定全成功% 首次武器命中获得的期望临时HP 对照AC 同属性关掉补骰的平均达成% 同属性关掉补骰的全成% 取得2024恶毒长弓且计入武器自带2d6时的期望临时HP").split(),out)

def social_book():
    src=next(r for r in drops()["background"] if r["name"]=="Pact Seeker")
    assert src["feats"]==[{"anyFromCategory":{"category":["PPact"]}}]
    assert set(src["skillProficiencies"][0])=={"arcana","persuasion"}
    path=ROOT/"5etools-src/data/backgrounds.json"
    cb=next(r for r in json.loads(path.read_text())["background"] if r["name"]=="Charlatan" and r["source"]=="XPHB")
    assert cb["feats"]==[{"skilled|xphb":True}] and set(cb["skillProficiencies"][0])=={"deception","sleight of hand"}
    # Both 27-point arrays start 8/14/13/10/12/15. CON +1 and CHA +2
    # are actually on both background lists. No ability or extra origin feat is free.
    initial=(8,14,13,10,12,15);point={8:0,9:1,10:2,11:3,12:4,13:5,14:7,15:9}
    assert sum(point[v] for v in initial)==27
    old={"Deception","Sleight","Perception","Investigation","Persuasion","Stealth","Insight","Survival"}
    new={"Arcana","Persuasion","Perception","Investigation","Deception","Nature"}
    cases={"交涉三查":(("Persuasion","cha"),("Deception","cha"),("Persuasion","cha")),
           "调查与野外三查":(("Stealth","dex"),("Survival","wis"),("Arcana","int")),
           "自然与奥秘辨识":(("Nature","int"),("Arcana","int"),("Investigation","int"))}
    out=[]
    for lv in range(1,21):
        c=Card("Bard",lv);t=tier(lv);dc=(12,15,17,19)[t-1]
        for fey in (False,True):
            trained=new if fey else old
            expert=({"Persuasion","Perception"} if lv>=2 else set())|({"Investigation","Deception" if fey else "Stealth"} if lv>=9 else set())
            for name,tests in cases.items():
                for pre in (False,True):
                    guided_skill=tests[0][0] if pre and fey else None
                    stages=[]
                    for sk,a in tests:
                        mod=c.stat(a)+(c.prof*(1+int(sk in expert)) if sk in trained else c.prof//2 if lv>=2 else 0)
                        stages.append((distribution(mod,1,dc,sk==guided_skill),sk in ("Persuasion","Deception")))
                    unit=sequence(tuple(stages),fey=fey);all_three=sequence(tuple(stages),fey=fey,joint=True)
                    before=sequence(tuple(stages));before_three=sequence(tuple(stages),joint=True)
                    out.append([lv,t,"契约追寻者 / 妖精契约" if fey else "Charlatan / Skilled",name,"允许事前付专注" if pre else "不能预施法",
                                guided_skill or "",dc,100*unit,100*all_three," / ".join(sorted(trained))," / ".join(sorted(expert)),
                                100*before,100*before_three])
    export("official-fey-pact.csv","等级 Tier 固定背景及所占专长 三项任务 条件 神导术单一技能 DC 平均达成% 三项全成% 熟练 专精 同熟练同神导术关掉重掷的平均达成% 同熟练同神导术关掉重掷的全成%".split(),out)

def inventory():
    notes={
     "Elysium Diplomat":"仅取消敌对态度给自身说服造成的劣势。另学两种语言；快速撤退须敌人于身边五尺结束回合并支付反应。",
     "Fey Pact":"以 Pact Seeker 出身取得，独立验算交涉重掷、神导术和失去 Skilled 的技能跨度。",
     "Fey Sentinel":"避击隐形与疾走传送各有触发；纠缠术和五级后植物滋生另有免费施放与用位资格，核对地形、专注及先前的 Fey Pact。",
     "Fey Tormentor":"每长休一次附赠，至多三名六十尺内可见目标未过感知豁免才减速10尺、AC–2。Hex 与五级后 Bestow Curse 另核常备、免费施放、动作和专注。",
     "Infernal Bulwark":"每长休的免费 Armor of Agathys 为二环，返伤改火；无护甲且不持盾时另验新AC。通过六十尺内可见生物强迫的豁免后才可用反应造成1d10火焰伤害。",
     "Infernal Dragoon":"恐惧灵光要主动作；目标通过后有24小时免疫。D20加值和免费魔化武器分别结算。",
     "Infernal Pact":"火焰或毒素抗性只能选一；六十尺黑暗视觉不受魔法黑暗妨碍，欺瞒另取得熟练。",
     "Pack Fighting":"取得 Fighting Style 职能且改选该风格，检查同伴贴近、昏迷和第二人是否同样有此专长。正式伤害另算。",
     "Prone Fighting":"倒地时取消由倒地引起的两项攻防修正。出场既未倒地也不需贴地时没有收益。",
     "Shadow Pact":"自身回 HP 的治疗骰仅在全身昏暗或黑暗时重掷1；制造黯光需附赠，另有每休次数。",
     "Shadow Trapper":"必须先有 Shadow Pact；攻击优势须目标在本人 Shroud of Shadows 弥散区，普通昏暗不提供这项优势。擒抱额外伤害按目标回合触发与感知豁免。",
     "Shadow Weaver":"黑暗术的专注与后续附赠移动或改半径分开。自身 Shadow Pact 不提供看穿魔法黑暗；同一人也不能再选互斥的 Infernal Pact。",
     "Shifting Combatant":"武器精通门槛、推撞目标空间与体型、被两敌夹击时的跳跃落点分别核查。正式伤害另算。",
     "Tactical Combatant":"真实总等级、STR或DEX13与四级通用位；检定补骰与首次武器命中的临时HP各自等到先攻或休息刷新。",
     "Upper Planes Pact":"宗教熟练、光耀抗性与侦测善恶分别检查；后者须实际对象且有专注等条件。",
     "Ysgardian Warrior":"须先取得上层位面契约；浴血后在指定期限的下一次攻击才有优势，命中后才可加熟练伤害。"}
    # Source fields are receipts; text labels describe the tested condition.
    body=drops()["feat"];assert {r["name"] for r in body}==set(notes)
    export("official-drops-feats.csv","专长 类别 印刷前置 可提升属性 实际触发或对照".split(),
        ([r["name"],r["category"],json.dumps(r.get("prerequisite",[]),ensure_ascii=False),json.dumps(r.get("ability",[]),ensure_ascii=False),notes[r["name"]]] for r in body))
if __name__=="__main__":tactical_book();social_book();inventory()
