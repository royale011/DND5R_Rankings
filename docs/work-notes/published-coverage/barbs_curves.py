"""Exact d20 reference cases; the optional second reaction is a separately labelled table ruling."""
from fractions import Fraction as F
from library import write


def run():
    out=[]
    for test,dc,mod in (("攻击",14,6),("攻击",20,7),("一般检定",15,2),("一般检定",10,14),
                       ("一般检定",25,2),("豁免",15,4),("豁免",18,7),("豁免",19,13)):
        def ok(r):
            return r==20 or r!=1 and r+mod>=dc if test=="攻击" else r+mod>=dc
        for space in ("可见30尺","可见60尺","61尺","全遮挡"):
            for budget in ("本回合仍可花槽","本人本回合已花槽","已花槽且另有具名免槽","已用反应"):
                available=space in ("可见30尺","可见60尺") and budget in ("本回合仍可花槽","已花槽且另有具名免槽")
                for edge in (-1,0,1):
                    plain=F(sum(map(ok,range(1,21))),20)
                    if edge==0:faces=[F(1,20)]*20
                    elif edge>0:faces=[F(2*i-1,400) for i in range(1,21)]
                    else:faces=[F(41-2*i,400) for i in range(1,21)]
                    old=sum(p for f,p in enumerate(faces,1) if ok(f))
                    after=old*plain if available else old
                    crit=faces[19] if test=="攻击" else 0
                    out.append((test,dc,mod,space,budget,edge,*map(float,(old,after,old-after,crit,crit/20 if available else crit,
                                old if available else 0,old*plain**2 if available else old))))
    write("barbs-d20-curves.csv",
        ["原掷骰","AC或DC","修正","现场","反应与槽","原优势状态","原成功率","单一反应后成功率","改变成败概率","原重击",
         "单反应后重击","平均付费反应数","若桌面允许第二名接力且双方均合格的成功率"],out)
    secondary=[]
    for mod in (0,3,6,9,14):
        for dc in (10,15,20,25):
            q=F(sum(d+mod>=dc for d in range(1,21)),20)
            for before,after in ((q,1-(1-q)**2),(1-(1-q)**2,1-(1-q)**2),(q*q,q)):
                secondary.append((dc,mod,float(before),float(after),float(after-before)))
    write("barbs-advantage-curves.csv",["下一实际检定DC","修正","授予前概率","授予后概率","只在下一检定兑现的增量"],secondary)
    print(len(out),"个触发条件",len(secondary),"个受益者条件")


if __name__=="__main__":run()
