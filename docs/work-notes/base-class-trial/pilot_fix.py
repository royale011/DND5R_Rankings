"""独立回放 11/29 护送日；保留历史锁定表，当前模型启用反迷惑。"""
import argparse
from statistics import mean
from common import *
from complete_days import schedule, SHELLS, DAYS, fear_save
from complete_aspects import DEV,HOLD,REF


def results():
    out=[]
    for name in (*DEV,HOLD,REF):
        for shell in SHELLS:
            for wc in (40,60,75):
                old=[];new=[];base=[];newbase=[]
                for lv in range(5,11):
                    for w in WINDOWS:
                        for day in DAYS:
                            a=schedule(name,lv,day,w,shell,wc,countercharm=False)[0]
                            b=schedule(name,lv,day,w,shell,wc)[0]
                            x=schedule(REF,lv,day,w,shell,wc,countercharm=False)[0]
                            y=schedule(REF,lv,day,w,shell,wc)[0]
                            if shell==SHELLS[0] or lv<7 or day!=DAYS[1]:assert a==b and x==y
                            assert b>=a and y>=x
                            old.append(a);new.append(b);base.append(x);newbase.append(y)
                a,b,x,y=[100*mean(values) for values in (old,new,base,newbase)]
                out.append([name,shell,wc,a,b,x,y,a-x,b-y,(b-y)-(a-x)])
    assert fear_save(15,2,counter=True)==F(98,125)
    return out


if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("--check",action="store_true");args=cli.parse_args()
    publish("t2-countercharm.csv","职业 队伍 战斗% 原全队% 修正全队% 原替补% 修正替补% 原净增pp 修正净增pp 净增差pp".split(),results(),args.check)
