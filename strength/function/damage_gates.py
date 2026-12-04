"""Revalidate the normal-damage and simultaneous-duty witnesses against the current thirteen peers."""
from collections import Counter,defaultdict
from contextlib import closing
from functools import cache
import argparse
import gzip
import hashlib
import json
import math
import os
from pathlib import Path
import sqlite3
import sys
import tempfile
import time
from .core import *
from .gates import physical
from .store import FunctionStore,connection,unpack
from strength.storage import write_json

NORMAL="常态伤害";JOINT="同回合双重见证";DUAL="第二个独立岗位"
PASSIVE={"三人先攻","三人豁免","关键一人豁免"}
JOINT_GATE_FILE="function-damage-gates.sqlite3"
BASE_GATE_FILE="function-13-base-gates.sqlite3"
BASE_GATE_NOTE="function-13-base-gates.json"


def award(names):
    return 65. if {NORMAL,JOINT}<=names and names&PASSIVE else 60. if names-{JOINT} else 55.


def committed(root):
    root=Path(root);note=root/"function-damage-gates.json";db=root/JOINT_GATE_FILE
    if not note.is_file() or not db.is_file():return False
    info=json.loads(note.read_bytes())
    return bool(info.get("complete") and info.get('class_source') and info.get("damage_db_sha256")==sha(root/"damage.sqlite3") and
                info.get("function_current_sha256")==sha(root/"function-current.sqlite3") and
                info.get("gate_db_sha256")==sha(db) and info.get("public_scope_sha256")==sha(root/"public-scope.csv"))


def verified_qualification(root,*,rebind=False):
    """Validate the scored class basis even if named publication changed container metadata."""
    from .class_inputs import verify
    root=Path(root);note=root/'function-damage-gates.json';old=json.loads(note.read_bytes())
    if not old.get('complete') or not old.get('class_source'):raise ValueError('The current class qualifications have not been signed')
    if any(old[k]!=sha(root/name) for k,name in (('gate_db_sha256',JOINT_GATE_FILE),('function_current_sha256','function-current.sqlite3'),('public_scope_sha256','public-scope.csv'))):
        raise ValueError('A functional, qualification or scope input changed; the affected class qualifications need a new calculation')
    if old['class_source']!=verify(root,old['damage_edition']):raise ValueError('The signed unrounded class source or tier evidence changed')
    current=sha(root/'damage.sqlite3')
    def sync_envelope(previous):
        manifest=root/'function-manifest.json'
        if not manifest.is_file():return
        envelope=json.loads(manifest.read_bytes());entries=envelope.get('evidence_files',{})
        if note.name not in entries:return
        actual=sha(note)
        if entries[note.name]==actual:return
        if entries[note.name]!=previous:raise ValueError('The staged functional manifest changed during the qualification container rebind')
        entries[note.name]=actual;write_json(manifest,envelope)
    if old['damage_db_sha256']==current:
        if rebind and old.get('previous_container_receipt_sha256') and not (root/'release.json').exists():
            sync_envelope(old['previous_container_receipt_sha256'])
        return old
    old_sha=sha(note)
    updated={**old,'damage_db_sha256':current,'first_certified_container_sha256':old.get('first_certified_container_sha256',old['damage_db_sha256']),
             'previous_container_receipt_sha256':old_sha,
             'container_binding':'The full ordered class values, fixed-choice proofs and tier numerical payloads match the original class qualification exactly.'}
    if rebind:
        if (root/'release.json').exists():raise ValueError('A sealed previous release must remain immutable')
        sync_envelope(old.get('previous_container_receipt_sha256',old_sha))
        write_json(note,updated)
        sync_envelope(old_sha)
    return updated


@cache
def _checked_receipt(root, limited, signatures):
    # Distinct immutable inputs are checked once per process, including after an atomic replacement.
    from .base_gate_inputs import RECEIPT,PERSONAL,FIXED as FIXED_DATA
    table=BASE_GATE_FILE if limited else JOINT_GATE_FILE
    filename=BASE_GATE_NOTE if limited else "function-damage-gates.json"
    record=json.loads((root/filename).read_bytes())
    local={"function_current_sha256":"function-current.sqlite3","gate_db_sha256":table}
    external={"public_scope_sha256":"public-scope.csv"}
    if limited:
        external.update(base_input_receipt_sha256=RECEIPT,base_personal_sha256=PERSONAL,base_fixed_sha256=FIXED_DATA)
    else:external["damage_db_sha256"]="damage.sqlite3"
    absent=[n for n in external.values() if not (root/n).is_file()]
    if not limited and record.get('class_source'):
        absent.extend(n for n in ('damage-class-ready.json','damage-class-tiers.sqlite3') if not (root/n).is_file())
    if absent:
        # A hydrated, independently signed functional domain can serve its archived observations without other domains' databases.
        manifest=json.loads((root/"function-manifest.json").read_bytes())
        if manifest["evidence_files"].get(filename)!=sha(root/filename) or manifest["files"].get(table)!=record["gate_db_sha256"]:
            raise ValueError(("No signed partial-domain provenance for the missing qualification inputs",absent))
    present={**local,**{k:n for k,n in external.items() if n not in absent}}
    if not limited and not absent and record.get('class_source'):
        record=verified_qualification(root)
    if not record.get("complete") or any(sha(root/n)!=record[k] for k,n in present.items()):
        raise ValueError("The published qualification does not match its functional, damage or scope inputs")
    return {**{k:record[k] for k in ("damage_edition",*local,*external)},"gate_file":table}


def signed_receipt(root,identity=None,*,base_only=False):
    root=Path(root).resolve();manifest=root/"function-damage-gates.json"
    limited=base_only or not manifest.is_file()
    if limited:
        from .base_gate_inputs import RECEIPT,PERSONAL,FIXED as FIXED_DATA
        if identity not in CORE or not (root/BASE_GATE_NOTE).is_file():return None
        files=tuple(root/p for p in (BASE_GATE_NOTE,BASE_GATE_FILE,RECEIPT,PERSONAL,FIXED_DATA,"function-current.sqlite3","public-scope.csv"))
    else:files=(manifest,root/JOINT_GATE_FILE,root/"function-current.sqlite3",root/"damage.sqlite3",root/"public-scope.csv")
    if not limited:files=(*files,root/'damage-class-ready.json',root/'damage-class-tiers.sqlite3')
    missing=any(not p.is_file() for p in files)
    if missing:files=(*files,root/"function-manifest.json")
    if not limited:files=(*files,root/'damage.sqlite3-wal')
    stamps=tuple((x.st_ino,x.st_size,x.st_mtime_ns,x.st_ctime_ns) if x else None for x in (p.stat() if p.is_file() else None for p in files))
    return _checked_receipt(root,limited,stamps)


def check_readers(root,base_only=False):
    """Confirm that the normal level and tier readers actually select the newly signed edition."""
    from dpr.resource_matrix.model import LANES
    root=Path(root)
    with FunctionStore(root) as store,closing(connection(root/(BASE_GATE_FILE if base_only else JOINT_GATE_FILE))) as db:
        rows=db.execute("""SELECT * FROM level_predicate ORDER BY
            CASE WHEN old_N!=current_N OR old_joint!=current_joint THEN 0
            WHEN old_lane_gaps_pp!=current_lane_gaps_pp THEN 1 ELSE 2 END,who,lv LIMIT 3""").fetchall()
        if not rows:raise ValueError("No signed level qualification is available to read")
        for x in rows:
            key=x["who"];lv=x["lv"]
            flags={r["predicate"]:r for r in store.gates(key,lv,rules="current")}
            physical=flags[NORMAL]
            if physical["passed"]!=x["current_N"] or flags[JOINT]["passed"]!=x["current_joint"] or physical["per_lane"]!=dict(zip(LANES,json.loads(x["current_lane_gaps_pp"]),strict=True)):
                raise ValueError(("public level witness differs from the physical qualification",key,lv))
            for env in ("standard","setting"):
                t=tier(lv);cap=db.execute("SELECT cap_start_score FROM gate_tier WHERE who=? AND tier=? AND environment=?",(key,t,env)).fetchone()[0]
                served=store.tier_gate(key,t,env,rules="current")
                if served["cap_start_score"]!=cap or served["numeric_edition"]!=physical["evidence"][0]["damage_edition"]:
                    raise ValueError(("public tier witness differs from the physical qualification",key,t,env))


def guarded(root,baseline_only=False,base_only=False):
    path=ROOT/"tmp/strength-vectors/function-gate-locks";path.mkdir(parents=True,exist_ok=True)
    key=hashlib.sha256(str(Path(root).resolve()).encode()).hexdigest()[:20]
    with (path/key).open("a+b") as handle:
        if os.name=="nt":
            import msvcrt
            if not handle.tell():handle.write(b"0");handle.flush()
            while True:
                try:
                    handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1);break
                except OSError:time.sleep(2)
        else:
            import fcntl
            fcntl.flock(handle.fileno(),fcntl.LOCK_EX)
        if not baseline_only and not base_only and committed(root):
            verified_qualification(root)
            check_readers(root)
            print("current joint qualifications already certified");return
        if not baseline_only and not base_only and (Path(root)/'function-damage-gates.json').is_file():
            try:verified_qualification(root,rebind=True)
            except ValueError:pass
            else:
                from .seal import seal
                check_readers(root);seal(Path(root));print('same class qualifications after container metadata update');return
        run(root,baseline_only,base_only)
        if not baseline_only:check_readers(root,base_only)
        if not baseline_only and not base_only:
            from .seal import seal
            seal(Path(root))


def provisions(root):
    candidates=(PUB/"official-func-qualification-generation.csv.gz",root/"function-official-level-witnesses.csv.gz",ROOT/"tmp/strength-vectors/function-root-lineage/official-totals-qualification-inputs.csv.gz",
                ROOT/"tmp/published-coverage/parity/personal-score-preview/official-totals-qualification-inputs.csv.gz")
    for file in candidates:
        if file.is_file() and sha(file)=="1e8aba54974d31681e2950af632bfd2b549403e476b0c70552b06e89eade6c3b":break
    else:
        raise FileNotFoundError("signed published official per-level upper qualifications")
    parse=lambda z:set(x.strip() for x in z.split("/") if x.strip())
    return {(r["身份"],int(r["等级"])):(parse(r["复测前具名见证"]),parse(r["已验证见证"])) for r in rows(file)},file


def paid(cls):return cls+PAID if cls in ("Fighter","Bard","Ranger","Rogue") else cls


def base_equivalence():
    group={}
    fields=[n+s+"pp" for n in (*MODULES,"伤害") for s in ("混合","诗人")]
    for r in rows(PREVIEW/"score-level-net.csv.gz"):
        env="setting" if r["环境"]=="设定加权" else "standard"
        group[r["身份"],int(r["等级"]),env]=tuple(float(r[f]) for f in fields)
    return group


def region_rows(root,lv,en):
    from .regional import endpoints,FILE
    if (root/FILE).is_file():return endpoints(root,lv,en,0)[0]
    import zipfile
    with zipfile.ZipFile(PUB/"parity-peer-endpoints.zip") as z:
        raw=json.loads(gzip.decompress(z.read(f"local/{en}/level-{lv}.json.gz")))
    return {(k,i,s):v for k,i,s,v in raw["day"]}


def run(root,baseline_only=False,base_only=False):
    began=time.perf_counter()
    from dpr.resource_matrix.model import CN,LANES
    for p in (NOTES/"overall-score-trial",NOTES/"official-subclass-trial",NOTES/"base-class-trial"):
        if str(p) not in sys.path:sys.path.insert(0,str(p))
    from missions import ref_damage
    from strength.damage.store import parse_name,identity_id,get_meta,digest
    from strength.damage.score import Reader
    root=Path(root);prior=physical();evidence,source=provisions(root)
    current=json.loads((root/"function-current-verification.json").read_bytes())
    if not current["complete"] or len(current.get("printed_programs",{}))!=4 or sha(root/current["database"])!=current["sha256"]:raise ValueError("current functional worlds, including printed specialisations, have not been signed")
    if not (baseline_only or base_only) and not current.get('steel_program'):raise ValueError('The current EFA Steel Defender and its independent qualifications are awaiting publication')
    public={r["identity"] for r in rows(root/"public-scope.csv") if r["status"]=="included"}
    eq={} if base_only else base_equivalence();current_eq={};rows_by={};area_cache={};function_labels={};new_values=dict(prior)
    active=set();tier_changes=[];witness_changes=[];level_changes=[];mismatches=[];level_records=[]
    baseline_hash=hashlib.sha256();checks=Counter();source_digest=None
    revision=digest(("strength-damage/v1","v2.41.4",{"resources":[],"scenes":[]}))
    base_evidence={};class_source=None
    if base_only:
        from .base_gate_inputs import read
        native,base_evidence=read(root,revision)
        new_values.update(native)
    with FunctionStore(root) as s:
        who={k:r for k,r in s.names.items() if r["public"] and (not base_only or k in CORE)}
        active={k for k in who if parse_name(k)[0] in public}
        if base_only and (active!=set(CORE) or any(r["cap"]!=20 or not r["official"] for r in who.values())):
            raise ValueError("The common ordinary actors differ from the published thirteen-class scope")
        if not baseline_only and not base_only:
            from .class_inputs import verify as verify_classes
            from strength.damage.reference import physical_edition
            class_source=verify_classes(root,revision)
            with Reader(root) as d:
                if physical_edition(d.db)!=revision:raise ValueError(("the current class and comparator DPR has not been certified",revision))
                source_digest=sha(root/"damage.sqlite3")
                for k in sorted(active|set(CORE)):
                    natural,shelf=parse_name(k);pk=identity_id(d.db,natural,shelf)
                    for lv in range(1,who[k]["cap"]+1):
                        cells=d.overlay.person(pk,lv) if d.overlay else {r["lane"]:dict(r) for r in d.db.execute("SELECT c.lane,p.* FROM cell c JOIN personal p ON p.cell=c.id WHERE c.who=? AND c.level=?",(pk,lv))}
                        if set(cells)!=set(LANES):raise ValueError(("missing native damage candidate/peer",k,lv))
                        for lane,q in cells.items():
                            z=float(q["n"])/100
                            if not 0<=z<=1+1e-10:raise ValueError((k,lv,lane,z))
                            new_values[k,lv,CN[lane]]=z
                    d.overlay.cache.clear() if d.overlay else None
                @cache
                def damage_score(k,lv,env,team):
                    identity,shelf=parse_name(k)
                    values=d.score_terms(identity,lv,env,team,shelf,calibrated=False)
                    return math.fsum(q["raw_seat_pp"]*q["default_weight"] for q in values)
                for k in active:
                    cls=who[k]["class_name"]
                    if who[k]["official"] or cls not in CORE:continue
                    for t in range(1,tier(who[k]["cap"])+1):
                        ls=[lv for lv in range(1,who[k]["cap"]+1) if tier(lv)==t]
                        parent=paid(cls) if (paid(cls),ls[0],"standard") in eq else cls
                        for env in ("standard","setting"):
                            same=True
                            for lv in ls:
                                if (k,lv,env) not in eq or (parent,lv,"standard") not in eq:same=False;break
                                if s.shared_current_budget(k,lv):
                                    for j in range(2):
                                        raw=s._raw(1,k,lv,"standard",j,2);other=s._raw(1,parent,lv,"standard",j,2)
                                        for mod in MODULES:
                                            a=math.fsum(x["default_weight"]*x["raw_seat_pp"] for x in raw.values() if x["module"]==mod)
                                            b=math.fsum(x["default_weight"]*x["raw_seat_pp"] for x in other.values() if x["module"]==mod)
                                            if abs(a-b)>=1e-10:same=False;break
                                        if not same:break
                                elif max(abs(a-b) for a,b in zip(eq[k,lv,env][:-2],eq[parent,lv,"standard"][:-2],strict=True))>=1e-10:same=False
                                if not same:break
                                if any(abs(damage_score(k,lv,env,team)-damage_score(parent,lv,"standard",team))>=1e-10 for team in ("mixed","bard")):
                                    same=False;break
                            current_eq[k,t,env]=same
        classes={k:r["class_name"] for k,r in who.items()}
        for lv in range(1,21):
            bt=tier(lv);db=s.shards[bt];aid=s._auditor_names
            exams={k:unpack(x) for actor,x in db.execute("SELECT actor,joint FROM controlled WHERE cohort=0 AND lv=? AND mode=0",(lv,)) if (k:=aid[actor]) in (*CORE,REF,FIXED)}
            predicates=defaultdict(dict)
            reference_days=not base_only or any(s._region(k,lv)[1]>0 for k in CORE)
            for r in db.execute("SELECT * FROM gate WHERE lv=?",(lv,)) if reference_days else ():
                en=next(k for k,i in s.envs.items() if i==r["env"])
                predicates[r["cohort"],aid[r["actor"]],en][r["predicate"]]=(r["direct"],r["bridge"],r["threshold"],r["secondary_threshold"],r["prereq"],r["passed"])
            campaigns={r[0] for r in s.meta.execute("SELECT id FROM scenario WHERE tier=? AND tags LIKE '%双岗%'",(bt,))}
            # Only these three actual days enter the double-duty certificate.
            cond=",".join("?" for _ in campaigns)
            daily={(r["cohort"],aid[r["actor"]],r["env"],r["di"],r["team"],r["rep"]):(r["margin"],r["primary_rate"],r["secondary_rate"],r["both_rate"])
                   for r in db.execute(f"SELECT cohort,actor,env,di,team,rep,margin,primary_rate,secondary_rate,both_rate FROM day WHERE lv=? AND mode=0 AND di IN ({cond})",(lv,*campaigns))} if reference_days else {}
            keep=lambda k:lv<=who[k]["cap"]
            def peer_set(k):
                return [z for z in CORE if z!=classes[k]]
            def nd(data,k):
                result=[]
                for lane in LANES:
                    n=CN[lane];peers=peer_set(k)
                    second=sorted((data[z,lv,n] for z in peers),reverse=True)[1]
                    result.append(100*(data[k,lv,n]-max(second,ref_damage(lv,lane),data["Bard",lv,n])))
                return sorted(result,reverse=True)[1],result
            def second(k,en,co):
                ix=s.envs[en]
                if en!="standard" and (lv,en) not in area_cache:area_cache[lv,en]=region_rows(root,lv,en)
                def reference(z,i,sh):
                    if en!="standard":return area_cache[lv,en][z,i,sh]
                    return sum(daily[0,z,s.envs["standard"],i,sh,j][0] for j in (0,1))/2
                successes=[]
                for i in campaigns:
                    shells=[]
                    for sh in (0,1):
                        own=[daily[co,k,ix,i,sh,j] for j in (0,1)];ref=[daily[co,REF,ix,i,sh,j] for j in (0,1)]
                        net=sum(a[0] for a in own)/2
                        cover=min(50*sum(a[g]-b[g] for a,b in zip(own,ref)) for g in (1,2,3))
                        runner=sorted((reference(z,i,sh) for z in peer_set(k)),reverse=True)[1]
                        shells.append(net-runner if net>=25 and cover>1e-8 else 0.)
                    successes.append(min(shells))
                return sum(v>=10 for v in successes)>=2
            for k in sorted(who):
                if not keep(k):continue
                co=s._cohort(k,lv);class_name=classes[k]
                old_floor,old_lanes=nd(prior,k);new_floor,new_lanes=nd(new_values,k)
                tol=1e-10 if co==0 else 0.
                before_n=old_floor>=10-tol;after_n=new_floor>=10-tol
                # Inspect the actual joint case values only when damage could
                # support a joint witness in at least one edition.
                own_joint=None
                if before_n or after_n:
                    r=db.execute("SELECT joint FROM controlled WHERE cohort=? AND actor=? AND lv=? AND mode=0",(co,who[k]["id"],lv)).fetchone()
                    if r is None and co==3:r=db.execute("SELECT joint FROM controlled WHERE cohort=1 AND actor=? AND lv=? AND mode=0",(who[k]["id"],lv)).fetchone()
                    if r is None:raise ValueError(("missing funded simultaneous-role case",k,lv,co))
                    own_joint=unpack(r[0])
                    if s.current:
                        revised=s.current.execute("SELECT joint FROM additional WHERE who=? AND lv=?",(k,lv)).fetchone()
                        if revised:own_joint=unpack(revised[0])
                series=[[],[]]
                if own_joint:
                    for i,item in enumerate(own_joint):
                        if not isinstance(item,list):continue
                        margins=[]
                        for j,val in enumerate(item):
                            runner=sorted((exams[z][i][j] for z in peer_set(k)),reverse=True)[1]
                            margins.append(100*(val-max(runner,exams[REF][i][j],exams[FIXED][i][j])))
                        series[i//3%2].append(min(margins))
                joint_physical=min(max(series[0]),max(series[1]),sorted(series[0]+series[1])[-2]) if all(series) else None
                if co==0:
                    older,actual=evidence[k,lv]
                    before_j=before_n and JOINT in older
                    refreshed=s.current.execute('SELECT record FROM gate_level WHERE who=? AND lv=? AND predicate=?',(k,lv,JOINT)).fetchone() if s.current else None
                    if refreshed:before_j=before_n and json.loads(refreshed[0])['passed']
                    after_j=after_n and (JOINT in older if before_n else joint_physical is not None and joint_physical>=10)
                    if refreshed and before_n:after_j=after_n and before_j
                else:
                    before_j=before_n and joint_physical is not None and joint_physical>=10
                    after_j=after_n and joint_physical is not None and joint_physical>=10
                rows_by[k,lv]=(before_n,before_j,after_n,after_j)
                if k in active:level_records.append((k,lv,old_floor,new_floor,joint_physical,int(before_n),int(after_n),int(before_j),int(after_j),
                                                       packed(old_lanes),packed(new_lanes)))
                if k in active and (before_n,before_j)!=(after_n,after_j):
                    level_changes.append({"identity":k,"level":lv,"before_N_margin":old_floor,"after_N_margin":new_floor,
                                          "joint_geometry_margin":joint_physical,"before_flags":[before_n,before_j],"after_flags":[after_n,after_j],
                                          "before_lane_pp":old_lanes,"after_lane_pp":new_lanes})
                if k in active:checks["candidate_levels"]+=1;checks["lane_comparisons"]+=6
                for env in ("standard","setting"):
                    local,p=s._region(k,lv);p=p if env=="setting" else 0.
                    if co==0 and not p:
                        old,passed=evidence[k,lv]
                        non=set(passed)-{NORMAL,JOINT}
                        if DUAL in old:non.add(DUAL)
                        current_flags=s.current.execute('SELECT predicate,record FROM gate_level WHERE who=? AND lv=?',(k,lv)).fetchall() if s.current else []
                        if current_flags:non={label for label,value in current_flags if label not in (NORMAL,JOINT) and json.loads(value)['passed']}
                    elif s.current and (r:=s.current.execute("SELECT record FROM gate_level WHERE who=? AND lv=?",(k,lv)).fetchall()):
                        non={v["predicate"] for rec, in r if (v:=json.loads(rec))["passed"]}-{JOINT,NORMAL}
                    else:
                        direct=predicates[1,k,"standard"];local_proof=predicates[1,k,local] if p else direct
                        def restore(geo):
                            from .gates import functional
                            return {r["predicate"]:(r["direct"],r["bridge"],r["threshold"],r["secondary_threshold"],r["prereq"],r["passed"])
                                    for r in functional(s,k,lv,geo,0) if r["predicate"] not in (NORMAL,JOINT,DUAL)}
                        if not direct:
                            direct=predicates[1,k,"standard"]=restore("standard")
                        if p and not local_proof:
                            local_proof=predicates[1,k,local]=restore(local)
                        if not p:local_proof=direct
                        if not direct or not local_proof:raise ValueError(("missing actual local/standard high-duty evidence",k,lv,env,local))
                        non=set()
                        for label,a in direct.items():
                            b=local_proof[label]
                            if not p and a[5] or p and a[4] and b[4] and (
                                    (1-p)*a[0]+p*b[0]+1e-9>=a[2] or a[5] and b[5] and (1-p)*a[1]+p*b[1]+1e-9>=a[3]):non.add(label)
                        if second(k,"standard",co) and (not p or second(k,local,co if co else 1)):non.add(DUAL)
                    function_labels[k,lv,env]=non
            checks["checked_levels"]+=1
        @cache
        def votes(k,t,env,which):
            levels=[l for l in range(1,who[k]["cap"]+1) if tier(l)==t]
            names=Counter()
            for l in levels:
                ps=set(function_labels[k,l,env]);flags=rows_by[k,l][2*which:2*which+2]
                if flags[0]:ps.add(NORMAL)
                if flags[1]:ps.add(JOINT)
                names.update(ps)
            return {n for n,m in names.items() if m>len(levels)/2},dict(sorted(names.items()))
        def inherited(k,t,env,which):
            cls=classes[k]
            if who[k]["official"] or cls not in CORE:return None
            if which and (k,t,env) in current_eq:return cls if current_eq[k,t,env] else None
            ls=[l for l in range(1,who[k]["cap"]+1) if tier(l)==t];parent=paid(cls)
            if (parent,ls[0],"standard") not in eq:parent=cls
            if any((k,l,env) not in eq or (parent,l,"standard") not in eq for l in ls):return None
            for l in ls:
                before=eq[k,l,env];base=eq[parent,l,"standard"]
                if s.shared_current_budget(k,l):
                    if any(abs(x-y)>=1e-10 for x,y in zip(before[-2:],base[-2:],strict=True)):return None
                    for sh in (0,1):
                        a=s._raw(1,k,l,"standard",sh,2);b=s._raw(1,parent,l,"standard",sh,2)
                        for mod in MODULES:
                            am=math.fsum(x["default_weight"]*x["raw_seat_pp"] for x in a.values() if x["module"]==mod)
                            bm=math.fsum(x["default_weight"]*x["raw_seat_pp"] for x in b.values() if x["module"]==mod)
                            if abs(am-bm)>=1e-10:return None
                elif any(abs(x-y)>=1e-10 for x,y in zip(before,base,strict=True)):return None
            if which and any(rows_by[k,l][2:]!=rows_by[cls,l][2:] for l in ls):return None
            return cls
        records=[]
        for k in sorted(who):
            for t in range(1,tier(who[k]["cap"])+1):
                for env in ("standard","setting"):
                    prev=s.functional_tier_gate(k,t,env)["cap_start_score"]
                    b0,c0=votes(k,t,env,0);b1,c1=votes(k,t,env,1)
                    p0=inherited(k,t,env,0);p1=inherited(k,t,env,1)
                    if p0:b0,c0=votes(p0,t,"standard",0)
                    if p1:b1,c1=votes(p1,t,"standard",1)
                    reconstructed=award(b0);reassigned=award(b1)
                    baseline_hash.update(packed([k,t,env,prev,reconstructed,sorted(b0)]).encode())
                    if prev!=reconstructed:mismatches.append((k,t,env,prev,reconstructed,sorted(b0),p0))
                    if k not in active:continue
                    checks["tier_environments"]+=1
                    witness={"before":sorted(b0),"after":sorted(b1),"before_votes":c0,"after_votes":c1,
                             "threshold_pp":10,"before_inherited_parent":p0,"after_inherited_parent":p1,
                             "formula":"each actual level tests the second strongest unassisted N gap; majority of all actual levels; joint and passive gates stay separate"}
                    records.append((k,t,env,reassigned,packed(witness)))
                    if b1!=b0:witness_changes.append((k,t,env,sorted(b0),sorted(b1)))
                    if reassigned!=prev:tier_changes.append((k,t,env,prev,reassigned))
    if base_only:
        from .base_gate_inputs import RECEIPT
        if sha(root/RECEIPT)!=base_evidence["base_input_receipt_sha256"]:raise ValueError("The ordinary damage input receipt changed before commit")
    if class_source:
        if verify_classes(root,revision)!=class_source:raise ValueError('The certified set of class values or their tier proofs changed during qualification')
        source_digest=sha(root/'damage.sqlite3')
    if not baseline_only and sha(root/current["database"])!=current["sha256"]:
        raise ValueError("physical or functional input changed before qualification commit")
    top={"complete":not mismatches,"edition_comparison":"historical N against the signed current function edition" if baseline_only else "joint current function and current actual N",
         "damage_edition":None if baseline_only else revision,"damage_db_sha256":source_digest,"function_current_sha256":current["sha256"],
         "public_scope_sha256":sha(root/"public-scope.csv"),"function_verification_sha256":sha(root/"function-current-verification.json"),
         "legacy_physical_sha256":sha(PREVIEW/"damage-levels.csv.gz"),"legacy_official_witness_sha256":sha(source),
         "original_environment_comparisons":sum(2*tier(x["cap"]) for x in who.values()),"old_to_old_sha256":baseline_hash.hexdigest(),
         "old_to_old_errors":len(mismatches),"examples":mismatches[:18],"subjects":len(active),"levels":checks["candidate_levels"],"elapsed_seconds":time.perf_counter()-began,
         "tier_environments":checks["tier_environments"],"bounds_checked":dict(checks),"changed_caps":tier_changes,
         "changed_tier_witnesses":witness_changes,"changed_level_witnesses":level_changes}
    if base_only:
        top.update(**base_evidence,comparison_scope="thirteen ordinary base classes",competitors=list(CORE),
                   references=[REF,FIXED],joint_formula_shared_with=JOINT_GATE_FILE)
        if (top["subjects"],top["levels"],top["tier_environments"],checks["lane_comparisons"])!=(13,260,104,1560):
            raise ValueError("The common reference qualification is incomplete")
    elif class_source:top['class_source']=class_source
    if baseline_only or mismatches:
        pending="function-13-base-gates-pending.json" if base_only else "function-damage-gates-pending.json"
        write_json(root/("function-damage-gates-migration.json" if baseline_only else pending),top)
        if mismatches:raise ValueError(("old numerical caps do not reproduce",len(mismatches),mismatches[:3]))
        print("historical controls",top["original_environment_comparisons"],"scope",top["tier_environments"]);return
    published=BASE_GATE_FILE if base_only else JOINT_GATE_FILE
    with tempfile.NamedTemporaryFile(dir=root,delete=False) as f:tmp=Path(f.name)
    try:
        with closing(sqlite3.connect(tmp)) as result:
            result.execute("CREATE TABLE gate_tier(who TEXT,tier INTEGER,environment TEXT,cap_start_score REAL,record TEXT,PRIMARY KEY(who,tier,environment)) WITHOUT ROWID")
            result.execute("""CREATE TABLE level_predicate(who TEXT,lv INTEGER,old_second_gap_pp REAL,current_second_gap_pp REAL,
                           joint_without_N_pp REAL,old_N INTEGER,current_N INTEGER,old_joint INTEGER,current_joint INTEGER,
                           old_lane_gaps_pp TEXT,current_lane_gaps_pp TEXT,PRIMARY KEY(who,lv)) WITHOUT ROWID""")
            result.executemany("INSERT INTO gate_tier VALUES (?,?,?,?,?)",records)
            result.executemany("INSERT INTO level_predicate VALUES (?,?,?,?,?,?,?,?,?,?,?)",level_records);result.commit()
        if not base_only and (root/BASE_GATE_NOTE).is_file():
            proof=signed_receipt(root,CORE[0],base_only=True)
            with closing(connection(tmp)) as whole,closing(connection(root/BASE_GATE_FILE)) as early:
                for table,order,count in (("gate_tier","who,tier,environment",104),("level_predicate","who,lv",260)):
                    query=f"SELECT * FROM {table} WHERE who IN ({','.join('?' for _ in CORE)}) ORDER BY {order}"
                    a,b=whole.execute(query,CORE).fetchall(),early.execute(query,CORE).fetchall()
                    def value(record):
                        cells=tuple(record)
                        return (*cells[:-1],json.loads(cells[-1])) if table=="gate_tier" else cells
                    if len(a)!=count or list(map(value,a))!=list(map(value,b)):
                        raise ValueError(("published ordinary thirteen differ from the complete run",table))
            top["early_base_crosscheck"]={"gate_db_sha256":proof["gate_db_sha256"],"level_rows":260,"tier_rows":104,"changed":0}
        os.replace(tmp,root/published)
    finally:tmp.unlink(missing_ok=True)
    top["gate_db_sha256"]=sha(root/published);write_json(root/(BASE_GATE_NOTE if base_only else "function-damage-gates.json"),top)
    print("joint cap confirmations",checks,"changed",len(tier_changes))


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("folder",type=Path);m=p.add_mutually_exclusive_group()
    m.add_argument("--baseline-test",action="store_true");m.add_argument("--base-only",action="store_true")
    args=p.parse_args();guarded(args.folder,args.baseline_test,args.base_only)
