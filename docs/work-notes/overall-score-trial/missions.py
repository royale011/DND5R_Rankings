"""把互斥任务日换算成完整席位的交付百分点。此步骤不读取综合字母。"""
from collections import Counter,defaultdict
from fractions import Fraction
from functools import lru_cache
from statistics import mean
from shared import *
from panels import AXES
from dpr.resource_matrix.model import CN,LANES,targets,proficiency

WEIGHTS=dict(zip(AXES,(.02,.01,.02,.01,.01,.01,.05,.03,.04,.03,.03)))
DAMAGE=tuple(CN[l] for l in LANES)
CASES=(.40,.25,.20,.15)
EXPEND={"持续":1/3,"爆发":2/3,"范围":1/2}
OLD="三种共同日程";WARD="五轮守闸";INIT="三人先攻";SAVE="三人豁免"
CRITICAL="关键一人豁免"
SEAL="抄签与口令";RELAY="连续签收";CIVIL=(*AXES[6:],SEAL,RELAY)
@lru_cache(30000)
def number(v):
    return float(Fraction(v))


def functions():
    originals=defaultdict(float);refs=defaultdict(float);shares=Counter()
    lookup={v:k for k,v in CLASSES.items()}
    for r in rows(BASE/"probes.csv.gz"):
        who=lookup[r["职业"]];lv=int(r["等级"]);axis=r["分项"];w=number(r["条件权重"])
        shares[who,lv,axis]+=w
        for i in "ABCD":
            k=(who,lv,axis,i);originals[k]+=w*number(r["u"+i]);refs[k]+=w*number(r["b"+i])
    if any(abs(v-1)>1e-8 for v in shares.values()):raise ValueError("功能卡权重")
    diffs={(r["身份"],int(r["等级"]),r["分项"],r["题目"]):number(r["全配置净增"]) for r in rows(SUB/"level-changes.csv.gz")}
    def get(who,lv,axis,case):
        cls=SUBJECTS[who];k=cls,lv,axis,case
        x=originals[k]+diffs.get((who,lv,axis,case),0.)
        if not -1e-9<=x<=1+1e-9:raise ValueError((who,lv,axis,case,x))
        return min(1.,max(0.,x)),refs[k],originals["Bard",lv,axis,case]
    return get


@lru_cache(None)
def ref_damage(lv,lane):
    if lane.endswith("aoe"):return 0.
    target=targets()[lv,lane];hp=target["hp"]
    hit=min(.95,max(.05,(21+proficiency(lv)+2-target["ac"])/20))
    dist=Counter({0:1-hit})
    for a in range(1,7):
        dist[a+2]+=(hit-.05)/6
        for b in range(1,7):dist[a+b+2]+=.05/36
    rounds=3 if lane.endswith("sustained") else 1
    states={0:1.}
    for _ in range(rounds):
        nxt=defaultdict(float)
        for x,p in states.items():
            for y,q in dist.items():nxt[min(hp,x+y)]+=p*q
        states=nxt
    return sum(v*p for v,p in states.items())/(rounds*hp)


def damage():
    normal=Counter();paid=Counter();total=Counter()
    for r in rows(NOTES/"dpr-class-matrix/official/profiles.csv.gz"):
        who=r["身份"]
        if who not in SUBJECTS:continue
        w=float(r["中央权重"]);k=who,int(r["等级"]),r["分项"]
        normal[k]+=w*float(r["N可归因%"])/100
        paid[k]+=w*float(r["own可归因%"])/100
        total[k]+=w
    if len(total)!=len(SUBJECTS)*20*6 or any(abs(v-1)>1e-8 for v in total.values()):raise ValueError("伤害固定配置覆盖")
    return normal,paid


def original_days():
    lut={v:k for k,v in CLASSES.items()};counts=Counter();gains=Counter()
    for r in rows(BASE/"day-decisions.csv.gz"):
        if r["战斗权重%"]!="60" or r["起始剩余槽方案"]!="1":continue
        k=lut[r["职业"]],int(r["等级"]),r["队伍"],r["日程"];w=float(r["条件权重"])
        gains[k]+=w*(float(r["整日达成"])-float(r["同队替补"]));counts[k]+=w
    if any(abs(v-1)>1e-9 for v in counts.values()):raise ValueError("原日程权重")
    delta={(r["身份"],int(r["等级"]),r["队伍"],r["日程"]):float(r["子职中心成功率"])-float(r["底盘中心成功率"]) for r in rows(SUB/"daily-levels.csv.gz")}
    def get(key,lv,shell,day):
        return gains[SUBJECTS[key],lv,shell,day]+delta.get((key,lv,shell,day),0.)
    return get


def duties(x,b,h):
    # Single certified operator. When the alternate is occupied, only this seat can deliver.
    if min(x,b,h)<-1e-8 or max(x,b,h)>1+1e-8:raise ValueError(("单位",x,b,h))
    return [100*(x-b),100*(max(x,b)-b),100*(max(x,h)-max(b,h))]


def average(values,weights=None):
    if weights is None:return [mean(c) for c in zip(*values)]
    return [sum(v*w for v,w in zip(c,weights)) for c in zip(*values)]


def guard_margin(values):
    # At least three receipts, both hazard sources, both positions, both fire patterns.
    covers=((0,1,2,3),(4,5,6,7),(0,1,4,5),(2,3,6,7),(0,2,4,6),(1,3,5,7))
    return min(sorted(values,reverse=True)[2],*(max(values[i] for i in ids) for ids in covers))


def build():
    fn=functions();ordinary,paid=damage();old=original_days()
    ward={};fronts={};alarm={}
    for r in rows(HERE/"ward-levels.csv.gz"):
        k=r["身份"],int(r["等级"]),int(r["保留主动作和专注"]),r["危险"],r["站位"],r["火力"]
        ward[k]=float(r["综合任务达成"])
        fronts[k]=float(r["独立护持交付"])
    for r in rows(HERE/"alarm-levels.csv.gz"):
        k=r["身份"],int(r["等级"]),int(r["保留主动作和专注"]),r["任务"],r["站位"]
        alarm[k]=float(r["指定目标全部达成"])
    civil={(r["身份"],int(r["等级"]),r["任务条件"]):float(r["整件达成"]) for r in rows(HERE/"civil-levels.csv.gz")}
    joint={(r["身份"],int(r["等级"]),r["距离"],r["站位"],r["协同目标"]):
           tuple(float(r[col]) for col in ("只计本人击破","只计无动作支援","两项同时完成")) for r in rows(HERE/"joint-levels.csv.gz")}
    duties_out=[];evidence=[]
    from itertools import product
    from days import DAYS
    @lru_cache(None)
    def competing(cls,lv,group,case):
        options=[]
        for other in CLASSES:
            if other==cls:continue
            if group=="职能":value=fn(other,lv,*case)[0]
            elif group=="伤害":value=ordinary[other,lv,case]
            elif group=="守闸":value=fronts[(other,lv,1,*case)]
            elif group=="协同":value=alarm[(other,lv,*case)]
            elif group=="民事":value=civil[other,lv,case]
            elif group=="双岗":value=joint[(other,lv,*case[:-1])][case[-1]]
            else:value=min(old(other,lv,s,case) for s in SHELLS)
            options.append((value,other))
        return sorted(options,reverse=True)[1]
    for key,cls in SUBJECTS.items():
        for lv in range(1,21):
            t=tier(lv);checks=[]
            def record(label,w,readings):
                busy,mixed,bard=readings
                duties_out.append([key,lv,t,label,w,busy,mixed,bard,(busy+mixed)/2,(busy+bard)/2])
            def certificate(label,values,cut,needed,mechanism,comparison=(),constraint=None):
                count=sum(v>=cut-1e-10 for v in values)
                threshold=sorted(values,reverse=True)[needed-1]
                supported=threshold if constraint is None else min(threshold,constraint)
                checks.append([label,supported>=cut-1e-10,count,len(values),cut,needed,min(values),max(values),threshold,supported,
                               " / ".join(dict.fromkeys(CLASSES[k] for k in comparison)),mechanism])
            oldvals=[100*mean(old(key,lv,s,d) for d in DAYS) for s in SHELLS]
            duties_out.append([key,lv,t,OLD,.5,"","","",*oldvals])
            parallel=[];reference=[]
            for day in DAYS:
                p=min(old(key,lv,s,day) for s in SHELLS);alternative,who=competing(cls,lv,"日程",day)
                parallel.append(100*(p-alternative) if p>=.25 else 0.);reference.append(who)
            certificate("第二个独立岗位",parallel,10,2,"两队都比普通替补多交付25pp，原日程中再超过第二高异职参照",reference)
            physical=[]
            reference=[]
            for lane,axis in zip(LANES,DAMAGE):
                k=(key,lv,axis);peer=("Bard",lv,axis);w=EXPEND[axis[-2:]]
                b=ref_damage(lv,lane);native=ordinary[k];h=ordinary[peer]
                record(axis,.10/6,average([duties(native,b,h),duties(paid[k],b,paid[peer])],(1-w,w)))
                other,who=competing(cls,lv,"伤害",axis);reference.append(who)
                physical.append(100*(native-max(b,h,other)))
            certificate("常态伤害",physical,10,2,"同条件无外物、无队友、无追加支出的目标有效削血",reference)
            confirmation={}
            for axis,w in WEIGHTS.items():
                outcomes=[fn(key,lv,axis,k) for k in "ABCD"]
                record(axis,w,average([duties(*v) for v in outcomes],CASES))
                others=[competing(cls,lv,"职能",(axis,k)) for k in "ABCD"]
                residual=[100*(x-max(b,h,other)) for (x,b,h),(other,who) in zip(outcomes,others)]
                confirmation[axis]=max(residual)
                reference=[who for _,who in others]
                if axis in (AXES[2],AXES[3]):
                    # A marginal benefit on the actual two-room day must survive alongside a Bard.
                    if 100*old(key,lv,SHELLS[1],DAYS[2])<10:residual=[0]*4
                    certificate(axis,residual,20,2,"同阶诗人后的两室撤回另须留下至少10个百分点",reference)
                if axis in AXES[6:]:
                    certificate(axis,[v if x>=.65 else 0. for v,(x,b,h) in zip(residual,outcomes)],25,2,
                                "同岗诗人及异职替代后仍有准入或限时交付差，整卡达成至少65%",reference)
            for label,cases in ((SEAL,("普通验签","严格验签")),(RELAY,("明亮走廊","昏暗走廊","远地无树","远地配树"))):
                vals=[];gaps=[];reference=[]
                for case in cases:
                    x,b,h=(civil[z,lv,case] for z in (key,"Ref","Bard"))
                    other,who=competing(cls,lv,"民事",case)
                    vals.append(duties(x,b,h));gaps.append(100*(x-max(b,h,other)) if x>=.65 else 0.);reference.append(who)
                record(label,.01,average(vals))
                family=AXES[7] if label==SEAL else AXES[10]
                certificate(label,gaps,25,2,"两种条件过线，且较宽的同类公务至少另有5pp超替代见证",reference,5*confirmation[family])
            normal=[];locked=[];reference=[]
            for hazard,geo,fire in product(("箭阵","光耀"),("集中","分散"),("齐射","集火")):
                for reserve,store in ((0,normal),(1,locked)):
                    case=lv,reserve,hazard,geo,fire
                    field=fronts if reserve else ward
                    a,b,h=(field[(k,*case)] for k in (key,"Ref","Bard"))
                    if reserve:
                        other,who=competing(cls,lv,"守闸",(hazard,geo,fire));reference.append(who)
                        store.append(100*(a-max(b,h,other)))
                    else:store.append(duties(a,b,h))
            record(WARD,.08,average(normal))
            certificate("守闸兼任",locked,10,3,"双方都为纯护持重选招；至少三种，并跨两种危险、站位及火力",reference,guard_margin(locked))
            for task,label,weight in (("先攻",INIT,.02),("豁免",SAVE,.01),("指定一人豁免",CRITICAL,.01)):
                normal=[];locked=[];reference=[]
                for geo in ("集中","分散"):
                    for reserve,store in ((0,normal),(1,locked)):
                        case=lv,reserve,task,geo
                        a,b,h=(alarm[(k,*case)] for k in (key,"Ref","Bard"))
                        other,who=competing(cls,lv,"协同",(reserve,task,geo))
                        if reserve:reference.append(who)
                        dry=[alarm[z,lv,2,task,geo] for z in (key,"Ref","Bard")]
                        alt_dry,_=competing(cls,lv,"协同",(2,task,geo))
                        drygap=100*(dry[0]-max(*dry[1:],alt_dry))
                        if not reserve:store.append(average([duties(a,b,h),duties(*dry)],(.75,.25)))
                        else:store.append(.75*100*(a-max(b,h,other))+.25*drygap)
                record(label,weight,average(normal))
                certificate(label,locked,20 if task=="指定一人豁免" else 10,2,"保留主动作与专注，集中与分散两种站位都能额外交付",reference)
            # Lower bounds come from joint outcomes on the same ordinary character card.
            joint_gaps=[];wide_gaps=[];near_gaps=[];reference=[]
            for reach,geo,task in product(("近位","远位"),("集中","分散"),(INIT,SAVE,CRITICAL)):
                case=reach,geo,task;vals=[]
                for i,x in enumerate(joint[(key,lv,*case)]):
                    alternative,who=competing(cls,lv,"双岗",(*case,i));reference.append(who)
                    other=max(alternative,*(joint[(z,lv,*case)][i] for z in ("Ref","Bard")))
                    vals.append(100*(x-other))
                gap=min(vals);joint_gaps.append(gap)
                (wide_gaps if geo=="分散" else near_gaps).append(gap)
            certificate("同回合双重见证",joint_gaps,10,2,"同卡同时达成与撤去一侧后的两次单岗都过线，兼顾集中与分散",
                        reference,min(max(wide_gaps),max(near_gaps),sorted(physical,reverse=True)[1]))
            for item in checks:evidence.append([key,lv,t,*item])
    write("mission-levels.csv.gz","身份 等级 Tier 任务 出现权重 后援分线pp 混合合流pp 诗人合流pp 混合中心pp 诗人中心pp".split(),duties_out)
    write("residual-levels.csv.gz","身份 等级 Tier 残差检验 通过 合格条件数 条件数 需超替代pp 至少条件数 最小差pp 最大差pp 第k大差pp 覆盖约束后的差pp 各条件第二高异职参照 独立付款或权限".split(),evidence)
    print(len(duties_out),"个逐级任务",len(evidence),"个逐级残差检验")


if __name__=="__main__":build()
