"""Report the explicitly purchased alternatives without assigning them a population prior."""
import argparse
from collections import defaultdict
from statistics import mean
from barbs_results import WORK,FIXED,absolute,packed,_load
from library import HERE, read,write
from official_func_summary import FIELDS
from model_scores import samplepair
import json


def run(study,output):
    spec=json.loads((WORK/(study+"-plan.json")).read_text("utf8"))
    odds=defaultdict(dict)
    for r in read(HERE/"barbs-purchase-eligibility.csv.gz"):
        odds[(r["身份"],r["路线"],int(r["等级"]))][int(r["窗口"]),int(r["物品"])]=float(r["实际可替换份额"])
    out=[]
    for group,region,lv,n in spec["jobs"]:
        if group!="purchases":raise ValueError(group)
        w=packed(WORK/"inputs/purchases"/f"level-{lv}.json.gz")["gearWeights"]
        _,raw=_load(group,region,lv,study);counts=defaultdict(lambda:[0.,0.,0.,0.])
        for r in raw["days"]:
            q=counts[r[0]];q[0]+=r[9][0];q[1]+=n;q[2]+=r[9][7];q[3]+=r[9][8]
        summaries={}
        for m in ("legacy","on","off"):
            days,field=absolute(group,region,lv,m,study)
            for key in sorted({i for i,_,_,_ in field if " :: " in i}):
                daily=[.1*sum(100*mean([r[key,d,s]["gain"] for r in days]) for d in range(5*((lv>=5)+(lv>=11)+(lv>=17)),
                     5+5*((lv>=5)+(lv>=11)+(lv>=17)))) for s in (0,1)]
                net=[0.,0.]
                for i,(_,mass) in enumerate(FIELDS):
                    for c in (0,1):
                        v=samplepair(field[key,i,c,0],field["Ref",i,c,0],field[FIXED,i,c,0])
                        for s in (0,1):net[s]+=mass*v[s]/2
                summaries[key,m]=(*daily,*net)
        for key,_ in (k for k in summaries if k[1]=="on"):
            name,kind=key.split(" :: ");row=odds[name,kind,lv]
            if "refund" in study and kind not in ("fey","rote"):continue
            rate=sum(w[g]*row[win,g]/4 for win in range(4) for g in range(4))
            for s in (0,1):
                b,y,o=(summaries[key,m] for m in ("legacy","on","off"))
                rawrate=counts[key];out.append((name,kind,lv,1+(lv>=5)+(lv>=11)+(lv>=17),s,rate,n,
                    b[s],y[s],o[s],b[s+2],y[s+2],o[s+2],y[s]+y[s+2]-b[s]-b[s+2],y[s]+y[s+2]-o[s]-o[s+2],
                    rawrate[0]/rawrate[1],rawrate[2]/rawrate[1],rawrate[3]/rawrate[1]))
    write(output,["身份","条件路线","等级","Tier","队伍","原构筑中真实可换选择份额","每组确认样本","匹配旧选的五日pp","银光购买后五日pp",
        "替代配置五日pp","匹配旧选岗位pp","银光购买后岗位pp","替代配置岗位pp","两模块购买较旧选pp","两模块购买较替代配置pp",
        "每冒险日本席施放","每冒险日全队耗槽施放","每冒险日全队免槽或物品施放"],out)
    print("购买机会",len(out),"个等级、配置与队伍对照")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--study",default="purchase-confirmation");p.add_argument("--output",default="barbs-purchases.csv")
    a=p.parse_args();run(a.study,a.output)
