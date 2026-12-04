"""另测第二场输出、灵光的实际净增，以及中心题零增量的两条合法后备。"""
import argparse
from collections import Counter,defaultdict
from fractions import Fraction as F
from itertools import product
from statistics import mean
from complete_trial import OUT, OFFICIAL, EN, DEV, HOLD, REF, SHELLS, WINDOWS, LEVELS, DAYS, serialize, write, read, prefix
from complete_days import schedule, State, concentration_room
from complete_damage import encounter, shining_encounter
from complete_aspects import attack_chance, check, advantage, dex, pb, spell, saving_throw


def files():
    waves=[]
    for name,lv,shell in product((*DEV,HOLD,REF),LEVELS,SHELLS):
        solver=shell==SHELLS[1]
        for rich in (False,True):
            # 两场实际遭遇，一名单体后接三人远阵。富资源为每场都付得起一枚适用环位。
            # 贫资源时，双方日用攻击特性都已花掉；不为第二战凭空再给免槽斩。
            result=[encounter(name,lv,n,rich,solver,rich and solver,False,rich) for n in (1,3)]
            a,b=(r[0] for r in result)
            waves.append([name,lv,shell,"两场各有一份资源" if rich else "两场均仅常驻",a,b,(a+b)/2,result[0][1],result[1][1]])
    probes=[]
    for lv in LEVELS:
        for window in WINDOWS:
            for shell in SHELLS:
                full=schedule(HOLD,lv,DAYS[1],window,shell,60,countercharm=False)[0]
                without=schedule(HOLD,lv,DAYS[1],window,shell,60,True,countercharm=False)[0]
                assert full>=without
                probes.append([HOLD,lv,window,shell,"护送日只撤去守护灵光豁免加值，重新决策",without,full,100*(full-without)])
            translated=window!=WINDOWS[0] or spell("法师",lv,"Comprehend Languages",window)
            probes.append(["法师",lv,window,"普通队","外文陈情书可由法师翻译，递交后代理人仍须游说",
                           0,check(15,2)*translated,100*check(15,2)*translated])
        hit=advantage(attack_chance(16,dex("游荡者",lv)+pb(lv)))
        trip=1-saving_throw(8+pb(lv)+dex("游荡者",lv),2)
        p=F(1,2)+hit*trip*F(1,4)
        probes.append(["游荡者",lv,"已站定","普通队","近战盟友在敌方起立前出手；远处游荡者交一颗偷袭骰摔绊",F(1,2),p,100*(p-F(1,2))])
        st=State(True,False,False,False)
        one=concentration_room("法师",lv,WINDOWS[0],st)[0]
        many=concentration_room("法师",lv,WINDOWS[0],st,True)[0]
        probes.append(["法师",lv,"临场","分室","五枚飞弹逐枚触发专注豁免时重新选术",one,many,100*(many-one)])
    return {"two-encounters.csv":serialize(["人物","等级","队伍","预算","单体有效削血份额","三人有效削血份额","两场等值","单体路线","三人路线"],waves),
            "witnesses.csv":serialize(["人物","等级","时机","队伍","对照","去掉／原读法","加入／另一读法","差pp"],probes)}


def independent_shot():
    # 独立的整数骰面计数，连同已在场的普通后援攻击，一次按目标真实余血截断。
    def die_sum(sides,flat):
        counts=Counter({flat:1})
        for size in sides:
            step=Counter()
            for value,n in counts.items():
                for face in range(1,size+1):step[value+face]+=n
            counts=step
        return counts
    def attacker(sides,flat,mod,adv):
        faces=Counter(max(x) for x in product(range(1,21),repeat=1+int(adv)))
        result=defaultdict(F)
        for face,weight in faces.items():
            if face==1 or (face!=20 and face+mod<16):result[0]+=F(weight,faces.total())
            else:
                damage=die_sum(sides*(1+int(face==20)),flat)
                for hp,n in damage.items():result[hp]+=F(weight*n,faces.total()*damage.total())
        return result
    rogue=attacker([8,6,6,6,6],4,7,True)
    rear=attacker([6],3,5,False)
    total=sum(p*q*min(25,i+j) for i,p in rogue.items() for j,q in rear.items())/25
    assert total==encounter("游荡者",7,1,False,False,False)[0]


def audit():
    source={(r["身份"],r["Tier"],r["分项"]):r for r in read(OFFICIAL/"tiers.csv")}
    original={(r["身份"],r["等级"],r["分项"]):r for r in read(OFFICIAL/"levels.csv")}
    shared={}
    for held in (False,True):
        pre=prefix(held)+"-"
        n=1 if held else 3
        raw=read(OUT/(pre+"raw.csv"))
        assert len(raw)==17*n and len({(r["职业"],r["分项"]) for r in raw})==len(raw)
        levels=read(OUT/(pre+"functional-levels.csv"))
        assert len(levels)==11*6*4*n
        for r in raw:
            who,axis=r["职业"],r["分项"]
            if r["单位"]=="有效削血%":
                old=source[EN[who],"2",axis]
                assert r["实值"]==old["查档用未舍入%"] and r["正式DPR显示"]==old["DPR评级"]
                continue
            group=[v for v in levels if (v["职业"],v["功能"])==(who,axis)]
            assert {(v["等级"],v["准备时机"]) for v in group}==set(product(map(str,LEVELS),WINDOWS))
            def combine(k):
                return mean(sum(w*F(v[k+x]) for x,w in zip("ABCD",(40,25,20,15))) for v in group)
            b,u=combine("b"),combine("u")
            assert (b,u,u-b,100*(u-b)/(100-b))==tuple(F(r[c]) for c in ("替补达成%","整卡达成%","绝对增益pp","实值"))
        dpr=read(OUT/(pre+"dpr-levels.csv"))
        assert len(dpr)==n*36
        for r in dpr:assert r["有效削血%"]==original[EN[r["职业"]],r["等级"],r["分项"]]["查档用未舍入%"]
        days=read(OUT/(pre+"days.csv"))
        assert len(days)==432*n
        for r in days:
            weight=int(r["战斗权重%"])
            v=(weight*F(r["战斗达成"])+(100-weight)*F(r["战斗外达成"]))/100
            b=F(r["同队替补达成"]);assert v==F(r["全日达成"]) and 100*(v-b)==F(r["净增pp"]) and 0<=v<=1
            key=tuple(r[k] for k in ("等级","准备时机","队伍","冒险日","战斗权重%"))
            assert shared.setdefault(key,b)==b
        for r in read(OUT/(pre+"teams.csv")):
            group=[d for d in days if all(d[k]==r[k] for k in ("职业","队伍","战斗权重%")) and "去掉"+d["冒险日"]!=r["日程"]]
            assert len(group)==(72 if r["日程"]=="三日等值" else 48)
            for col,key in (("战斗外%","战斗外达成"),("战斗%","战斗达成"),("全队%","全日达成"),("同队替补%","同队替补达成")):
                assert F(r[col])==100*mean(F(d[key]) for d in group)
            assert F(r["全队%"])-F(r["同队替补%"])==F(r["席位净增pp"])
    independent_shot()
    for lv,n,solver,helper_slot in product(LEVELS,(1,3),(False,True),(False,True)):
        if helper_slot and not solver:continue
        assert shining_encounter(lv,n,solver,helper_slot)==encounter(HOLD,lv,n,True,solver,helper_slot)[0]
    paired=read(OUT/"paired-conditions.csv")
    final=read(OUT/"weighted-aspects.csv")
    reruns=read(OUT/"condition-weights.csv")
    assert len(paired)==192 and len(final)==68 and len(reruns)==40
    for held in (False,True):
        pre=prefix(held)+"-"
        raw={(r["职业"],r["分项"]):r for r in read(OUT/(pre+"raw.csv"))}
        for r in final:
            k=(r["职业"],r["分项"])
            if k not in raw:continue
            group=[x for x in paired if (x["职业"],x["分项"])==k]
            if not group:
                assert r==raw[k]
                continue
            assert len(group)==24
            for share in (F(0),F(1,4),F(1,2),F(3,4),F(1)):
                incremental=mean(F(x["原题权重%"])*((1-share)*F(x["第一种实值"])+share*F(x["第二种实值"])-F(x["原题实值"])) for x in group)
                b=F(raw[k]["替补达成%"]);u=F(raw[k]["整卡达成%"])+incremental
                g=100*(u-b)/(100-b)
                test=next(x for x in reruns if (x["职业"],x["分项"])==k and F(x["该条件份额"])==share)
                assert F(test["缺口补足分"])==g
                if share==F(1,2):assert F(r["实值"])==g and F(r["整卡达成%"])==u
    print("68个阶段分项、144格官方逐级DPR、1,728条带替补的日程和96条汇总已独立核对")
    print("192条配对条件、40条改权重结果、68个唯一主分及36格闪耀斩复核通过")


if __name__=="__main__":
    cli=argparse.ArgumentParser(description=__doc__);cli.add_argument("--check",action="store_true");args=cli.parse_args()
    for key,value in files().items():write(OUT/key,value,args.check)
    if args.check:audit()
