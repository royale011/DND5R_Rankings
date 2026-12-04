"""A deliberately small paired retargeting challenge, not another rating axis."""
from random import Random
from .model import targets


def probes(trials=20000):
    rows=[]
    # Same AC as the level 20 High target. The first starts at 60 HP to force
    # an actual handoff; the second starts healthy. No damage spills between hits.
    ref=targets()[20,"close_burst"];hp=ref["hp"];ac=ref["ac"]
    for cls in ("游侠","魔契师","战士","勇气诗人 CME 炮台"):
        for policy in ("只计首要目标","合法转火","无成本转移对照") if cls in ("游侠","魔契师") else ("只计首要目标","合法转火","次目标暂出光环") if cls.startswith("勇气") else ("只计首要目标","合法转火"):
            r=Random(134871);sumfirst=sumsecond=transfers=0
            for _ in range(trials):
                health=[60,hp];enemy=0;marked=0;switched=-1;studied=False
                for turn in range(3):
                    ba_spent=turn==0 and cls in ("游侠","魔契师")
                    boon=cls!="勇气诗人 CME 炮台"
                    plans=(["斧","斧","匕","附赠斧"] if cls=="游侠" else ["束"]*4+["癫狂"] if cls=="魔契师" else
                           ["长柄"]*4+["柄击"] if cls=="战士" else ["契刃"]+["束"]*4+["Nick","战斗魔法"])
                    for move in plans:
                        if health[enemy]<=0:
                            if enemy==1 or policy=="只计首要目标":break
                            enemy=1;switched=turn;studied=False
                        if cls in ("游侠","魔契师") and marked!=enemy:
                            if policy=="无成本转移对照":marked=enemy
                            elif not ba_spent and (cls=="游侠" or turn>switched):
                                marked=enemy;ba_spent=True;transfers+=1
                        if cls.startswith("勇气") and policy=="次目标暂出光环" and enemy==1 and turn==switched and move!="束":
                            continue  # 20 feet: remaining beams still reach, a scimitar does not
                        if move in ("癫狂","附赠斧") and ba_spent:continue
                        if move=="癫狂":
                            if marked==enemy:health[enemy]=max(0,health[enemy]-5)
                            continue
                        die=[];flat=5;bonus=11;edge=1
                        if cls=="游侠":
                            die=[6]
                            if marked==enemy:edge=3;die.append(10)
                        elif cls=="战士":
                            bonus=11;flat=5+(0 if move=="柄击" else 6)
                            die=[4 if move=="柄击" else 10];edge=2 if studied else 1
                        elif cls=="魔契师":
                            die=[10]+([6] if marked==enemy else [])
                        else:
                            die=[10] if move=="束" else [6]
                            if policy!="次目标暂出光环" or enemy==0 or turn>switched:die += [8]*6
                        natural=max(r.randrange(1,21) for _ in range(edge))
                        landed=natural==20 or natural!=1 and natural+bonus>=ac
                        if not landed and boon:landed=True;boon=False
                        studied=not landed if cls=="战士" else False
                        amount=0
                        if landed:
                            amount=flat+sum(max(3 if cls=="战士" else 1,r.randrange(1,s+1)) for s in die*(1+(natural==20)))
                        elif cls=="战士":amount=5
                        health[enemy]=max(0,health[enemy]-amount)
                sumfirst+=60-health[0];sumsecond+=hp-health[1]
            rows.append([cls,policy,60,hp,ac,trials,sumfirst/trials,sumsecond/trials,(sumfirst+sumsecond)/trials,transfers/trials])
    return rows


if __name__=="__main__":
    from .__main__ import write_csv
    from .model import OUT
    result=probes()
    write_csv(OUT/"retarget.csv",["20级打法","转火条件","首目标剩余HP","次目标满HP","两者AC","试算数","首目标有效削血","次目标有效削血","三轮合计","另花附赠转移的期望次数"],result)
    print(len(result),"retargeting comparisons")
