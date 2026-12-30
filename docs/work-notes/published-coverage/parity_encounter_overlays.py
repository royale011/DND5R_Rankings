"""Compose an independently verified, source-specific encounter correction with the frozen main run."""
import argparse
import json
import math
from collections import defaultdict
from pathlib import Path
from parity_inputs import WORK
from library import CORE,TMP,write,write_bytes
from prepare import readzip,writezip
from run_trial import digest
from strength.storage import copy_snapshot
from parity_obligations import expected as expected_jobs,verify_source_parent,source_manifest,has_residual_rules


def slots(doc):
    if "rows" in doc:return "rows",lambda r:r["key"],lambda r:(r["key"],r["day"],r["shell"])
    if "data" in doc:return "data",lambda r:r[0],lambda r:tuple(r[:5])
    if "all" in doc:return "all",lambda r:r[0],lambda r:(r[0],r[1])
    raise ValueError("unrecognized encounter result")


def unchanged_row(r):
    return {k:v for k,v in r.items() if k!="inherit"} if isinstance(r,dict) else r


def copy_unchanged(path,to,expected=None):
    # Unmodified results, receipts and engine.json must outlive complete/ independently.
    copy_snapshot(path,to,expected if expected is not None else digest(path))


def signed_sources(manifests):
    """Read the signed incidence lists. A later residual source physically includes the specialist rules."""
    jobs=defaultdict(dict)
    for path in manifests:
        doc=json.loads(path.read_text("utf8"))
        verify_source_parent(doc,path)
        if set(doc["controls"])!={"Ref",*CORE}:raise ValueError(("unmatched actor controls",path))
        for row in doc["tasks"]:
            if row["kind"] in ("regionalWindows","controlled"):continue
            group,env,lv,task,k=(row[c] for c in ("group","env","lv","kind","key"))
            source=(TMP/row["file"]).resolve()
            source.relative_to(TMP.resolve())
            if source.relative_to(source.parents[2]).as_posix()!=f"{env}/{task}/level-{lv}.json.gz":
                raise ValueError(("incorrect physical patch path",source))
            plan=jobs[group,env,int(lv),task]
            if k in plan and not has_residual_rules(path):
                raise ValueError(("unresolved action overlap",group,env,lv,task,k))
            plan[k]=source.parents[2]
    return jobs


def resolved_rows(group,stage,lv,task,old,joint):
    """The new observations contain all interacting rules and the common fourth seat in one run."""
    if task.startswith("harm") or not joint:return {},{}
    from barbs_named_results import patches as observed
    source=observed("final-"+group,stage,lv,public=joint=="published")
    changed={};ancestry=defaultdict(set)
    if task.startswith("day"):
        rep=int(task[-1])
        for code,variants in source["days"][rep].items():
            k,di,sh=code.rsplit("|",2);key=(k,int(di),int(sh))
            if key not in old:
                if k=="Bard@fixed":continue
                raise ValueError(("joint day outside cohort",group,stage,lv,key))
            v=variants["on"];row=old[key].copy()
            if (len(v["means"])!=13 or len(v["blocks"])!=8 or
                    not all(math.isfinite(a) for a in [*v["means"],*v["blocks"],v["se"],v["gain"]])):
                raise ValueError(("incomplete joint day",group,lv,rep,key))
            row.update((col,v[col]) for col in ("means","policy","gain","se","blocks"))
            row.pop("inherit",None);changed[key]=row
            ancestry[v["source"]].add((k,v["kind"]))
        # A different paired Ref changes net and paired error even when the
        # participant's own mean is identical. Require the complete new pair.
        for key,before in old.items():
            k,di,sh=key
            ref=changed.get(("Ref",di,sh),old["Ref",di,sh])
            row=changed.get(key,before)
            if abs(row["gain"]-(row["means"][0]-ref["means"][0]))>1e-10:
                raise ValueError(("changed reference needs matched confirmation",group,stage,lv,key))
    elif task=="field0":
        for code,v in source["fields"].items():
            k,idx,branch,locked=code.rsplit("|",3);coord=(k,lv,int(idx),int(branch),int(locked))
            if coord not in old and k!="Bard@fixed":
                raise ValueError(("joint duty outside cohort",group,stage,coord))
            policy,a,b=v["on"]
            if not all(0<=x<=1 for x in (a,b)):raise ValueError(("invalid field result",coord))
            changed[coord]=[*coord,policy,a,b];ancestry[v["source"]].add((k,v["kind"]))
        if joint=="published":
            offered={k[1:] for k in old if k[0]=="Bard"}
            measured={k[1:] for k in old.keys()|changed.keys() if k[0]=="Bard@fixed"}
            if measured!=offered:
                raise ValueError(("fixed fourth-seat solo probes not fully reconciled",group,stage,lv,offered-measured))
    else:raise ValueError(("unknown corrected assay",task))
    return changed,{k:{"witnesses":sorted(v)} for k,v in ancestry.items()}


def compose(root,group,affected,label="resolved",joint="published",levels=None):
    original=root/group/"batches/complete";target=root/group/"batches"/label
    if not original.is_dir():raise ValueError(original)
    receipts=[];used=set();completed=set()
    due=expected_jobs(root,group)
    invalid={key for key in affected if key[0]==group and (key[1],key[3],key[2]) not in due}
    if invalid:raise ValueError(("a correction refers to an unpublished encounter",sorted(invalid)))
    if levels is not None:due={j for j in due if j[2] in levels}
    for stage,task,lv in sorted(due,key=lambda x:(x[2],x[0],x[1])):
        path=original/stage/task/f"level-{lv}.json.gz"
        if not path.is_file():raise ValueError(("missing confirmed base encounter",group,stage,task,lv))
        rel=path.relative_to(original);lv=int(path.name.split("-")[1].split(".")[0])
        stage,task=rel.parts[:2];dest=target/rel
        completed.add((stage,task,lv))
        source_receipt=path.with_name(path.name.replace(".json.gz",".receipt.json"))
        proof=json.loads(source_receipt.read_text("utf8"))
        if proof["result"]!=digest(path):raise ValueError(("predecessor encounter receipt",path))
        patches=affected.get((group,stage,lv,task),{})
        if not patches and (not joint or task.startswith("harm")):
            copy_unchanged(path,dest,proof["result"])
            copy_unchanged(source_receipt,dest.with_name(source_receipt.name))
            continue
        a=readzip(path)
        slot,owner,coord=slots(a)
        old={coord(r):r for r in a[slot]};replacement={};ancestry={}
        if len(old)!=len(a[slot]):raise ValueError(("repeated base coordinates",rel))
        for source in sorted(set(patches.values())):
            extra=source/rel
            if not extra.is_file():raise ValueError(("expected class-specific test",group,extra))
            b=readzip(extra);keys={k for k,p in patches.items() if p==source}
            for field in ("n","seed","seeds","screen","training","condition"):
                if field in a and a[field]!=b.get(field):raise ValueError(("different sampling",field,rel))
            new={coord(r):r for r in b[slot]}
            if len(new)!=len(b[slot]):raise ValueError(("repeated encounter coordinates",rel))
            changed={k for k in old if owner(old[k]) in keys}
            aliases=set()
            if slot=="all" and "parentShares" in b:
                from parity_branch_harm import NORMAL,PAID
                shares=b["parentShares"]
                if set(shares)!=set(CORE) or any(not 0<=s<=1 for s in shares.values()):
                    raise ValueError(("invalid funded physical reference",group,lv))
                aliases={who+NORMAL for who in CORE}|{who+PAID for who,p in shares.items() if p}
                if not aliases<=keys or any(sum(owner(r)==k for r in new.values())!=6 for k in aliases):
                    raise ValueError(("missing paid character reference",group,lv))
                a["parentShares"]=shares
            if ({owner(old[k]) for k in changed}|aliases)!=keys or not changed<=new.keys():
                raise ValueError(("class level missing in overlay",rel,keys))
            controls=[k for k in old.keys()&new.keys() if owner(old[k]) in {"Ref",*CORE}]
            if {owner(old[k]) for k in controls}!={"Ref",*CORE} or any(unchanged_row(old[k])!=unchanged_row(new[k])
                    for k in controls if owner(old[k]) not in keys):
                raise ValueError(("comparison seat changed",group,rel))
            changed.update(k for k,r in new.items() if owner(r) in aliases)
            replacement.update((k,new[k]) for k in changed)
            ancestry[digest(extra)]={"affected":sorted(keys),"fixedComparisons":sum(owner(old[k]) not in keys for k in controls)}
        full,history=resolved_rows(group,stage,lv,task,old|replacement,joint)
        replacement.update(full)
        if not replacement:
            copy_unchanged(path,dest,proof["result"]);copy_unchanged(source_receipt,dest.with_name(source_receipt.name));continue
        a[slot]=[replacement.get(coord(r),r) for r in a[slot]]
        a[slot].extend(replacement[k] for k in sorted(replacement.keys()-old.keys()))
        writezip(dest,a)
        metadata={"source":proof["result"],"overlays":ancestry,"jointSources":history,"result":digest(dest),"job":proof["job"]}
        write_bytes(dest.with_name(source_receipt.name),json.dumps(metadata,ensure_ascii=False,sort_keys=True).encode("utf8"))
        receipts.append((group,stage,lv,task,len(patches),len(replacement),sum(v["fixedComparisons"] for v in ancestry.values()),
                         proof["result"]," / ".join(sorted(ancestry|history)),metadata["result"]))
        used.add((group,stage,lv,task))
    expected={key for key,vs in affected.items() if key[0]==group and vs and (key[1],key[3],key[2]) in due}
    if not expected<=used:raise ValueError(("unmerged verified encounters",expected-used))
    if completed!=due:raise ValueError(("incomplete confirmed settings",group,due-completed))
    engine=digest(original/"engine.json")
    copy_unchanged(original/"engine.json",target/"engine.json",engine)
    marker="coverage.json" if levels is None else "subset-coverage.json"
    write_bytes(target/marker,json.dumps({"coordinates":len(completed),"engine":engine,
                "amended":len(used),"newResults":[r[-1] for r in receipts]},sort_keys=True).encode())
    return receipts


def join(root,manifests,labels,joint,levels=None):
    affected=signed_sources(manifests)
    rows=[]
    for g in labels:rows.extend(compose(root,g,affected,"resolved" if levels is None else "resolved-check",joint,levels))
    where=root/("results/parity-encounter-overlays.csv" if levels is None else "verification/parity-encounter-subset.csv")
    where.parent.mkdir(parents=True,exist_ok=True)
    write(where.resolve(),["人物组","场景","等级","批次","具名动作身份数","采用的实测行","具名动作相同对照行","原始SHA","联合实测SHA","合成SHA"],rows)


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--root",type=Path,default=WORK)
    p.add_argument("--manifest",type=Path,nargs="+",default=[source_manifest(TMP/k) for k in ("ambuscade-turn","specialist-actions","parity-residual","warlord-pack-316-current","branch-personal-harm")])
    p.add_argument("--groups",nargs="+",default=["production","shelves","selective"])
    p.add_argument("--joint",choices=("published","local","none"),default="published")
    p.add_argument("--levels",type=int,nargs="+")
    a=p.parse_args()
    if not a.levels and a.joint!="published":p.error("full release needs the archived absolute on results")
    join(a.root,a.manifest,a.groups,None if a.joint=="none" else a.joint,a.levels)
