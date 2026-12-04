"""三个真正能改变评级的重要反例，分别按目的地、专注者和救援窗口核算。"""
import argparse
from math import prod
from mechanics import *
from gear import item


def interrupts(attack,dice_n,faces,bonus,ac=15,save_bonus=2):
    h=attack_chance(ac,attack);crit=F(1,20)
    return sum(share*p*(1-check(min(30,max(10,d//2)),save_bonus))
               for k,share in ((1,h-crit),(2,crit)) for d,p in dice(k*dice_n,faces,bonus))


def evidence():
    rows=[]
    def add(case,who,goal,ratio,cost):rows.append([case,who,goal,str(ratio),f"{float(ratio):.4f}",cost])
    # Eight same-plane immediate departures, no circles, an associated object for each destination.
    c=Card("Artificer",14);assert c.slots[:4]==(4,3,3,1)
    for name,jumps,price in (("奇械师14，仿制头盔",8,"三次初始，花一个三环及一个二环位分两次附赠补充，另花八个动作"),
                              ("法师14，常备传送术",1,"一个七环位；奥术回想不能恢复七环"),
                              ("同一法师且配满充外来头盔",4,"三个实物充能加一个七环位，八处均无永久法阵")):
        add("八处即刻转场",name,"八个跳点完成份额",F(jumps,8),price)
    # Each operator gets their own room, targets remain conscious. Two XMM strikes per elemental.
    attacks={"气":(8,2,8,5),"水":(7,2,8,4),"火":(6,2,6,3),"骷髅":(5,1,6,3)}
    cases=(("三只元素，取气、水、火",[(k,2) for k in ("气","水","火")],"在预警窗口逐件激活，各两击，奇械师可维持自己的专注"),
           ("三具骷髅",[(k,1) for k in ["骷髅"]*3],"三份骨骸，四环操纵死尸，无需专注"),
           ("五具骷髅，分为二／二／一",[(k,n) for n,k in zip((2,2,1),["骷髅"]*3)],"五份骨骸，五环操纵死尸，无需专注"))
    for name,units,price in cases:
        ps=[any_hit(interrupts(*attacks[k]),n) for k,n in units]
        add("12级分散三处施法者",name,"三处当轮全部断专注",prod(ps),price)
        add("12级分散三处施法者",name,"每处平均断专注率",sum(ps)/3,price)
    for who,p in (("普通智力+2，无熟练",check(15,2)),("10级奇械师，奥秘和工具熟练",adv(check(15,9))),
                  ("同一奇械师且有灵光一闪",adv(check(15,14)))):
        add("地精起搏器",who,"在一分钟内成功复生",p,"一次魔法动作，须有修补工具；失败受2d6闪电并耗掉本日机会")
    beads=next(x for x in js("items.json")["item"] if x["name"]=="Necklace of Prayer Beads" and x["source"]=="XDMG")
    assert "by a cleric, druid, or paladin"==beads["reqAttune"] and not beads.get("charges")
    assert any("Wind Walk" in str(x) and x[0]=="20" for x in beads["entries"][-1]["rows"])
    add("将仿制品给合格队友","14级奇械师造祈祷念珠，牧师／德鲁伊／圣武士同调","按物品随机表至少一颗风行珠",
        1-sum(F(19,20)**n for n in range(3,7))/4,"DM也可直接决定珠型。风行由佩戴者用附赠施展，每颗到次日黎明恢复，无法用槽回充")
    assert len(rows)==13
    return rows


if __name__=="__main__":
    parser=argparse.ArgumentParser();parser.add_argument("--check",action="store_true")
    publish("artificer-witnesses.csv","具名任务 人物 所测结果 精确份额 小数份额 条件与支付".split(),evidence(),parser.parse_args().check)
