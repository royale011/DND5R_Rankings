"""Join actual two-shell days, field tests and independent endpoints; re-open the high-rank gates."""
import argparse
import json
from collections import defaultdict
from functools import cache
from pathlib import Path
from statistics import mean

from library import CORE,HERE,TMP,read,write
import official_func_summary as original
from barbs_results import absolute,FIXED
from model_scores import samplepair,double_duty_margin
from reference import FIELDS
from missions import AXES
from dpr.resource_matrix.model import tier,TIER_LEVELS


def tags(value):
    return {v.strip() for v in value.split("/") if v.strip()}


def join(destination,mode="on",study=None,extra_control=None):
    folder=destination.resolve();folder.mkdir(parents=True,exist_ok=True)
    roster=original.SUBJECTS
    old={(r["身份"],int(r["Tier"])):r for r in read(HERE/"official-functional.csv")}
    control_delta={(r["身份"],int(r["Tier"])):[float(r[c+"差pp"]) for c in ("混合","诗人")]
                   for r in read(folder/"official-parity-control-deltas.csv")}
    if extra_control:
        for r in read(extra_control):
            v=control_delta[r["身份"],int(r["Tier"])]
            for i,c in enumerate(("混合","诗人")):v[i]+=float(r[c+"差pp"])
    evidence={(r["身份"],int(r["等级"])):tags(r["复测前具名见证"])
              for r in read(HERE/"official-gate-inputs.csv.gz")}
    probes=defaultdict(dict)
    for r in read(folder/"official-parity-probe-cells.csv.gz"):
        probes[int(r["等级"]),r["分项"],r["题目"]][r["身份"]]=tuple(float(r["本次联合实测"+s]) for s in ("受评","替补","固定诗人"))
    raw_fields={};fixed_fields={};dayscores=defaultdict(list);fieldscores=defaultdict(list);policy=[]
    day_ok={};field_receipts=[];day_receipts=[];peer_receipts=[]
    cards=json.loads((HERE.parent/"tier-adventure-days/cards.json").read_text("utf8"))["cards"]
    for lv in range(1,21):
        t=tier(lv)
        days,field=absolute("official","standard",lv,mode,study,public=(mode!="archive" and study is None))
        if mode=="on" and study is None:
            from parity_peer_inputs import from_archive
            peers=from_archive(lv)
            for (k,idx,sh),v in peers["day"].items():
                benchmark=100*mean(batch[k,idx,sh]["gain"] for batch in days)
                if abs(v-benchmark)>1e-8:raise ValueError(("qualification reference has a different confirmed day",lv,k,idx,sh,v,benchmark))
            for key,v in peers["field"].items():
                if max(abs(x-y) for x,y in zip(v,field[key],strict=True))>1e-9:
                    raise ValueError(("qualification reference has a different independent field",lv,key))
            peer_receipts.append((lv,len(peers["day"]),len(peers["field"])))
        selected=range(5*t-5,5*t)
        def result(k,d,s):
            v=[b[k,d,s] for b in days]
            ref=[b["Ref",d,s] for b in days]
            return tuple(50*(v[0]["means"][j]+v[1]["means"][j]-ref[0]["means"][j]-ref[1]["means"][j])
                         for j in (0,3,4,5))
        wins={(k,d,s):result(k,d,s) for k in roster for d in selected for s in (0,1)}
        for (k,i,c,h),v in field.items():
            if k in roster or k=="Ref":raw_fields[k,lv,i,c,h]=v
            if k==FIXED:fixed_fields[lv,i,c,h]=v
            if k in roster or k in ("Ref",FIXED):
                field_receipts.append((k,lv,t,i,FIELDS[i][0],c,h,*v))
        for k,cls in roster.items():
            dayscores[k,t].append(tuple(.5*mean(wins[k,d,s][0] for d in selected) for s in (0,1)))
            for d in selected:
                for s in range(2):
                    a,b=(batch[k,d,s] for batch in days)
                    day_receipts.append((k,lv,t,d,s,a["policy"],b["policy"],100*a["gain"],100*b["gain"],*wins[k,d,s]))
            controls=[wins[k,d,1][0] for d in selected if "控反" in cards[d].get("tags",())]
            day_ok[k,lv]=bool(controls) and min(controls)>0 and mean(controls)>=10-1e-10
            independent=evidence[k,lv]
            if mode!="archive":
                twin=[]
                for d in selected:
                    if "双岗" not in cards[d].get("tags",()):continue
                    gaps=[]
                    for s in (0,1):
                        gain,*delivered=wins[k,d,s]
                        gaps.append(double_duty_margin(gain,delivered,(wins[z,d,s][0] for z in CORE if z!=cls)))
                    twin.append(min(gaps))
                independent.discard("第二个独立岗位")
                if sum(x>=10 for x in twin)>=2:independent.add("第二个独立岗位")
                for i in (2,3,6,7,8,9,10):
                    axis=AXES[i];independent.discard(axis);gaps=[]
                    for case in "ABCD":
                        rows=probes[lv,axis,case];x,b,h=rows[k]
                        other=sorted((rows[z][0] for z in CORE if z!=cls),reverse=True)[1]
                        gaps.append(100*(x-max(b,h,other)) if i<6 or x>=.65 else 0.)
                    if (i>=6 or day_ok[k,lv]) and sorted(gaps,reverse=True)[1]>=(25 if i>=6 else 20)-1e-10:
                        independent.add(axis)
            for i,(name,w) in enumerate(FIELDS):
                branches=[]
                for c in (0,1):
                    v=field[k,i,c,0];ref=field["Ref",i,c,0];bard=field[FIXED,i,c,0]
                    branches.append((100*mean(v),*samplepair(v,ref,bard)))
                fieldscores[k,t,i].append(tuple(map(mean,zip(*branches))))
    gate_rows=[];passed=defaultdict(set)
    def record(proofs,per_tier):
        gate_rows.extend(proofs)
        for (k,t),categories in per_tier.items():
            for label,levels in categories.items():
                for lv in levels:passed[k,lv].add(label)
    caps=original.rank.retest(raw_fields,qualifying_levels=evidence,control_days=day_ok,subjects=roster,
        recorder=record,fixed_bard=fixed_fields)
    updated=[];roles=[];checks=[]
    for (k,t),r in old.items():
        days=tuple(map(mean,zip(*dayscores[k,t])))
        p=[0.,0.]
        for i,(label,w) in enumerate(FIELDS):
            own,mixed,bard=map(mean,zip(*fieldscores[k,t,i]))
            roles.append((k,t,label,w,own,mixed,bard))
            p[0]+=w*mixed;p[1]+=w*bard
        ctrl=[float(r["控制题"+c+"贡献pp"])+(0 if mode=="archive" else control_delta[k,t][i]) for i,c in enumerate(("混合","诗人"))]
        subtotal=tuple(d+f+v for d,f,v in zip(days,p,ctrl,strict=True))
        cap,why=caps[k,t]
        updated.append((k,roster[k],t,*days,*p,*ctrl,*subtotal,cap," / ".join(why),f"parity/{study or mode}"))
        if mode=="archive":
            original_terms=[float(r[m+c+"贡献pp"]) for m in ("五日","十七岗位","控制题") for c in ("混合","诗人")]
            err=max(abs(a-b) for a,b in zip(original_terms,(*days,*p,*ctrl),strict=True))
            if err>1e-7 or cap!=r["资格上限"]:raise ValueError(("archive does not reproduce",k,t,err,cap,r["资格上限"]))
        checks.append((k,t,r["资格上限"],cap,r["高档见证"]," / ".join(why)))
    write(folder/"official-functional.csv",list(next(iter(old.values()))),updated)
    write(folder/"official-roles.csv.gz",list(next(iter(read(HERE/"official-roles.csv.gz")))),roles)
    write(folder/"official-parity-gates.csv.gz",list(next(iter(read(HERE/"official-gates.csv.gz")))),gate_rows)
    write(folder/"official-parity-cap-changes.csv",["身份","Tier","旧上限","新上限","旧见证","新见证"],checks)
    write(folder/"official-parity-fields.csv.gz",["身份","等级","Tier","岗位编号","岗位","场景分支","保留主动作和专注","样本甲","样本乙"],field_receipts)
    write(folder/"official-parity-days.csv.gz",["身份","等级","Tier","场景","队伍","甲策略","乙策略","甲净增pp","乙净增pp","平均净增pp","首岗差pp","次岗差pp","同时完成差pp"],day_receipts)
    if peer_receipts:write(folder/"parity-qualification-reference-check.csv",["等级","与正式官方相同的双岗日比较值","与正式官方相同的双确认岗位格"],peer_receipts)
    # The score replayer consumes the same per-level gate contract as the first
    # release. A new signature covers the actual measurements used in this run.
    from run_trial import digest
    import hashlib
    mark=hashlib.sha256("".join(digest(folder/n) for n in ("official-parity-days.csv.gz","official-parity-fields.csv.gz",
                "official-parity-probe-cells.csv.gz","official-parity-gates.csv.gz")).encode()).hexdigest()
    updated=[(*row[:-1],mark) for row in updated]
    write(folder/"official-functional.csv",list(next(iter(old.values()))),updated)
    table={(r[0],r[2]):r for r in updated}
    evidence_rows=[]
    for k,cls in sorted(roster.items()):
        for lv in range(1,21):
            t=tier(lv);row=table[k,t]
            evidence_rows.append((k,cls,lv,t,*row[9:11]," / ".join(sorted(evidence[k,lv])),
                                  " / ".join(sorted(passed[k,lv])),row[-1]))
    write(folder/"official-totals-qualification-inputs.csv.gz",list(next(iter(read(HERE/"official-totals-qualification-inputs.csv.gz")))),evidence_rows)
    write(folder/"official-gates.csv.gz",list(next(iter(read(HERE/"official-gates.csv.gz")))),gate_rows)
    write(folder/"official-gate-inputs.csv.gz",list(next(iter(read(HERE/"official-gate-inputs.csv.gz")))),
          ((k,lv,day_ok[k,lv]," / ".join(sorted(values))) for (k,lv),values in sorted(evidence.items())))
    (folder/"official-parity-functional-id.txt").write_text(mark+"\n","ascii")
    print(len(updated),"official tier rows;",len(roles),"weighted roles;",len(gate_rows),"level-gate witnesses",flush=True)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--destination",type=Path,default=TMP/"parity/results")
    p.add_argument("--mode",choices=("archive","legacy","on","off"),default="on")
    p.add_argument("--study");p.add_argument("--extra-controlled",type=Path)
    a=p.parse_args();join(a.destination,a.mode,a.study,a.extra_controlled)
