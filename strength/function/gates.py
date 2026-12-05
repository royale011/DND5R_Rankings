"""Numeric qualification witnesses; cross-domain damage predicates are named dependencies."""
from statistics import mean
from functools import cache
from collections import Counter
import sys
from .core import *


def civil_independent(margins, family_gaps):
    """Two eligible civil tasks and a separate 5 pp controlled family witness.

    Callers mask civil outcomes below 65%. The four ordinary family probes
    retain their raw margins. The later field corroboration is a third test.
    """
    return sorted(margins)[-2]+1e-9>=25 and max(family_gaps)+1e-9>=5


def functional(store,name,lv,environment="standard",mode=0,day_weights=None):
    co=store._cohort(name,lv);cls=store.names[name]["class_name"];region,pr=store._region(name,lv)
    en=region if environment=="setting" and pr else environment if environment not in ("standard","setting") else "standard"
    if en!="standard" and co==0:co=1
    ds,fs,c=store._data(co,name,lv,en,mode);rd,rf,rc=store._data(co,REF,lv,en,mode)
    _,ff,fc=store._data(co,FIXED,lv,en,mode)
    if not ff:_,ff,fc=store._data(co,"Bard",lv,en,mode)
    peers={k:store._data(0,k,lv,"standard",mode) for k in CORE}
    if en!="standard":
        from .regional import endpoints
        local_days,local_fields=endpoints(store.root,lv,en,mode)
        peers={k:({(di,sh,j):{"margin":n} for (who,di,sh),n in local_days.items() if who==k for j in (0,1)},
                  {(i,b,h):{"a":x,"b":y} for (who,i,b,h),(x,y) in local_fields.items() if who==k},v[2])
               for k,v in peers.items()}
    ordinary_peer=store._data(0,REF,lv,"standard",mode)
    bard_peer=store._data(0,FIXED,lv,"standard",mode)
    def gap(x,competitors,b,h):
        row=sorted((v for k,v in competitors.items() if k!=cls),reverse=True)
        return 100*(x-max(b,h,row[1]))
    def field(i,j,locked,min_rate=0.):
        key=(i,j,locked);x=mean((fs[key]["a"],fs[key]["b"]))
        if x<min_rate:return 0.
        return gap(x,{k:mean((v[1][key]["a"],v[1][key]["b"])) for k,v in peers.items()},
                   mean((rf[key]["a"],rf[key]["b"])),mean((ff[key]["a"],ff[key]["b"])))
    def independent(field,index,col=None):
        def get(v):
            a=v[field][index]
            return a[col] if col is not None else a
        return gap(get(c),{k:get(q[2]) for k,q in peers.items()},get(ordinary_peer[2]),get(bard_peer[2]))
    def audit(label,direct,bridge,cut,bcut,old,day=True,extra=()):
        return {"predicate":label,"label":label,"unit":"seat_pp","direct":direct,"bridge":bridge,
                "threshold":cut,"secondary_threshold":bcut,"independent":bool(old),"prereq":bool(day),
                "passed":bool(day and (direct+1e-9>=cut or old and bridge+1e-9>=bcut)),
                "evidence":[fs[next(iter(fs))]["source"],c["source"],*extra],"dependencies":["candidate","other-class runner-up","ordinary","fixed Bard","same role and deadline"]}
    def guard(vals):
        cover=((0,1,2,3),(4,5,6,7),(0,1,4,5),(2,3,6,7),(0,2,4,6),(1,3,5,7))
        return min(sorted(vals,reverse=True)[2],*(max(vals[i] for i in v) for v in cover))
    labels={}
    ward=guard([independent("ward",2*j+1,1) for j in range(8)])>=10
    shield=[[field(i,j,1) for j in (0,1)] for i in range(3)]
    labels["守闸兼任"]=audit("守闸兼任",min(sorted(map(max,shield))[-2],max(v[0] for v in shield),max(v[1] for v in shield)),max(map(max,shield)),10,5,ward)
    for pos,(i,lab,cut) in enumerate(((3,"三人先攻",10),(4,"三人豁免",10),(5,"关键一人豁免",20))):
        past=min(.75*independent("alarm",pos*8+4*j+1)+.25*independent("alarm",pos*8+4*j+2) for j in (0,1))>=cut
        v=[field(i,j,1) for j in (0,1)];labels[lab]=audit(lab,min(v),max(v),cut,cut/2,past)
    scenarios={r[0]:json.loads(r[1]) for r in store.meta.execute("SELECT id,tags FROM scenario WHERE tier=?",(tier(lv),))}
    if day_weights is None:mass={i:1 for i in scenarios}
    elif isinstance(day_weights,(tuple,list)):mass=dict(zip(sorted(scenarios),day_weights,strict=True))
    else:mass={int(str(k).removeprefix("day.")):v for k,v in day_weights.items()}
    if set(mass)!=set(scenarios) or min(mass.values())<0 or sum(mass.values())<=0:raise ValueError("missing or invalid adventure-day masses")
    control=[(mean(ds[i,1,r]["margin"] for r in (0,1)),mass[i]) for i,tags in scenarios.items() if "控反" in tags and mass[i]>0]
    available=bool(control) and min(x for x,w in control)>0 and sum(x*w for x,w in control)/sum(w for x,w in control)>=10
    which=[(7,2),(8,3),*((i,i-6) for i in range(12,17))]
    # The veto remains when a formal counterfactual panel cannot yet be reconstructed.
    cells=c["panel"]
    from .replay import controlled_panel
    if mode==1 and c.get("mode")!=1:cells=controlled_panel(store,co,name,lv,cells,rc["panel"],fc["panel"])[0]
    for i,axis in which:
        lab=AXES[axis];cut=25 if i>=12 else 20;minimum=.65 if i>=12 else 0.
        past=[];family_gaps=[]
        for j in range(4):
            x=cells[axis][j]
            margin=gap(x,{k:q[2]["panel"][axis][j] for k,q in peers.items()},ordinary_peer[2]["panel"][axis][j],
                       bard_peer[2]["panel"][axis][j])
            family_gaps.append(margin)
            past.append(margin if x>=minimum else 0.)
        v=[field(i,j,0,minimum) for j in (0,1)]
        labels[lab]=audit(lab,min(v),max(v),cut,5,sorted(past)[-2]>=cut,available if i<12 else True)
        if i in (13,16):
            title="抄签与口令" if i==13 else "连续签收"
            vals=[independent("civil",j) if c["civil"][j]>=.65 else 0. for j in (range(2) if i==13 else range(2,6))]
            labels[title]=audit(title,0.,max(v),25,5,civil_independent(vals,family_gaps))
    dual=[]
    for di,tags in scenarios.items():
        if "双岗" not in tags or mass[di]<=0:continue
        team_margins=[]
        for sh in (0,1):
            net=mean(ds[di,sh,r]["margin"] for r in (0,1))
            actual=[100*mean(ds[di,sh,r][v]-rd[di,sh,r][v] for r in (0,1)) for v in ("primary_rate","secondary_rate","both_rate")]
            other=sorted((mean(v[0][di,sh,r]["margin"] for r in (0,1)) for k,v in peers.items() if k!=cls),reverse=True)
            team_margins.append(net-other[1] if net>=25 and min(actual)>1e-8 else 0.)
        dual.append(min(team_margins))
    if len(dual)>=2:labels["第二个独立岗位"]=audit("第二个独立岗位",sorted(dual)[-2],0,10,10,False)
    return list(labels.values())


@cache
def physical():
    return {(r["身份"],int(r["等级"]),r["分项"]):float(r["N可归因%"])/100
            for r in rows(PREVIEW/"damage-levels.csv.gz")}


def damage_and_joint(store,name,lv,mode,*,n_rates=None):
    """The damage witness uses only the unassisted N budget. A pure gear
    repricing cannot change N; other interventions must supply its new values."""
    from dpr.resource_matrix.model import CN, LANES
    for folder in (NOTES/"overall-score-trial",NOTES/"official-subclass-trial",NOTES/"base-class-trial"):
        if str(folder) not in sys.path:sys.path.insert(0,str(folder))
    from missions import ref_damage
    co=store._cohort(name,lv);cls=store.names[name]["class_name"]
    pool=physical() if n_rates is None else n_rates
    others=[k for k in CORE if k!=cls];margins=[]
    for lane in LANES:
        n=CN[lane]
        second=sorted((pool[k,lv,n] for k in others),reverse=True)[1]
        margins.append(100*(pool[name,lv,n]-max(second,ref_damage(lv,lane),pool["Bard",lv,n])))
    m=sorted(margins)[-2]
    personal={"predicate":"常态伤害","unit":"seat_pp","direct":m,"threshold":10,"passed":m>=10,
              "per_lane":dict(zip(LANES,margins,strict=True)),"evidence":["N budget on the same solo target with no extra items","ordinary seat weapon","next two strongest unrelated peers"]}
    actor=store._data(co,name,lv,"standard",mode)[2]
    competitors={k:store._data(0,k,lv,"standard",mode)[2]["joint"] for k in (*others,REF,FIXED)}
    groups=[[],[]];raw=[]
    for idx,out in enumerate(actor["joint"]):
        if not isinstance(out,list):continue
        values=[]
        for j,x in enumerate(out):
            second=sorted((competitors[k][idx][j] for k in others),reverse=True)[1]
            values.append(100*(x-max(second,competitors[REF][idx][j],competitors[FIXED][idx][j])))
        raw.append({"scenario":idx,"margins_pp":values})
        groups[idx//3%2].append(min(values))
    sufficient=all(groups)
    weakest=min(max(groups[0]),max(groups[1]),sorted(groups[0]+groups[1])[-2],m) if sufficient else None
    simultaneous={"predicate":"同回合双重见证","unit":"seat_pp","direct":weakest,"threshold":10,
                  "passed":bool(sufficient and weakest>=10),"prereq":sufficient,"cases":raw,
                  "evidence":[actor["source"],"near and far, actual simultaneous personal damage and action-free aid","常态伤害"]}
    return [personal,simultaneous]


def decide(observations):
    """At least half plus one actual published levels must pass the same test."""
    votes=Counter(w["predicate"] for level in observations for w in level if w["passed"])
    needed=len(observations)//2+1
    names=sorted(k for k,v in votes.items() if v>=needed)
    upper=("同回合双重见证" in names and "常态伤害" in names and
           bool(set(names)&{"三人先攻","三人豁免","关键一人豁免"}))
    return {"cap_start_score":65. if upper else 60. if names else 55.,"witnesses":names,"votes":dict(votes),
            "actual_levels":len(observations),"levels_needed":needed}
