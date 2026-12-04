"""Exact recipient-limited healing; no adventure-day frequencies enter the table."""
from collections import Counter
from functools import cache
from itertools import product
from pathlib import Path
from fractions import Fraction
from math import floor
import csv

HERE=Path(__file__).resolve().parent
@cache
def dist(n):
    p=Counter({0:1})
    for _ in range(n):
        d=Counter()
        for v,c in p.items():
            for f in range(1,7):d[v+f]+=c
        p=d
    return [(v,Fraction(c,6**n)) for v,c in sorted(p.items())]

def totals(lv,n,gap,kind):
    num=lv-1
    def heal(v):
        return min(gap,v+(lv+2 if kind in ("生命","生命17") else 0))
    if kind=="生命17":initial=heal(6*num);last=0
    else:
        initial=sum(p*heal(v) for v,p in dist(num))
        last=sum(p*min(lv,gap-heal(v)) for v,p in dist(num)) if kind=="戒律已有赎罪" else 0
    return float(n*initial),float(n*last)

def write():
    with (HERE/"nova-populations.csv").open("w",encoding="utf-8-sig",newline="") as s:
        w=csv.writer(s,lineterminator="\n");w.writerow("环级 圈内确有缺口的人数 每人施法前缺口 施法者 新星期望实际治疗 赎罪单次附带治疗 合计期望恢复HP 群体缺口补足比例".split())
        for rank,n,gap,kind in product((4,5,8,9),(1,4,6,12,24),(6,20,60),("一般","戒律已有赎罪","生命","生命17")):
            a,b=totals(rank,n,gap,kind)
            w.writerow([rank,n,gap,kind,*[round(v,9) for v in (a,b,a+b,(a+b)/(n*gap))]])
if __name__=="__main__":write()
