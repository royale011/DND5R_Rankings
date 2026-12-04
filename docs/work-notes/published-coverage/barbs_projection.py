"""Attribute two-party seat changes and expose every high-grade field/dual-duty threshold."""
from collections import defaultdict
from statistics import mean
import argparse
import csv
import gzip
import io
import json
from pathlib import Path
import tempfile
from contextlib import ExitStack, contextmanager
from barbs_results import WORK,FIXED,study_plan,absolute,observations
from library import HERE, CORE, write
from official_func_summary import FIELDS,AXES,CARDS,SUBJECTS
from model_scores import samplepair,FTG

MODES=("archive","legacy","on","off")
TRACE=("本人付费","同伴付费","攻击","检定","豁免","成功改失败","重击降级","法术位","免槽或物品","送出优势","已用优势","追加消耗传奇抗性")


@contextmanager
def writer(name,columns):
    with tempfile.NamedTemporaryFile(dir=HERE,prefix=".barbs-",delete=False) as temp:
        p=Path(temp.name)
        with gzip.GzipFile(filename="",fileobj=temp,mode="wb",mtime=0,compresslevel=4) as zipped:
            with io.TextIOWrapper(zipped,encoding="utf-8-sig",newline="") as f:
                rows=csv.writer(f,lineterminator="\n");rows.writerow(columns)
                yield rows.writerow
    try:
        from official_func_controls import publish_bytes
        # Move already-compressed evidence. The shared writer handles a temporarily open Windows reader.
        publish_bytes(HERE/name,p.read_bytes())
    finally:p.unlink(missing_ok=True)


def short_class(key):
    if key in CORE:return key
    if key==FIXED:return "Bard"
    if key.endswith("@paid-drops"):key=key.removesuffix("@paid-drops")
    if key.endswith(" [已付款本职]"):key=key.removesuffix(" [已付款本职]")
    if key.startswith("base:@shelf/"):return key.split("/")[1]
    core=key.removesuffix(" [关联出版物]")
    return SUBJECTS.get(core,core.split("/")[0])


def fields_and_gates(key,lv,days,field,local_official):
    t=1+(lv>=5)+(lv>=11)+(lv>=17);operator=short_class(key)
    shells=[0.,0.];field_net=[0.,0.];by_group=defaultdict(lambda:[0.,0.]);gates=[]
    def field_margin(i,c,lock,minimum=0):
        x=mean(field[key,i,c,lock])
        if x<minimum:return 0.
        others=sorted((mean(field[parent,i,c,lock]) for parent in CORE if parent!=operator),reverse=True)
        return 100*(x-max(others[1],mean(field["Ref",i,c,lock]),mean(field[FIXED,i,c,lock])))
    daily={};dual=[];control=[]
    for di in range(5*(t-1),5*t):
        margins=[]
        for s in (0,1):
            data=[period[key,di,s] for period in days];seat=100*mean(r["gain"] for r in data)
            shells[s]+=.1*seat;daily[di,s]=seat
            if "双岗" in CARDS[di]["tags"]:
                others=sorted((100*mean(period[p,di,s]["gain"] for period in days) for p in CORE if p!=operator),reverse=True)
                witness=min(mean(period[key,di,s]["means"][i]-(period["Ref",di,s]["means"][i] if local_official else 0)
                                 for period in days) for i in (3,4,5))
                margins.append(seat-others[1] if seat>=25 and witness>1e-8 else 0.)
        if margins:dual.append(min(margins))
        if "控反" in CARDS[di]["tags"]:control.append(daily[di,1])
    for i,(_,w) in enumerate(FIELDS):
        for c in (0,1):
            values=samplepair(field[key,i,c,0],field["Ref",i,c,0],field[FIXED,i,c,0])
            for s in (0,1):
                contribution=w*values[s]/2
                field_net[s]+=contribution;by_group[FTG[i]][s]+=contribution
    shield=[[field_margin(i,c,1) for c in (0,1)] for i in range(3)]
    direct=min(sorted(map(max,shield))[-2],max(x[0] for x in shield),max(x[1] for x in shield))
    gates.append(("守闸兼任",direct,max(map(max,shield)),10,5,True))
    for i,n,cut in ((3,"三人先攻",10),(4,"三人豁免",10),(5,"关键一人豁免",20)):
        x=[field_margin(i,c,1) for c in (0,1)];gates.append((n,min(x),max(x),cut,cut/2,True))
    ctl=bool(control) and min(control)>0 and mean(control)>=10
    for i,n in ((7,AXES[2]),(8,AXES[3])):
        x=[field_margin(i,c,0) for c in (0,1)];gates.append((n,min(x),max(x),20,5,ctl))
    for i,n in zip(range(12,17),AXES[6:]):
        x=[field_margin(i,c,0,.65) for c in (0,1)];gates.append((n,min(x),max(x),25,5,True))
        if i in (13,16):gates.append(("抄签与口令" if i==13 else "连续签收",0.,max(x),25,5,True))
    if len(dual)>=2:gates.append(("第二个独立岗位",sorted(dual)[-2],0.,10,None,True))
    return {"五日":shells,"十七岗位":field_net,**{"岗位/"+k:v for k,v in by_group.items()}},gates


def run(study,label,official_only):
    spec=study_plan(study)
    jobs=[j for j in spec["jobs"] if not official_only or j[0]=="official"]
    if study=="published-confirmation":jobs.extend([["final-selective","standard",lv,512] for lv in range(1,21)])
    audit=[];tier_summary=defaultdict(list)
    with ExitStack() as stack:
        pref="barbs-"+label+"-"
        units=stack.enter_context(writer(pref+"level-modules.csv.gz","输入组 环境 身份 等级 模块 队伍 原档pp 新引擎旧法pp 启用pp 关闭pp 启用减关闭pp 银光规则校正pp 其他共同规则pp".split()))
        gates=stack.enter_context(writer(pref+"gates.csv.gz","输入组 环境 身份 等级 门槛 模式 直接见证pp 侧证pp 直接线pp 侧证线pp 同日条件 直接过线 有独立前置时侧证过线".split()))
        dayfile=stack.enter_context(writer(pref+"days.csv.gz","输入组 环境 身份 等级 冒险日 队伍 确认组 模式 策略 总完成 战斗 非战斗 主岗 副岗 同日双岗 席位净增".split()))
        fieldfile=stack.enter_context(writer(pref+"fields.csv.gz","输入组 环境 身份 等级 岗位 分支 预留动作与专注 模式 确认甲 确认乙".split()))
        usage=stack.enter_context(writer(pref+"uses.csv.gz",["输入组","环境","身份","等级","类型","题号","队伍或分支","预留","确认组","样本","含实际卡数",*TRACE]))
        for g,env,lv,n in jobs:
            source_study="selective-confirmation" if g=="final-selective" else study
            t=1+(lv>=5)+(lv>=11)+(lv>=17)
            active_plan,raw=observations(g,env,lv,source_study)
            roster=set(active_plan["subjects"])
            table_roster=roster|{FIXED}
            same={}
            for m in MODES:
                days,field=absolute(g,env,lv,m,source_study)
                operators=sorted(k for k in roster if k not in ("Ref",FIXED) and not k.endswith("@paid-drops"))
                if not set(operators).issubset({k for k,_,_,_ in field}):raise ValueError(("确认证据缺少当前受评席",g,env,lv,m))
                for k in operators:
                    parts,proof=fields_and_gates(k,lv,days,field,g=="official")
                    for module,v in parts.items():
                        target=same.setdefault((k,module),{})
                        target[m]=v
                    for name,x,y,limit,alt,allowed in proof:
                        gates([g,env,k,lv,name,m,x,y,limit,alt,allowed,bool(allowed and x+1e-9>=limit),
                               "" if alt is None else bool(allowed and y+1e-9>=alt)])
                for rep,incoming in enumerate(days):
                    for (k,di,s),row in incoming.items():
                        if k in table_roster:dayfile([g,env,k,lv,di,s,rep,m,row["policy"],*row["means"],row["gain"]])
                for (k,i,c,h),v in field.items():
                    if k in table_roster:fieldfile([g,env,k,lv,i,c,h,m,*v])
            for (k,module),variants in same.items():
                for s in (0,1):
                    a,l,y,o=(variants[m][s] for m in MODES)
                    units([g,env,k,lv,module,s,a,l,y,o,y-o,y-l,l-a])
                    if module in ("五日","十七岗位"):tier_summary[g,env,k,t,module,s].append((a,l,y,o))
            for r in raw["days"]:usage([g,env,r[0],lv,"五日",r[1],r[2],"",r[3],n,r[4],*r[9]])
            for r in raw["fields"]:usage([g,env,r[0],lv,"岗位",r[1],r[2],r[3],r[4],n,r[5],*r[10]])
            audit.append([g,env,lv,len(operators),n,raw.get("screen",0),raw.get("fieldScreen",0),raw["simulated"],raw["skipped"],spec["revision"]])
    totals=[]
    for k,vals in sorted(tier_summary.items()):
        a,l,y,o=map(mean,zip(*vals))
        totals.append([*k,len(vals),a,l,y,o,y-o,y-l,l-a])
    write(pref+"tiers.csv",["输入组","环境","身份","Tier","模块","队伍","实际等级数","原档pp","新引擎旧法pp","启用pp","关闭pp","启用减关闭pp","银光规则校正pp","其他共同规则pp"],totals)
    write(pref+"coverage.csv",["输入组","环境","等级","非替补身份","每组确认样本","预选样本日","预选样本岗位","实际配对状态","无银光来源机会","执行指纹"],audit)
    print(label,len(jobs),"确认环境包",len(totals),"阶段模块",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--study",required=True);p.add_argument("--label",required=True)
    p.add_argument("--official-only",action="store_true");a=p.parse_args();run(a.study,a.label,a.official_only)
