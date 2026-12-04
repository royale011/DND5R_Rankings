"""重建最终成绩；同时保留受控试题、出版现场与两步定标的独立贡献。"""
import csv,gzip,io,json,math,sys
from collections import Counter,defaultdict
from functools import cache
from statistics import mean,median
from reference import HERE,TRIAL,CACHE,SITES,LANES as EXPOSURES,FIELDS
from calculate import (BASE,PREVIOUS,CARDS,CLASSES,SUBS,SUBJECTS,TIERS,SHELLS,TIER_LEVELS,
                       HOLD_LEVELS,GRADES,INDEX,rows,scope,name,fit,project)
from missions import OLD,WARD,INIT,SAVE,CRITICAL,SEAL,RELAY,DAMAGE,EXPEND,damage,ref_damage,duties
from dpr.resource_matrix.model import CN,LANES
from panels import AXES
OTHER={**{i:"护持" for i in (0,1,2)},**{i:"先攻与豁免" for i in (3,4,5)},**{i:"其余战斗" for i in range(6,12)},
       12:"情报",13:"交涉",14:"探索",15:"补给",16:"战役"}
GROUPS=("伤害","护持","先攻与豁免","其余战斗","情报","交涉","探索","补给","战役")

def emit(n,cols,records):
    sd=io.StringIO(newline="");w=csv.writer(sd,lineterminator="\n");w.writerow(cols);w.writerows(records)
    data=sd.getvalue().encode("utf-8-sig")
    if n.endswith(".gz"):data=gzip.compress(data,mtime=0,compresslevel=6)
    path=HERE/n
    if not path.exists() or path.read_bytes()!=data:path.write_bytes(data)
def stages(t):
    lo,hi=TIER_LEVELS[t-1];return range(lo,hi+1)

def read_fields():
    directory=CACHE/"field-final";assert not (directory/"in-progress.json").exists()
    rec=json.loads((directory/"run.json").read_text("utf8"));data={};policy={}
    for lv in range(1,21):
        doc=json.loads(gzip.decompress((directory/f"level-{lv}.json.gz").read_bytes()))
        assert doc["n"]==rec["n"] and doc["seeds"]==rec["seeds"] and doc["screen"]==rec["screen"]
        for who,level,axis,case,locked,pol,a,b in doc["data"]:
            key=who,level,axis,case,locked
            assert level==lv and key not in data and 0<=a<=1 and 0<=b<=1
            data[key]=(a,b);policy[key]=pol
    assert len(data)==(len(SUBJECTS)+1)*20*46
    return data,policy,rec

def comparison(x,b,h,rep):
    other=1-rep
    busy=x[rep]-b[rep]
    mixed=(x[rep] if x[other]>b[other] else b[rep])-b[rep]
    bard=(x[rep] if x[other]>h[other] else h[rep])-(b[rep] if b[other]>h[other] else h[rep])
    return (50*(busy+mixed),50*(busy+bard))

def physical():
    normal,paid=damage();names={CN[lane]:lane for lane in LANES}
    official=defaultdict(lambda:[0.,0.]);context=defaultdict(lambda:[0.,0.]);evidence=[]
    by_site=defaultdict(lambda:[0.,0.])
    masses=[]
    for t in TIERS:
        for label in DAMAGE:
            selected=[exp for lab,exp,_ in EXPOSURES[t-1] if lab==label]
            total=.05/6+.05*len(selected)/8
            paid_mass=.05/6*EXPEND[label[-2:]]+.05*sum(selected)/8
            masses.append((t,label,len(selected),100*total/.10,100*total,100*paid_mass/total))
    emit("damage-weights.csv",["Tier","正式分项","八窗中出现数","占伤害部分%","占全评%","该项允许本职追加的份额%"],masses)
    for who in SUBJECTS:
        for t in TIERS:
            for lv in stages(t):
                length=len(stages(t))
                def sample(lab,enabled):
                    d=paid if enabled else normal
                    b=ref_damage(lv,names[lab]);x=d[who,lv,lab];h=d["Bard",lv,lab]
                    busy,mixed,bard=duties(x,b,h)
                    return (busy+mixed)/2,(busy+bard)/2
                for lab in DAMAGE:
                    w=EXPEND[lab[-2:]];v0=sample(lab,0);v1=sample(lab,1)
                    for s in range(2):official[who,t][s]+=.10*((1-w)*v0[s]+w*v1[s])/(6*length)
                for i,(lab,exp,label) in enumerate(EXPOSURES[t-1]):
                    a,b=sample(lab,exp)
                    evidence.append([who,t,lv,SITES[t-1][i//2][3],lab,exp,label,a,b])
                    for s,v in enumerate((a,b)):
                        context[who,t][s]+=.05*v/(8*length);by_site[who,t,i//2][s]+=v/(2*length)
    emit("damage-fields.csv.gz",["身份","Tier","等级","地点","正式分项","本职追加","具体窗口","混合净增pp","诗人队净增pp"],evidence)
    return official,context,by_site

def previous_parts():
    comp=defaultdict(lambda:defaultdict(lambda:[0.,0.]))
    for r in rows(PREVIOUS/"components.csv.gz"):
        who=r["身份"];task=r["任务"]
        if who not in SUBJECTS or task==OLD:continue
        if task in DAMAGE:g="伤害"
        elif task==WARD:g="护持"
        elif task in (INIT,SAVE,CRITICAL):g="先攻与豁免"
        elif task in AXES[:6]:g="其余战斗"
        elif task in (AXES[7],SEAL):g="交涉"
        elif task in (AXES[10],RELAY):g="战役"
        else:g={AXES[6]:"情报",AXES[8]:"探索",AXES[9]:"补给"}[task]
        for i,col in enumerate(("加权混合pp","加权诗人pp")):comp[who,int(r["Tier"])][g][i]+=float(r[col])
    return comp

def retest(data,variant=-1,export=False,*,qualifying_levels=None,control_days=None,subjects=None,recorder=None,fixed_bard=None):
    roster=SUBJECTS if subjects is None else subjects
    old=defaultdict(set)
    if qualifying_levels is None:
        for r in rows(TRIAL/"eligibility.csv"):
            for x in r["覆盖等级"].split(","):
                if x:old[r["身份"],int(x)].add(r["高档资格"])
    else:old.update(qualifying_levels)
    daytest={}
    if control_days is None:
        for r in rows(TRIAL/"retested-gates.csv.gz"):
            if r["资格"] in AXES[2:4]:
                v=[float(r[c]) for c in ("控反1诗人队pp","控反2诗人队pp")]
                daytest[r["身份"],int(r["等级"])]=min(v)>0 and mean(v)>=10-1e-10
    else:daytest.update(control_days)
    def value(k,lv,i,c,lock):
        v=data[k,lv,i,c,lock];return mean(v) if variant<0 else v[variant]
    @cache
    def alternative(cls,lv,i,c,lock):
        others=sorted((value(x,lv,i,c,lock) for x in CLASSES if x!=cls),reverse=True)
        b=(fixed_bard or {}).get((lv,i,c,lock))
        bard=value("Bard",lv,i,c,lock) if b is None else mean(b) if variant<0 else b[variant]
        return max(others[1],value("Ref",lv,i,c,lock),bard)
    passed=defaultdict(lambda:defaultdict(list));proof=[]
    for k,cls in roster.items():
        for t in TIERS:
            for lv in stages(t):
                raw=old[k,lv];labels=set(raw)&{"常态伤害","第二个独立岗位","同回合双重见证"}
                def dif(i,lock,threshold=0):
                    a=[]
                    for c in (0,1):
                        x=value(k,lv,i,c,lock)
                        a.append(100*(x-alternative(cls,lv,i,c,lock)) if x>=threshold else 0.)
                    return a
                shield=[dif(i,1) for i in (0,1,2)]
                guard_direct=min(sorted([max(v) for v in shield],reverse=True)[1],*(max(v[c] for v in shield) for c in (0,1)))
                def tested(label,supported,bridge,cut,bridge_cut,mandatory=True):
                    ok=mandatory and (supported+1e-9>=cut or label in raw and bridge+1e-9>=bridge_cut)
                    if ok:labels.add(label)
                    if export or recorder:proof.append((k,lv,t,label,label in raw,supported,bridge,cut,bridge_cut,mandatory,ok))
                tested("守闸兼任",guard_direct,max(map(max,shield)),10,5)
                for i,lab,cut in ((3,INIT,10),(4,SAVE,10),(5,CRITICAL,20)):
                    vs=dif(i,1);tested(lab,min(vs),max(vs),cut,cut/2)
                for i,lab in ((7,AXES[2]),(8,AXES[3])):
                    vs=dif(i,0);tested(lab,min(vs),max(vs),20,5,daytest[k,lv])
                for i,lab in zip(range(12,17),AXES[6:]):
                    vs=dif(i,0,.65);tested(lab,min(vs),max(vs),25,5)
                    if i in (13,16):
                        mini=SEAL if i==13 else RELAY
                        tested(mini,0,max(vs),25,5,True)
                for label in labels:passed[k,t][label].append(lv)
    if export:
        emit("field-gates.csv.gz",["身份","等级","Tier","资格","五日版同级已过","新场合直接见证pp","异场佐证pp","直接门槛pp","佐证门槛pp","同日条件成立","通过"],proof)
        emit("eligibility.csv",["身份","Tier","见证","通过的等级"],((k,t,lab,",".join(map(str,ls))) for (k,t),g in passed.items() for lab,ls in sorted(g.items())))
    if recorder:recorder(proof,passed)
    out={}
    for k in roster:
        for t in TIERS:
            lem=[lab for lab,v in passed[k,t].items() if len(v)>len(stages(t))/2]
            both="同回合双重见证" in lem
            names=sorted(lab for lab in lem if lab!="同回合双重见证")
            high="S++" if both and "常态伤害" in names and any(x in names for x in (INIT,SAVE,CRITICAL)) else "S+" if names else "S"
            out[k,t]=(high,names)
    return out

def run():
    data,pol,receipt=read_fields()
    arows={(r["身份"],int(r["Tier"])):r for r in rows(TRIAL/"scores.csv")}
    old=previous_parts();harm,typed,by_site=physical()
    for k,t in arows:
        assert all(abs(harm[k,t][s]-old[k,t]["伤害"][s])<1e-8 for s in range(2))
    field=defaultdict(lambda:defaultdict(lambda:[[0.,0.],[0.,0.]]))
    field_tiers=defaultdict(lambda:[0.]*5)
    side=defaultdict(lambda:[0.,0.]);raw_rows=[]
    for (k,lv,i,c,l),x in data.items():
        if k=="Ref":continue
        t=1 if lv<5 else 2 if lv<11 else 3 if lv<17 else 4
        b=data["Ref",lv,i,c,l];h=data["Bard",lv,i,c,l]
        v=[comparison(x,b,h,j) for j in range(2)]
        raw_rows.append((k,lv,t,FIELDS[i][0],c,l,pol[k,lv,i,c,l],*x,*b,*h,mean([v[0][0],v[1][0]]),mean([v[0][1],v[1][1]])))
        if l:continue
        for j,z in enumerate((100*mean(x),100*mean(b),100*mean(h),mean([v[0][0],v[1][0]]),mean([v[0][1],v[1][1]]))):
            field_tiers[k,t,i][j]+=z/(2*len(stages(t)))
        for j in range(2):
            for s in range(2):
                z=v[j][s]*FIELDS[i][1]/(2*len(stages(t)))
                field[k,t][OTHER[i]][j][s]+=z
                side[k,t,c][s]+=z # two replicates, one case in place of the pair
    emit("functional-fields.csv.gz",["身份","等级","Tier","岗位","现场0或1","动作和专注另有占用","预选策略","本人甲","本人乙","替补甲","替补乙","诗人甲","诗人乙","混合队归因pp","诗人队归因pp"],raw_rows)
    emit("functional-tiers.csv",["身份","Tier","岗位","占全评权重","本席完成%","普通替补完成%","同阶诗人完成%",
                                 "混合队归因pp","诗人队归因pp","加权后计入总评pp","较本职本岗位净增差pp"],
        ((k,t,FIELDS[i][0],FIELDS[i][1],*v,mean(v[3:])*FIELDS[i][1],mean(v[3:])-mean(field_tiers[SUBJECTS[k],t,i][3:]))
         for (k,t,i),v in sorted(field_tiers.items())))
    del raw_rows
    day_reps=defaultdict(lambda:[[],[]]);day_shell=defaultdict(list)
    for r in rows(TRIAL/"day-levels.csv.gz"):
        if r["用途"]!="中心":continue
        key=r["身份"],int(r["Tier"]);s=SHELLS.index(r["队伍"])
        day_shell[*key,s].append(float(r["席位净增pp"]))
        for j,col in enumerate(("第一批净增pp","第二批净增pp")):day_reps[key][j].append(float(r[col]))
    gate=retest(data,export=True);gates=[retest(data,i) for i in range(2)]
    raw={};change_rows=[];components={}
    for k,t in arows:
        key=k,t;retained=[0.,0.];fresh=[0.,0.];by_group={}
        for g in GROUPS:
            before=old[key][g];keep=.25 if g=="护持" else .5
            repl=typed[key] if g=="伤害" else [mean(field[key][g][j][s] for j in range(2)) for s in range(2)]
            diff=[repl[s]-(1-keep)*before[s] for s in range(2)];by_group[g]=mean(diff)
            for s in range(2):retained[s]+=keep*before[s];fresh[s]+=repl[s]
            change_rows.append([k,t,g,*before,keep,*repl,*diff])
        gains=[.5*mean(day_shell[k,t,s])+retained[s]+fresh[s] for s in range(2)]
        assert abs(mean(gains)-float(arows[key]["新扩展净增pp"])-sum(by_group.values()))<1e-7
        raw[key]=mean(gains);components[key]=(retained,fresh,gains,by_group)
    emit("contributions.csv.gz",["身份","Tier","模块","五日版混合贡献pp","五日版诗人队贡献pp","原模块保留率","新场合混合贡献pp","新场合诗人队贡献pp","混合差pp","诗人队差pp"],change_rows)
    archive={(r["身份"],int(r["Tier"])):r for r in rows(PREVIOUS/"scores.csv") if r["身份"] in SUBJECTS}
    points=[(k,t,q,archive[k,t]["原综合档"]) for (k,t),q in raw.items() if scope(k)=="官方子职"]
    fitted,anchors=fit(points)
    former={int(r["Tier"]):tuple(float(r[k]) for k in ("原始净增中心pp","档序中心","每pp档序斜率")) for r in rows(TRIAL/"conversion.csv")}
    emit("conversion.csv",["Tier","净增中心pp","档序中心","每pp斜率","只换五日时的斜率"],((t,*fitted[t],former[t][2]) for t in TIERS))
    emit("bands.csv",["Tier","综合档","刻度下界","刻度上界","未限档净增下界pp","有跨职档心"],((t,g,5*i,5*(i+1),fitted[t][0]+(i-fitted[t][1])/fitted[t][2],any(a[:2]==(t,g) for a in anchors)) for t in TIERS for i,g in enumerate(GRADES)))
    emit("anchors.csv",["Tier","参照档","职业数","职内中位数的中位数","实际独立职业"],((t,g,n,x,json.dumps(d,sort_keys=True)) for t,g,n,x,d in anchors))
    hold={};folds=[]
    for cls in CLASSES:
        model,_=fit([p for p in points if SUBJECTS[p[0]]!=cls])
        for t in TIERS:folds.append((cls,t,*model[t]))
        for k,t,q,_ in points:
            if SUBJECTS[k]==cls:hold[k,t]=project(q,model[t],gate[k,t][0])[1:]
    emit("folds.csv",["留出整职","Tier","净增中心pp","档序中心","斜率"],folds)
    results=[];sensitivity=[];dist=defaultdict(Counter)
    style=defaultdict(dict)
    for r in rows(TRIAL/"sensitivity.csv.gz"):
        style[r["身份"],int(r["Tier"])][r["条件"]]=float(r["净增pp"])
    for (k,t),q in raw.items():
        key=k,t;a=arows[key];orig=float(a["新扩展净增pp"]);cap,tags=gate[key];m=fitted[t]
        _,score,rank=project(q,m,cap);_,pure,pure_g=project(q,former[t],a["资格上限"]);_,gc,gc_g=project(q,former[t],cap)
        ret,new,shell,by_group=components[key];day=float(a["新五日净增pp"])
        variants={"现场只抽A":.5*day+mean(ret)+mean(typed[key])+mean(side[k,t,0]),
                  "现场只抽B":.5*day+mean(ret)+mean(typed[key])+mean(side[k,t,1]),
                  "混合队":shell[0],"同阶诗人队":shell[1],
                  "场合改动半量":orig+(q-orig)/2,"完全沿用旧单项":orig}
        for lab in ("赶时与增援","宽裕窗口与供给"):
            variants[lab]=q+style[key][lab]-orig
        for lab,v in style[key].items():
            if lab.startswith("去掉 "):variants[lab]=q+v-orig
        for site in range(4):
            variants["伤害去地点 "+SITES[t-1][site][3]]=q-mean(typed[key])+.05*mean(v for si in range(4) if si!=site for v in by_site[k,t,si])
        for book in sorted({site[0] for site in SITES[t-1]}):
            included=[si for si,z in enumerate(SITES[t-1]) if z[0]!=book]
            variants["伤害去同书 "+book]=q-mean(typed[key])+.05*mean(v for si in included for v in by_site[k,t,si])
        checks={lab:project(v,m,cap)[1:] for lab,v in variants.items()}
        for lab,v in variants.items():sensitivity.append((k,t,lab,v,*checks[lab]))
        repeats=[]
        for j in range(2):
            sq=.5*mean(day_reps[key][j])+mean(ret)+mean(typed[key])+sum(mean(z[j]) for z in field[key].values())
            repeats.append(project(sq,m,gates[j][key][0])[1:])
        spans=[score,*(checks[v][0] for v in ("赶时与增援","宽裕窗口与供给","现场只抽A","现场只抽B"))]
        changed=sum(x[1]!=rank for lab,x in checks.items() if lab.startswith("去掉 "))
        results.append([k,scope(k),CLASSES[SUBJECTS[k]],name(k),t,rank,score,a["综合档"],a["综合定档分"],
                        archive[key]["新档"],archive[key]["综合定档分"],INDEX[rank]-INDEX[a["综合档"]],day,orig,q,*shell,
                        pure_g,pure,gc_g,gc,cap,"／".join(tags),*hold.get(key,("","")),*repeats[0],*repeats[1],
                        min(spans),max(spans),changed,a["外部题净增pp"],*(by_group[g] for g in GROUPS)])
        if scope(k)=="官方子职":dist[t][rank]+=1
    emit("scores.csv",["身份","范围","职业","名称","Tier","综合档","综合定档分","五日版档","五日版分","三日版档","三日版分","相对五日版档差",
        "五日净增pp","五日版扩展净增pp","最终扩展净增pp","混合队净增pp","诗人队净增pp","只换单项档","只换单项分","沿旧尺新资格档",
        "沿旧尺新资格分","资格上限","高档见证","留职分","留职档","甲批分","甲批档","乙批分","乙批档","条件低分","条件高分","撤日跨档数",
        "外部题净增pp",*(g+"差pp" for g in GROUPS)],results)
    emit("sensitivity.csv.gz",["身份","Tier","条件","净增pp","定档分","档位"],sensitivity)
    emit("distribution.csv",["Tier",*reversed(GRADES)],((t,*(dist[t][g] for g in reversed(GRADES))) for t in TIERS))
    (HERE/"run.json").write_text(json.dumps(receipt,indent=2)+"\n",encoding="utf8")
    print("604格。逐级功能岗位",len(data),"个含替补、普通及锁动作对照。")
if __name__=="__main__":run()
