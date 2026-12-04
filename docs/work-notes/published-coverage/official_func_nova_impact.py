"""Separate Holy Nova's measured marginal contribution from other corrections."""
from collections import defaultdict
from statistics import mean
from official_func_nova_ablation import CACHE,KEYS,read
from official_func_summary import levels,FIELDS,rank,export,HERE,rows,AXES,WEIGHTS,CASES,functions,duties
from official_func_grave import apply
from official_policy_apply import apply as spell_plan,usage as chosen_usage
from official_paid_nova_values import endpoint,records as paid_records,guards as paid_guards
from official_paid_apply import share as paid_share
from official_paid_run import SUFFIX
import json

def controls(trace_folder,include_paid=True):
    root=endpoint() if include_paid else None
    full={(r["身份"],int(r["等级"]),r["危险"],r["站位"],r["火力"]):float(r["综合任务达成"])
          for r in rows(HERE/"official-ward.csv.gz") if r["身份"] in KEYS and r["保留主动作和专注"]=="0"}
    missing={(r["身份"],int(r["等级"]),r["危险"],r["站位"],r["火力"]):float(r["综合任务达成"])
             for r in rows(trace_folder/"ward-levels.csv.gz") if r["保留主动作和专注"]=="0"}
    assert full.keys()==missing.keys()
    group={(r["身份"],int(r["等级"])):float(r.get("占六人缺口的有效恢复比例增量",r.get("六名伤员成对核算的成功率增量")))
           for r in rows(HERE/"official-recovery.csv.gz") if r["身份"] in KEYS}
    ablate={(r["身份"],int(r["等级"])):float(r["单独删去新星的恢复比例差"]) for r in rows(trace_folder/"recovery.csv")}
    old=functions()
    def recovery(z,lv):
        start=old("Cleric",lv,AXES[1],"D")[1] if z=="Ref" else old(z,lv,AXES[1],"D")[0]
        return start+group[z,lv]
    out={}
    for k in KEYS:
        for t in range(1,5):
            ward=[];treat=[]
            for lv in levels(t):
                for haz in ("箭阵","光耀"):
                    for pos in ("集中","分散"):
                        for shots in ("齐射","集火"):
                            box=[]
                            for im,data in enumerate((full,missing)):
                                x,ref,h=(data[z,lv,haz,pos,shots] for z in (k,"Ref","Bard"))
                                if root and k=="Bard":
                                    q=paid_share(k,root);v=paid_guards(root)[im][k,lv,0,haz,pos,shots][0]
                                    x=(1-q)*x+q*v
                                a,b,c=duties(x,ref,h)
                                box.append([(a+b)/2,(a+c)/2])
                            ward.append([box[0][i]-box[1][i] for i in range(2)])
                yes=[recovery(z,lv) for z in (k,"Ref","Bard")]
                no=[v-ablate[z,lv] for z,v in zip((k,"Ref","Bard"),yes)]
                a=duties(*yes);b=duties(*no)
                treat.append([(a[0]+a[i]-b[0]-b[i])/2 for i in (1,2)])
            out[k,t]=[[.02*mean(r[i] for r in ward) for i in range(2)],
                      [.5*CASES[3]*WEIGHTS[AXES[1]]*mean(r[i] for r in treat) for i in range(2)]]
    return out

def run(original_policy=False):
    import official_guardians_apply as guardians
    rev=(CACHE/"revision.txt").read_text().strip()
    yes=CACHE/"revisions"/rev;no=CACHE/"nova-ablation"/rev
    assert (no/"complete.json").is_file()
    trace_meta=json.loads((CACHE/"nova-usage.json").read_text("utf8"));assert trace_meta["primary"]==rev
    trace=CACHE/trace_meta["folder"]
    assert (trace/"run.json").is_file()
    auxiliary=controls(trace,not original_policy)
    root=None if original_policy else endpoint()
    day=defaultdict(list);field=defaultdict(list);receipts=[];counts=defaultdict(list);field_use=defaultdict(list)
    for t in range(1,5):
        for l in levels(t):
            for batch,seed in (("measured",870251),("repeat",1208749)):
                cols=[]
                for src in (yes,no):
                    path=src/batch/f"level-{l}.json.gz"
                    if src==yes and not path.exists():path=trace/batch/f"level-{l}.json.gz"
                    doc=read(path);assert doc["seed"]==seed and doc["n"]==2048
                    if src==yes:
                        for row in doc["rows"]:row["means"]=row["means"][:13]
                        if original_policy:
                            doc={**doc,"rows":[r for r in doc["rows"] if r["key"] in KEYS]}
                            doc=guardians.apply(doc,batch,l,"original")
                        else:doc=spell_plan(doc,batch,l)
                    else:doc=guardians.apply(doc,batch,l,"off")
                    cols.append({(r["key"],r["day"],r["shell"]):r for r in doc["rows"] if r["key"] in KEYS and r["day"]<20})
                extra={(r["key"],r["day"],r["shell"]):r for r in read(trace/batch/f"level-{l}.json.gz")["rows"] if r["day"]<20}
                for p,a in cols[0].items():
                    k,i,s=p;b=cols[1][p]
                    paid=guardians.row(extra[p],batch,l,p,"original") if original_policy else chosen_usage(extra[p],batch,l,p)
                    assert paid["means"][:13]==a["means"] and paid["policy"]==a["policy"],(l,p,batch)
                    use,number=paid["means"][13:15]
                    y,nog=a["gain"],b["gain"]
                    if root and k=="Bard":
                        rate=paid_share(k,root)
                        on=paid_records(root,"on",batch,l)[k+SUFFIX,i,s]
                        off_card=paid_records(root,"off",batch,l)[k+SUFFIX,i,s]
                        use=(1-rate)*use+rate*on["means"][13];number=(1-rate)*number+rate*on["means"][14]
                        # Both comparisons use the original fourth-seat Bard.
                        y+=rate*(on["means"][0]-a["means"][0]);nog+=rate*(off_card["means"][0]-b["means"][0])
                    counts[k,t].append((use,number))
                    if l<7:assert a["means"]==b["means"] and paid["means"][13:15]==[0,0],(k,l,i,s,batch)
                    day[k,t,s].append(100*(y-nog))
                    receipts.append([k,t,l,"冒险日",i,s,batch,100*y,100*nog,100*(y-nog)])
            lookup=[]
            for src in (yes,no):
                path=src/"field"/f"level-{l}.json.gz"
                if src==yes and not path.exists():
                    doc=read(trace/"field"/f"level-{l}.json.gz");doc["data"]=[r[:8] for r in doc["data"]]
                else:doc=apply(read(path),CACHE if src==yes else no,l)
                assert doc["seeds"]==[1512201,8804107]
                lookup.append({(k,axis,c):tuple((x,y)) for k,level,axis,c,lock,pol,x,y in doc["data"] if not lock and k in KEYS})
            usage=read(trace/"field"/f"level-{l}.json.gz")
            for k,_,i,c,locked,pol,x,y,ua,ub,na,nb in usage["data"]:
                if locked:continue
                assert tuple((x,y))==lookup[0][k,i,c],(k,l,i,c)
                rate=paid_share(k,root) if root and k=="Bard" else 0.
                if rate:
                    other=paid_records(root,"on","field",l)[k+SUFFIX,l,i,c,locked]
                    ua,ub,na,nb=[(1-rate)*a+rate*b for a,b in zip((ua,ub,na,nb),other[8:])]
                field_use[k,t,i].append(((ua+ub)/2,(na+nb)/2))
            for k,i,c in lookup[0]:
                for trial in range(2):
                    parts=[]
                    for mode,d in zip(("on","off"),lookup):
                        actual=d[k,i,c]
                        if root and k=="Bard":
                            w=paid_share(k,root);alt=paid_records(root,mode,"field",l)[k+SUFFIX,l,i,c,0][6:8]
                            actual=tuple((1-w)*a+w*b for a,b in zip(actual,alt))
                        parts.append(rank.comparison(actual,d["Ref",i,c],d["Bard",i,c],trial))
                    with_spell,without_spell=parts
                    for shell in range(2):
                        diff=with_spell[shell]-without_spell[shell]
                        field[k,t,i,shell].append(diff)
                        receipts.append([k,t,l,"岗位/"+str(c),i,shell,trial,with_spell[shell],without_spell[shell],diff])
    total=[]
    for k in KEYS[1:]:
        for t in range(1,5):
            dx=[mean(day[k,t,s]) for s in range(2)]
            fx=[sum(w*mean(field[k,t,i,s]) for i,(_,w) in enumerate(FIELDS)) for s in range(2)]
            wh,th=auxiliary[k,t]
            combined=[.5*dx[s]+fx[s]+wh[s]+th[s] for s in range(2)]
            dayuse=100*mean(u for u,n in counts[k,t]);daycasts=mean(n for u,n in counts[k,t])
            selected=[(w,field_use[k,t,i]) for i,(_,w) in enumerate(FIELDS)]
            fieldpct=100*sum(w*mean(r[0] for r in v) for w,v in selected)/sum(w for w,_ in selected)
            heal_fields=[(w,field_use[k,t,i]) for i,(_,w) in enumerate(FIELDS) if i in (0,1,2,11)]
            carepct=100*sum(w*mean(r[0] for r in v) for w,v in heal_fields)/sum(w for w,_ in heal_fields)
            total.append([k,t,*dx,*fx,0.5*mean(dx)+mean(fx),*wh,*th,*combined,mean(combined),dayuse,daycasts,fieldpct,carepct])
    target="nova-original-policy-impact.csv" if original_policy else "nova-impact.csv"
    export(target,("身份 Tier 五日混合席位差pp 五日诗人席位差pp 岗位混合贡献差pp 岗位诗人贡献差pp 五日和岗位合计占全评的差pp "
          "守闸混合贡献差pp 守闸诗人贡献差pp 六伤员混合贡献差pp 六伤员诗人贡献差pp 功能九成混合效应pp 功能九成诗人效应pp "
          "功能九成均效pp 五日曾施法百分比 每冒险日平均施放次数 十七岗位曾施法加权百分比 四护持岗位曾施法加权百分比").split(),total)
    export("nova-original-policy-cells.csv.gz" if original_policy else "nova-matched-cells.csv.gz","身份 Tier 等级 类别 任务或岗位编号 队伍 独立批次 有新星 无新星并还原备法 差pp".split(),receipts)
if __name__=="__main__":run()
