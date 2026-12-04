"""Compare absolute controlled-test outcomes before and after adjudication on the same official cards."""
import argparse
import gzip
import json
from collections import Counter,defaultdict
from pathlib import Path

from library import HERE, TMP, read, write
from parity_official_probes import WORK


def read_packet(folder,mode,lv):
    with gzip.open(folder/f"{mode}-{lv}.json.gz","rt",encoding="utf8") as fp:
        return json.load(fp)


def calculate(folder, fixed_bard, destination, updated="joint", supplements=()):
    import official_func_summary as old
    from missions import AXES, WEIGHTS, CASES, duties
    from dpr.resource_matrix.model import tier,TIER_LEVELS
    # Reconstruct the measured previous release, including its paid feat and Nova
    # endpoints. Reading the previous generation must not rewrite signed files.
    old.export=lambda *args:None
    _,_,feature=old.controlled(set(old.SUBJECTS),range(1,5))
    summary=defaultdict(lambda:[0.,0.]); checks=[]; totals=defaultdict(lambda:[0.,0.,0.])
    discrepancy=Counter();receipts=[];inherited=[]
    for lv in range(1,21):
        t=tier(lv);levels=TIER_LEVELS[t-1][1]-TIER_LEVELS[t-1][0]+1
        pre,post=(read_packet(folder,mode,lv) for mode in ("before",updated))
        if "Bard@fixed" not in pre:
            pre["Bard@fixed"]=read_packet(fixed_bard,"before",lv)["Bard@fixed"]
            post["Bard@fixed"]=read_packet(fixed_bard,updated,lv)["Bard@fixed"]
        from run_trial import digest
        for path,axes,covered_levels in supplements:
            if lv not in covered_levels:continue
            for mode,base in (("before",pre),(updated,post)):
                other=read_packet(path,mode,lv)
                if set(other)!=set(base):raise ValueError(("incomplete independent control roster",path,lv,mode))
                for k,values in other.items():
                    if set(values)!={str(n) for n in axes} or any(len(v)!=4 for v in values.values()):
                        raise ValueError(("unmatched independent case replay",path,k,lv))
                    base[k].update(values)
                file=path/f"{mode}-{lv}.json.gz"
                receipts.append((lv,mode," / ".join(map(str,axes)),len(other),path.name,digest(file)))
        if set(pre)!=set(post) or not {*old.SUBJECTS,"Ref","Bard@fixed"}<=set(pre):
            raise ValueError(("missing comparison seats",lv))
        base_cases={(cls,axis,case):feature(cls,lv,axis,case)[0] for cls in set(old.SUBJECTS.values())
                    for axis in AXES for case in "ABCD"}
        for k,cls in old.SUBJECTS.items():
            for i,axis in enumerate(AXES):
                for j,case in enumerate("ABCD"):
                    previous=feature(k,lv,axis,case)
                    after=[];recreated=[]
                    for seat,actual in zip((k,"Ref","Bard@fixed"),previous,strict=True):
                        if str(i) not in post[seat]:
                            after.append(actual);recreated.append(actual);continue
                        x=pre[seat][str(i)][j];y=post[seat][str(i)][j]
                        # An unaffected endpoint retains the previous certified
                        # specialty. Changed endpoints use an actual full-card test.
                        measured=abs(y-x)>1e-9
                        if measured and abs(actual-x)>1e-6:
                            discrepancy[seat.split("/")[0],axis,case]+=1
                        if not -1e-8<=y<=1+1e-8:raise ValueError((seat,lv,axis,case,y))
                        selected=max(0.,min(1.,y)) if measured else actual
                        if seat==k and k!=cls and str(i) in post[cls]:
                            parent_old=base_cases[cls,axis,case]
                            parent_before=pre[cls][str(i)][j];parent_now=post[cls][str(i)][j]
                            # The archived child and class agreed on this exact
                            # task, and the full new cards again produce the same
                            # absolute value. A stale reproduction of the old child
                            # alone must not erase an inherited change.
                            if abs(actual-parent_old)<=1e-9 and abs(y-parent_now)<=1e-9:
                                parent_selected=parent_now if abs(parent_now-parent_before)>1e-9 else parent_old
                                if abs(selected-parent_selected)>1e-9:
                                    inherited.append((k,cls,lv,axis,case,actual,parent_old,y,parent_now,selected,parent_selected))
                                selected=parent_selected
                        after.append(selected)
                        recreated.append(x)
                    then,now=duties(*previous),duties(*after)
                    deltas=[.5*((now[0]+now[n+1])-(then[0]+then[n+1])) for n in (0,1)]
                    group=summary[k,t]
                    for n in (0,1):group[n]+=.5*WEIGHTS[axis]*CASES[j]*deltas[n]/levels
                    for n in (0,1,2):totals[k,t,axis][n]+=CASES[j]*after[n]/levels
                    checks.append((k,cls,lv,t,axis,case,*previous,*recreated,*after,*deltas))
    destination.mkdir(parents=True,exist_ok=True)
    write(destination/"official-parity-probe-cells.csv.gz",
          ["身份","本职","等级","Tier","分项","题目",*(label+seat for label in ("旧签出","原流程复现","本次联合实测")
             for seat in ("受评","替补","固定诗人")),"未乘任务权重的混合差pp","未乘任务权重的诗人差pp"],checks)
    write(destination/"official-parity-control-deltas.csv",["身份","Tier","混合差pp","诗人差pp"],
          ((k,t,*v) for (k,t),v in sorted(summary.items())))
    if receipts:write(destination/"official-parity-control-confirmations.csv",["等级","规则版本","单项下标","同场身份","独立重测","SHA256"],receipts)
    write(destination/"official-parity-inherited-cells.csv",["子职","本职","等级","分项","题目","先前子职","先前本职",
          "新版子职原始完成率","新版本职原始完成率","独立沿用旧表会得到","同项实际采用"],inherited)
    write(destination/"official-controlled-features.csv.gz",["身份","本职","Tier","分项","本席完成率","普通替补完成率","固定诗人完成率","实测等级数","题目数"],
          ((k,old.SUBJECTS[k],t,axis,*v,len(old.levels(t)),4) for (k,t,axis),v in sorted(totals.items())))
    print(len(checks),"complete three-seat cases;",sum(discrepancy.values()),"changed cases with a different previous specialized endpoint",
          dict(discrepancy),flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input",type=Path,default=WORK.parent/"official-joint")
    p.add_argument("--updated",choices=("current","joint"),default="joint")
    p.add_argument("--fixed-bard",type=Path,default=WORK.parent/"fixed-bard-probes")
    p.add_argument("--output",type=Path,default=WORK.parent/"results")
    a=p.parse_args();supplements=((WORK.parent/"official-support-controls",(2,5),range(1,21)),
                                  (WORK.parent/"official-help-five",(4,),(5,)))
    calculate(a.input,a.fixed_bard,a.output.resolve(),a.updated,supplements)
