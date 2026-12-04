"""Preserve zero, half and double project priors using the same confirmed branch rolls."""
from official_func_summary import HERE,rows,ratings,export
from official_paid_run import ROSTER
from official_paid_choices import SHARES

def run():
    for scale in (0.,.5,2.):ratings((1,2,3,4),paid_scale=scale)
    ratings((1,2,3,4),paid_scale=1.)
    variants={}
    for label in ("zero","half","double"):
        variants[label]={(r["身份"],int(r["Tier"])):r for r in rows(HERE/("official-paid-"+label+".csv"))}
    central={(r["身份"],int(r["Tier"])):r for r in rows(HERE/"official-functional.csv")}
    full={(r["身份"],int(r["Tier"])):r for r in rows(HERE/"official-totals.csv")} if (HERE/"official-totals.csv").exists() else {}
    output=[]
    for key,main in sorted(central.items()):
        k,t=key;cls=main["本职"]
        zero,half,double=(variants[x][key] for x in ("zero","half","double"))
        v=[]
        for r in (zero,half):v.append((float(r["混合九成pp"])+float(r["诗人九成pp"]))/2)
        v.append((float(main["九成混合净增pp"])+float(main["九成诗人净增pp"]))/2)
        v.append((float(double["混合九成pp"])+float(double["诗人九成pp"]))/2)
        r=full.get(key,{})
        output.append([k,cls,t,SHARES.get(cls,0.),*v,v[2]-v[0],
                       zero["完整分"],zero["完整档"],half["完整分"],half["完整档"],r.get("综合定档分",""),r.get("档位",""),double["完整分"],double["完整档"]])
    export("official-paid-sensitivity.csv",("身份 本职 Tier 适格卡中心先验 先验零九成pp 半量九成pp 中心九成pp 双量九成pp 中心较零差pp "
           "先验零总分 先验零档 半量总分 半量档 中心总分 中心档 双量总分 双量档").split(),output)
    print("已复核0、半量、中心和双量；真实可替换的身份",len(ROSTER),flush=True)
if __name__=="__main__":run()
