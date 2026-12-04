"""按稀有度库存、同调、穿戴与使用时点检验可行组合。中心携装在简报前固定。"""
import argparse
from itertools import combinations
from functools import lru_cache
from common import *
from resources import budgets

RAR=("common","uncommon","rare","very rare","legendary")
ITEMS={
 "potion":"Potion of Healing","cloak":"Cloak of Protection","ring":"Ring of Protection","gloves":"Gloves of Thievery",
 "soft":"Boots of Elvenkind","wings":"Winged Boots","speed":"Boots of Speed","jug":"Alchemy Jug","stones":"Sending Stones",
 "web":"Wand of Web","cube":"Cube of Force","cape":"Cape of the Mountebank","helm":"Helm of Teleportation",
 "bangle":"Scholar's Anchoring Bangle","crystal":"Crystal Ball","store":"Ring of Spell Storing","staff":"Staff of Power",
 "rod":"Rod of Resurrection","wishes":"Ring of Three Wishes","robe":"Robe of the Archmagi",
 "cme":"Enspelled Weapon (Level 8)","vorpal":"Vorpal Sword",
 "refund":"Spell-Refueling Ring","pearl":"Pearl of Power","sharp":"Mind Sharpener",
 "airgem":"Elemental Gem, Blue Sapphire","watergem":"Elemental Gem, Emerald",
 "firegem":"Elemental Gem, Red Corundum","earthgem":"Elemental Gem, Yellow Diamond",
 "brazier":"Brazier of Commanding Fire Elementals","censer":"Censer of Controlling Air Elementals",
 "hearth":"Hearthstone","cables":"Goblin Jumper Cables","bellows":"Bellows of Strangulation"}
SLOT_GROUPS=({"cloak","cape"},{"soft","wings","speed"})
PRIMARY=("无相关配发","护卫物资","旅行物资","法术与工具物资")
START=tuple(tuple(map(int,row[-5:])) for row in budgets())
OBJECTIVES=("扛一次攻击并保一次专注","开锁与穿过听觉警戒","送走邻伴再做远行","反复控制再远距侦察","跨场物资与救醒")
CASTERS=set(FULL)|{"Artificer","Paladin","Ranger"}


@lru_cache(None)
def item(key):
    name=ITEMS[key]
    if key in ("cme","vorpal"):
        r=next(x for x in js("magicvariants.json")["magicvariant"] if x["name"]==name and x["inherits"]["source"]=="XDMG")
        return {**r,**r["inherits"]}
    return next(x for x in js("items.json")["item"] if x["name"]==name and x["source"] in ("XDMG","AU","EFA","WoW"))


def attunement(cls,lv):
    return 3+sum(cls=="Artificer" and lv>=n for n in (10,14,18))


def native_items(cls,lv,variant="标准"):
    if cls!="Artificer":return ()
    variant=variant.split("·",1)[0]
    if variant=="充能工程" and lv>=6:
        if lv<10:return ("web","refund","jug")
        if lv<14:return ("web","refund","pearl","jug")
        return ("helm","cube","refund","pearl","web")+(("jug",) if lv>=18 else ())
    if variant=="元素部署" and lv>=10:
        pool=("airgem","watergem","firegem","earthgem")
        gems=pool[:min(4,lv-8)]
        if lv<14:return gems+("jug","stones")[:4-len(gems)]
        return gems+("brazier",)+(("censer",) if lv>=18 else ())
    return tuple(k for k,n in (("jug",2),("stones",2),("soft",6),("wings",10),("ring",14),("gloves",18)) if lv>=n)


def permitted(cls,key):
    if key in ("staff","robe"):return cls in ("Wizard","Sorcerer","Warlock")
    if key in ("web","pearl","refund"):return cls in CASTERS
    return True


def counts(keys):
    return tuple(sum(item(k)["rarity"]==r for k in keys) for r in RAR)


def occupied(keys):
    return sum(bool(item(k).get("reqAttune")) for k in keys if k!="hearth")


def legal(cls,lv,keys,caps=None):
    keys=tuple(keys); held=set(keys)
    if len(keys)!=len(held) or not all(permitted(cls,k) for k in held):return False
    if occupied(held)>attunement(cls,lv):return False
    if any(len(held & g)>1 for g in SLOT_GROUPS):return False
    return caps is None or all(a<=b for a,b in zip(counts(held),caps))


def package(cls,lv,mode,variant="标准"):
    t=tier(lv)
    given=[]
    if mode!=PRIMARY[0] and lv>=2:given.append("potion")
    if mode==PRIMARY[1]:
        if t>=2:given.append("cloak")
        if t>=3:given.extend(("ring","gloves"))
        if t==4:given.append("bangle")
    if mode==PRIMARY[2]:
        if t>=2:given.append("stones")
        if t>=3:given.extend(("helm","soft","jug"))
        if t==4:given.extend(("cape","bangle"))
    if mode==PRIMARY[3]:
        if t>=2:given.append("gloves")
        if t>=3:given.extend(("cube","jug"))
        if t==4:given.extend(("crystal","cape"))
    assert legal(cls,lv,given,START[t-1])
    # 仿制品不占分得的战利品份额。同名或穿戴冲突不产生两个有效效果。
    active=[]
    owned=native_items(cls,lv,variant)
    priority=sorted(owned,key=lambda k:0 if k=="wings" and mode!=PRIMARY[2] else 1)
    for k in (*priority,*given):
        if k not in active and legal(cls,lv,(*active,k)):active.append(k)
    assert legal(cls,lv,active)
    return frozenset(active)


def weights(t):
    useful=(F(1,4),F(1,2),F(13,20),F(3,4))[t-1]
    return (1-useful,*(useful/3 for _ in range(3)))


def witness_vector(held):
    """五道独立日，各内部的两个等值目标按同一可行装备计算。"""
    h=set(held)
    ac=int("cloak" in h)+int("ring" in h)+2*("staff" in h)
    save=ac
    # 先承受轻武器攻击，下个敌方回合才有专注豁免，两次反应可分别获得。
    if "cube" in h:ac+=5
    guard=(1-attack_chance(16+ac,7)+(1 if "bangle" in h else check(10,2+save)))/2
    stealth=check(15,4)
    if "soft" in h:stealth=1 # 只查脚步发声，个人通行
    lock=check(18,6+5*("gloves" in h))
    travel=(int(bool(h&{"cape","helm","wishes"}))+int(bool(h&{"helm","wishes"})))/2
    # 两战以墙封隘，或蛛网封地面，之后需要探知已见过的远室。储法戒指需已实存蛛网两次。
    stop=int(bool(h&{"cube","web","store","staff","wishes"}))
    intel=int(bool(h&{"crystal","wishes"}))
    care=int(bool(h&{"potion","rod","wishes"}))
    water=1 if "wishes" in h else F(8,12) if "jug" in h else 0
    return (guard,(stealth+lock)/2,F(travel),F(stop+intel,2),F(care+water)/2)


@lru_cache(None)
def search(group,cap,t,extreme):
    # 等价资格共用求解；类别组不改变持有约束。每道任务只导出各自最优的最省资源见证。
    cls={"术":"Wizard","施":"Cleric","武":"Fighter","械":"Artificer"}[group]
    lv=(1,5,11,17)[t-1]
    if group=="械":lv={3:5,4:11,5:17,6:20}[cap]
    caps=(2,4,3,2,2) if extreme else START[t-1]
    pool=tuple(k for k in ("cloak","ring","gloves","soft","jug","potion","web","cube","cape","helm","bangle","crystal","store","staff","rod","wishes") if permitted(cls,k) and caps[RAR.index(item(k)["rarity"])]>0)
    # 这些五题均只需单一目标或一对互补效果；检查至三件的最小见证，另外单测四件以上的同调冲突。
    best=[None]*len(OBJECTIVES); feasible=0
    for n in range(4):
        for combo in combinations(pool,n):
            if not legal(cls,lv,combo,caps):continue
            feasible+=1; v=witness_vector(combo)
            cost=(n,sum(bool(item(k).get("reqAttune")) for k in combo),sum((RAR.index(item(k)["rarity"])+1)**2 for k in combo),combo)
            for j,x in enumerate(v):
                if best[j] is None or (-x,cost)<best[j][:2]:best[j]=(-x,cost,combo)
    return feasible,[(str(-k[0])," / ".join(ITEMS[n] for n in k[2]) or "空手") for k in best]


def files():
    stocks=[]; best=[]; counts_=[]
    for cls,cn in CLASSES.items():
        for lv in LEVELS:
            t=tier(lv)
            for mode,w in zip(PRIMARY,weights(t)):
                held=package(cls,lv,mode)
                stocks.append([cn,lv,t,mode,str(w)," / ".join(ITEMS[k] for k in sorted(held)) or "无",
                               " / ".join(ITEMS[k] for k in native_items(cls,lv) if k in held),
                               sum(bool(item(k).get("reqAttune")) for k in held),attunement(cls,lv)])
        for t,(a,b) in enumerate(TIER_LEVELS,1):
            group="术" if cls in ("Wizard","Sorcerer","Warlock") else "械" if cls=="Artificer" else "施" if cls in CASTERS else "武"
            for high in (False,True):
                num,parts=search(group,attunement(cls,b),t,high)
                counts_.append([cn,t,"极限定向" if high else "开卡同预算",num])
                for task,(val,names) in zip(OBJECTIVES,parts):best.append([cn,t,"极限定向" if high else "开卡同预算",task,val,names])
    return (("gear-loadouts.csv",["职业","等级","Tier","配置","条件份额","实际组合","其中仿制","实际同调","同调上限"],stocks),
            ("gear-search.csv",["职业","Tier","资源环境","可行小组合数"],counts_),
            ("gear-witnesses.csv",["职业","Tier","资源环境","具名任务","原始达成份额","最省件数的有效见证"],best))


if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("--check",action="store_true");args=cli.parse_args()
    for n,h,rs in files():publish(n,h,rs,args.check)
