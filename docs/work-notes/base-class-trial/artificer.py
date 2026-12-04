"""仿制方案的取得与充能压力。每次施放先扣实际充能，保留临界容量损失。"""
import argparse
from cards import Card, slot_table
from gear import *

ENGINE=("helm","cube","web")
FEES={"helm":1,"cube":5,"web":1}


def discharge(initial,fee,slots):
    left=initial
    casts,left=divmod(left,fee)
    for level in slots:
        left=min(initial,left+level)
        completed,left=divmod(left,fee)
        casts+=completed
    return casts,left


def outputs():
    rows=[];bodies=[];catalog=[];gearrows=[]
    for lv in LEVELS:
        c=Card("Artificer",lv)
        slots=[i for i,n in enumerate(c.slots,1) for _ in range(n)]
        for tool in ENGINE:
            if lv<(6 if tool=="web" else 14):continue
            cap=item(tool)["charges"];cost=FEES[tool]
            for tag in ("原生位","恢复物品与汲取","转变出第二件且已另行同调"):
                extra=[]
                if tag!="原生位":
                    extra=[min(3,c.rank)]*(1+(lv>=10))+[2]
                casts,left=discharge(cap,cost,slots+extra)
                # 在一件耗尽的恢复物转变后另行同调。蛛网魔杖末充能有损毁风险。
                second=tag.startswith("转变")
                if second:casts+=cap//cost
                rows.append([lv,ITEMS[tool],tag,cap,cost,sum(slots),"/".join(map(str,extra)),casts,left,
                    len(slots)+len(extra)+int(bool(extra))+int(bool(extra)), # 全部充能、汲取、恢复戒指
                    "末充能附1/20摧毁风险，次数为全程未毁的条件结果" if tool=="web" else "满充能起手，充能前先留出容量"])
        if lv>=10:
            gem=min(lv-8,4)
            devices=0 if lv<14 else 1+(lv>=18)
            slots_used=min(4,gem)+devices
            spare=chassis("Artificer")["classTableGroups"][0]["rows"][lv-1][1]-slots_used
            direct=gem+devices
            trans=int(spare>0 or devices>0)
            bodies.append([lv,gem,devices,direct,direct+trans,direct+2*trans,
                           "追加一次转变" if trans else "全部位置已给宝石"])
        if lv>=6:
            types=["标准","充能工程"]+(["元素部署"] if lv>=10 else [])
            for var in types:
                for stock in PRIMARY:
                    hold=package("Artificer",lv,stock,var)
                    gearrows.append([lv,var,stock," / ".join(ITEMS[k] for k in native_items("Artificer",lv,var)),
                                     " / ".join(ITEMS[k] for k in sorted(hold)),sum(bool(item(k).get("reqAttune")) for k in hold)])
    # 核心规则直接点名／正式书中的字面开放入口。未解析的继承对象另列，不能当成已确认资格。
    feat=next(r for r in js("class/class-artificer.json")["classFeature"] if r["name"]=="Replicate Magic Item" and r["source"]=="EFA")
    named={clean(row[0]):int(re.search(r"Level (\d+)",t["caption"])[1]) for t in walk(feat) if "colLabels" in t for row in t["rows"]}
    for r in js("items.json")["item"]:
        if r.get("reprintedAs") or r.get("curse"):continue
        n=r["name"];rar=r.get("rarity");ty=r.get("type","").split("|")[0]
        at=named.get(n)
        if at is None:
            if rar=="common" and ty not in ("P","SC") and not r.get("_copy"):at=2
            elif r.get("wondrous") and rar in ("uncommon","rare") and not r.get("_copy"):at=10 if rar=="uncommon" else 14
        if at:
            catalog.append([n,r["source"],at,"点名" if n in named else "开放筛选，须实际取得独立方案",r.get("reqAttune",""),
                            r.get("charges",""),"可查充能规则" if r.get("charges") else "核对每日／消耗／被动，不能默认回充",digest(r)])
    results={(r[0],r[1],r[2]):r[7] for r in rows}
    for lv,x,y in ((14,33,8),(20,45,11)):
        assert results[lv,ITEMS["helm"],"恢复物品与汲取"]==x and results[lv,ITEMS["cube"],"恢复物品与汲取"]==y
    assert all(not item(k).get("charges") for k in ("refund","pearl","airgem","brazier"))
    assert [b[4] for b in bodies if b[0] in (10,11,12,14,18)]==[3,4,4,6,7]
    return (("artificer-charges.csv","等级 充能物品 配置 满容量 每次费用 原生槽总环阶 额外回充位 合法施放数 残余充能 总附赠动作 其他前提".split(),rows),
            ("artificer-bodies.csv","等级 已知宝石 同时携带器具 直接施放数 加转变一小时内身体数 本人单独部署总动作 限制".split(),bodies),
            ("artificer-plans.csv","物品 来源 最早方案等级 入口 同调 充能 类型 规则指纹".split(),catalog),
            ("artificer-loadouts.csv","等级 预选成长路线 外部配发 职业仿制 实际在用 实际同调".split(),gearrows))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--check",action="store_true")
    for name,head,rows in outputs():publish(name,head,rows,p.parse_args().check)
