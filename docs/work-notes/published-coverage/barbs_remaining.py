"""Residual controlled tasks: outcome-derived ward sensitivity and source-verified zero mechanisms."""
from statistics import mean
from library import HERE,TMP,read,write,catalogue,CORE
from official_func_summary import SUBJECTS,rows
from official_paid_apply import ready
from official_paid_control_values import modify_tables
from missions import guard_margin
from model_scores import pair
from barbs_results import packed


def run():
    changes={(r["身份"],int(r["等级"]),int(r["确认组"]),int(r["预留动作与专注"]),r["站位"],r["火力"]):
             (float(r["射手可见60尺内综合交付差"]),float(r["近距独立防护差"])) for r in read(HERE/"barbs-ward-conditional.csv.gz")}
    old={}
    for r in rows(HERE/"official-ward.csv.gz"):
        k=(r["身份"],int(r["等级"]),int(r["保留主动作和专注"]),r["危险"],r["站位"],r["火力"])
        old[k]=float(r["综合任务达成"]),float(r["独立护持交付"])
    modify_tables(old,{},range(1,5),ready())
    roster={r["身份"]:r["本职"] for r in read(HERE/"scores.csv")}
    legal={(r["身份"],int(r["等级"])) for r in read(HERE/"barbs-eligibility.csv.gz")}
    groups=catalogue()[0];output=[];gates=[]
    for lv in range(1,21):
        docs={}
        for family in ("production","shelves"):
            candidate=TMP/"parity"/family/"legacy"/f"level-{lv}.json.gz"
            if not candidate.is_file():candidate=TMP/("final-"+family)/"legacy"/f"level-{lv}.json.gz"
            docs[family]=(packed(candidate),candidate.parent.parent.name)
        for key,cls in roster.items():
            if (key,lv) not in legal:continue
            is_official=key in SUBJECTS
            if not is_official:
                family=next((n for n in ("production","shelves") if key in docs[n][0]),None)
                if family is None:raise ValueError((key,lv,"缺少已出版控场来源"))
            def data(who,sc,hold):
                hazard="箭阵" if sc<4 else "光耀";geometry="分散" if sc//2%2 else "集中";fire="集火" if sc%2 else "齐射"
                if is_official:v=old[who,lv,hold,hazard,geometry,fire]
                else:v=docs[family][0]["Bard" if who=="Bard@fixed" else who]["ward"][2*sc+hold]
                def delta(rep):
                    if hazard=="光耀":return (0.,0.)
                    return changes.get(("Bard" if who=="Bard@fixed" else who,lv,rep,hold,geometry,fire),(0.,0.))
                return v,tuple(mean(x) for x in zip(delta(0),delta(1)))
            base=[0.,0.];near=[0.,0.];fb=[];fn=[]
            for sc in range(8):
                var=[data(k,sc,0) for k in (key,"Ref","Bard@fixed")]
                a=pair(*(v[0][0] for v in var));b=pair(*(v[0][0]+v[1][0] for v in var))
                for s in (0,1):base[s]+=.02*a[s]/8;near[s]+=.02*b[s]/8
                people={k:data(k,sc,1) for k in {key,"Ref","Bard@fixed",*CORE}}
                for off,witness in ((False,fb),(True,fn)):
                    def physical(n):return people[n][0][1]+(people[n][1][1] if off else 0.)
                    runner=sorted((physical(k) for k in CORE if k!=cls),reverse=True)[1]
                    witness.append(100*(physical(key)-max(physical("Ref"),physical("Bard@fixed"),runner)))
            for i in (0,1):
                output.append((key,lv,i,base[i],near[i],near[i]-base[i],0.,0.,0.,0.,0.,0.))
            gates.append((key,lv,guard_margin(fb),guard_margin(fn),guard_margin(fb)>=10,guard_margin(fn)>=10))
    write("barbs-residual-controls.csv.gz",["身份","等级","队伍","旧守闸贡献pp","若全部箭阵可见60尺内的新守闸贡献pp","近处条件净差pp",
        "射手未证实或在圈外净差pp","三人先攻净差pp","三人豁免净差pp","关键一人豁免净差pp","抄签与口令净差pp","连续签收净差pp"],output)
    write("barbs-ward-gates.csv.gz",["身份","等级","原守闸覆盖边距pp","近距条件守闸覆盖边距pp","原直接独立见证","近距条件独立见证"],gates)
    print("其他受控题",len(output),"个级别双席；守闸门槛",len(gates))


if __name__=="__main__":run()
