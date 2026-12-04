"""Release exact complete tiers as soon as candidate and all 13 damage controls are sealed."""
from collections import Counter,defaultdict
from statistics import mean
from official_func_summary import (HERE,CACHE,FIELD,CLASSES,SUBJECTS,levels,rows,export,project,
                                 LANES,DAMAGE,INIT,SAVE,CRITICAL,damage_weights,ref_damage)
from official_func_damage_inputs import load as signed_damage,gradeable,PendingSignatures,ACTIVE
import hashlib,json
from official_func_controls import publish_bytes
from official_func_total_manifest import COLUMNS, public_inputs, public_functional, seal, compare_totals

def run(*,published=False):
    done=HERE/"dpr-levels.csv.gz"
    physical,receipt=public_inputs() if published else signed_damage(raw_percentages=True)
    bits={k:tuple(float(v)/100 for v in q) for k,q in physical.items()}
    if published:
        raw,kept,passes=public_functional()
    else:
        raw={(r["身份"],int(r["Tier"])):r for r in rows(HERE/"official-functional.csv")}
    roster={k:r["本职"] for (k,t),r in raw.items()};bases={k for k,cls in roster.items() if k==cls}
    if len(bases)!=13 or any((k,t) not in raw for k in roster for t in range(1,5)):
        raise ValueError("公布功能表的本职与四个阶段不完整")
    validation=HERE/"official-functional-validation.json"
    if not published and validation.exists():
        signed=json.loads(validation.read_text("utf8"))["files"]
        for name in ("official-functional.csv","official-gate-inputs.csv.gz","official-gates.csv.gz"):
            if name in signed:
                with (HERE/name).open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
                if actual!=signed[name]:raise PendingSignatures("正在重发布官方功能与高档见证："+name)
    old={(r["身份"],int(r["Tier"])):r for r in rows(FIELD/"scores.csv")}
    if not published:
        kept=defaultdict(set);passes=defaultdict(set)
        for r in rows(HERE/"official-gate-inputs.csv.gz"):
            kept[r["身份"],int(r["等级"])].update(filter(None,r["复测前具名见证"].split(" / ")))
        for r in rows(HERE/"official-gates.csv.gz"):
            if r["通过"]=="True":passes[r["身份"],int(r["等级"])].add(r["资格"])
    model={int(r["Tier"]):tuple(float(r[n]) for n in ("净增中心pp","档序中心","每pp斜率")) for r in rows(FIELD/"conversion.csv")}
    field_pending=set();flag=CACHE/"guardians.json"
    if not published and flag.is_file():
        update=json.loads(flag.read_text("utf8"))
        for t in range(1,5):
            if any(update["subjects"][str(l)] for l in levels(t)) and any(update["revision"] not in raw[k,t]["运行指纹"].split("+") for k in roster):
                field_pending.add(t)
    out=[]
    for t in range(1,5):
        if t in field_pending:continue
        if any((o,l,n) not in bits for o in bases for l in levels(t) for n in DAMAGE):continue
        for k,cls in roster.items():
            if not gradeable(k,t,bases,levels,DAMAGE,bits):continue
            protected=Counter()
            for l in levels(t):
                labels=set(passes[k,l]);older=kept[k,l]
                if "第二个独立岗位" in older:labels.add("第二个独立岗位")
                dif=[]
                for n,lane in zip(DAMAGE,LANES):
                    runner=sorted((bits[o,l,n][0] for o in bases if o!=cls),reverse=True)[1]
                    dif.append(100*(bits[k,l,n][0]-max(bits["Bard",l,n][0],ref_damage(l,lane),runner)))
                if sorted(dif,reverse=True)[1]>=10-1e-10:
                    labels.add("常态伤害")
                    if "同回合双重见证" in older:labels.add("同回合双重见证")
                protected.update(labels)
            active={n for n,count in protected.items() if count>len(levels(t))/2};both="同回合双重见证" in active
            active.discard("同回合双重见证")
            cap="S++" if both and "常态伤害" in active and active&{INIT,SAVE,CRITICAL} else "S+" if active else "S"
            a,b=damage_weights(k,t,bits);q=raw[k,t]
            m=float(q["九成混合净增pp"])+a;s=float(q["九成诗人净增pp"])+b
            _,score,letter=project((m+s)/2,model[t],cap);prior=old.get((k,t),{})
            out.append([k,cls,t,m,s,(m+s)/2,a,b,cap,score,letter,prior.get("综合定档分",""),prior.get("综合档","")," / ".join(sorted(active))])
    if published:
        compare_totals(out)
        print("凭已发布的个人伤害、两队与资格复原全部",len(out),"项",flush=True)
        return len(out)
    export("official-totals-ready.csv",COLUMNS,out)
    sensitivity=HERE/"official-paid-sensitivity.csv"
    if sensitivity.is_file():
        weights={(r["身份"],int(r["Tier"])):r for r in rows(sensitivity)}
        effective=[]
        for r in out:
            k,t=r[0],r[2];v=weights[k,t];points=[]
            for suffix in ("先验零","半量","中心","双量"):
                q=float(v[suffix+"九成pp"])+(r[6]+r[7])/2
                lo=project(q,model[t],"S");hi=project(q,model[t],"S++")
                if suffix=="中心":points.extend((r[9],r[10]))
                elif lo[1:]==hi[1:]:points.extend(lo[1:])
                elif done.is_file() and v[suffix+"总分"]:points.extend((v[suffix+"总分"],v[suffix+"档"]))
                else:points.extend(("",""))
            effective.append([k,t,*points])
        export("official-paid-sensitivity-ready.csv","身份 Tier 先验零分 先验零档 半量分 半量档 中心分 中心档 双量分 双量档".split(),effective)
    receipt["scored_tiers"]={str(t):sum(r[2]==t for r in out) for t in range(1,5)}
    receipt["eligible_N_own_cells"]=sum(k in roster and n in DAMAGE for k,l,n in bits)
    receipt["expected_eligible_N_own_cells"]=len(roster)*20*len(DAMAGE)
    receipt["included_functional_snapshots"]=sorted({r["运行指纹"] for r in raw.values()})
    receipt["functional_source_update_pending_tiers"]=sorted(field_pending)
    receipt["missing_reference_cells"]={}
    for t in range(1,5):
        gaps={}
        for cls in sorted(bases):
            absent=[(l,n) for l in levels(t) for n in DAMAGE if (cls,l,n) not in bits]
            if absent:gaps[cls]={"count":len(absent),"levels":sorted({l for l,_ in absent})}
        receipt["missing_reference_cells"][str(t)]=gaps
    audit=HERE/"official-damage-join.json"
    publish_bytes(audit,(json.dumps(receipt,ensure_ascii=False,indent=2)+"\n").encode("utf8"))
    if len(out)==604 and receipt["eligible_N_own_cells"]==receipt["expected_eligible_N_own_cells"]:
        existed=(HERE/"official-totals-run.json").is_file()
        manifest=seal(out,physical,receipt,roster,DAMAGE,raw,kept,passes)
        if not existed:
            run(published=True)
            print("官方综合604项已封版",manifest["identity"],flush=True)
    if done.is_file() and (HERE/"official-totals.csv").is_file():
        full={(r["身份"],int(r["Tier"])):r for r in rows(HERE/"official-totals.csv")}
        assert len(out)==len(full)
        for r in out:
            q=full[r[0],r[2]]
            assert (r[8],r[9],r[10])==(q["资格上限"],float(q["综合定档分"]),q["档位"]),r
    print("含全部十三对照、已核独立档位",len(out),flush=True)
    return len(out)
if __name__=="__main__":
    import argparse,time
    parser=argparse.ArgumentParser();parser.add_argument("--watch",action="store_true")
    parser.add_argument("--verify-published",action="store_true")
    parser.add_argument("--verify-final-dpr",action="store_true");args=parser.parse_args()
    if args.verify_published or args.verify_final_dpr:
        run(published=True)
        if args.verify_final_dpr:
            from official_func_total_manifest import verify_final_dpr
            verify_final_dpr()
        raise SystemExit
    previous=None;last_nova=None;complete_nova=None
    while True:
        full=HERE/"dpr-levels.csv.gz";partial=HERE/"dpr-ready-levels.csv.gz";lanes=HERE/"dpr-certified-lanes.csv.gz";totals=HERE/"official-totals.csv"
        nova_input=HERE/"dpr-nova-off-levels.csv.gz";nova_pairs=HERE/"nova-physical-pairs.csv.gz"
        stamp=tuple((p.stat().st_size,p.stat().st_mtime_ns) if p.is_file() else None for p in
                    (full,partial,lanes,totals,nova_input,nova_pairs,ACTIVE,HERE/"official-functional-validation.json",HERE/"dpr-run.json",CACHE/"guardians.json"))
        if previous!=stamp:
            try:
                run()
                focal={"Cleric","Bard","Cleric/Discipline Domain/WoW","Cleric/Life Domain/XPHB","Cleric/Grave Domain/RHW"}
                available={(r["身份"],int(r["Tier"])) for r in rows(HERE/"official-totals-ready.csv")}
                nova=tuple(t for t in range(1,5) if all((k,t) in available for k in focal))
                from official_func_damage_inputs import revision
                validation=HERE/"official-functional-validation.json"
                data_hash=json.loads(validation.read_text("utf8"))["files"].get("official-functional.csv") if validation.is_file() else None
                pair_stamp=(nova_pairs.stat().st_size,nova_pairs.stat().st_mtime_ns) if nova_pairs.is_file() else None
                epoch=(revision(),data_hash,pair_stamp)
                probe=(nova,epoch,nova_input.stat().st_mtime_ns if nova_input.is_file() else None)
                if args.watch and probe!=last_nova and complete_nova!=epoch:
                    from official_func_nova_grade import run as challenge
                    passed=challenge(ready_only=True);last_nova=probe
                    if len(passed)==4:complete_nova=epoch
            except PendingSignatures as error:
                if not args.watch:raise
                print("保留上批完整表，待配套指纹",str(error),flush=True)
            except PermissionError as error:
                if not args.watch:raise
                print("文件仍由另一读者占用，稍后重试",error.filename,flush=True)
                time.sleep(10)
                continue
            previous=stamp
        if not args.watch or totals.is_file() and (HERE/"official-totals-run.json").is_file():break
        time.sleep(45)
