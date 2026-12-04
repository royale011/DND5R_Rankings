"""Run fixed expansion sheets through the official six-lane core and publish only complete cells."""
import argparse
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor,as_completed
import gzip
import hashlib
import json
import math
from pathlib import Path
import sqlite3
import sys
import time
import zlib
import inspect
from extension_damage_sources import HERE,ROOT,subjects,cohort,shelves,book_key,book_cases
from extension_damage_kernel import Cache,Stream,WORK,program
from extension_damage_engine import character_context,portfolios,scopes
from official_damage_atomic import replace as commit
from official_damage_export import save
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES,CN,tier,TIER_LEVELS,targets
from dpr.resource_matrix.scoring import VIEWS,grade
from dpr.resource_matrix.subclasses.measure import lane_keys

RUNTIME=None
SCOPE_ID="extension-damage-v1"
def packed(obj):return json.dumps(obj,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False)
def ident(value):return hashlib.sha256(value.encode()).hexdigest()
def code_stamp():
    paths=[p for p in sorted(HERE.glob("extension_damage*.py")) if not any(x in p.stem for x in ("publish","check","audit","bench","inventory","report"))]
    paths += [HERE/(n+".py") for n in ("parity_profiles","characters","character_spells","physiology","casting_book","library","books","source_actions_chassis","source_actions_first","source_actions_delta","source_actions_delta2","source_actions_delta3","body_pools","spell_growth")]
    paths += [p for p in (HERE/"apothecary_formulas.py",) if p.exists()]
    paths += [HERE/"warlord_pack.py",HERE/"warlord_pack_cards.py",HERE/"warlord-pack-assets.json"]
    return hashlib.sha256(b"\0".join(p.read_bytes() for p in paths)).hexdigest()
def revision():return WORK/("rows-"+code_stamp()[:16])


def run(job):
    from tempfile import NamedTemporaryFile
    global RUNTIME
    cls,lv,allowed,input_tag=job
    if RUNTIME is None:
        path,physics=program();RUNTIME=(Stream(path),physics)
    runner,physics=RUNTIME
    folder=WORK/("rows-"+input_tag[:16]);folder.mkdir(exist_ok=True,parents=True)
    subsets=sorted(((k,s) for k,s in subjects().items() if s.cls==cls and lv<=s.limit and (not allowed or k in allowed)),
                   key=lambda pair:(not pair[1].base,pair[0]))
    tid=ident(cls)[:12]+"-"+str(lv)+("-"+ident(packed(sorted(allowed)))[:12] if allowed else "")
    output=folder/(tid+".json.gz")
    if output.is_file():return cls,lv,"先前已齐",0,0
    if not subsets:return cls,lv,"封顶",0,0
    from extension_damage_engine import alternatives,source_solver
    context=ident("".join(inspect.getsource(fn) for fn in (character_context,alternatives,source_solver)))
    cache=WORK/("decisions-"+context[:16]);cache.mkdir(exist_ok=True)
    cells=sqlite3.connect(cache/(ident(cls)[:12]+"-"+str(lv)+".sqlite3"),timeout=120)
    cells.execute("CREATE TABLE IF NOT EXISTS result(k BLOB PRIMARY KEY,v BLOB NOT NULL) WITHOUT ROWID")
    canonical=ROOT/"tmp/published-coverage/dpr-jobs/dice-0cd4cb57a7bde991"
    numeric=Cache(WORK/("dice-"+physics[:16])/(ident(cls)[:12]+"-"+str(lv)+".sqlite3"),
                  [canonical/f"{c}-{lv}.sqlite3" for c in ("Fighter","Ranger","Rogue","Monk","Wizard","Sorcerer","Bard","Cleric","Warlock")],runner)
    records=[];fixed={};reused=fresh=total_cards=0;began=time.perf_counter()
    try:
        for key,subject in subsets:
            subject_output=folder/(ident(key)[:16]+"-"+str(lv)+"-subject.json.gz")
            if subject_output.is_file():continue
            records=[];receipts={}
            for related in book_cases(subject):
                name=book_key(key,related);sheets=cohort(key,lv,related)
                for weight,s in sheets:
                    ps=portfolios(s);conditions=scopes(s);keys=lane_keys(ps,conditions)
                    from extension_damage_conditions import theories
                    from warlord_pack import score_array
                    scores=score_array(s.person.presence,s.lv,s.person.source_feat) if hasattr(s.person,"pack_data") else getattr(s.person,"dpr_scores",())
                    receipts[str(related)+"|"+s.label]=dict(prepared=sorted(s.known),slots=s.slot_counts,formulas=s.formulas,career=s.career,
                        theories=theories(s.lv,s.person.mode) if s.cls=="Apothecary" else (),
                        weapons={str(near):w for near,w in s.printed_weapons.items()},source=s.source_digest,
                        packFeat=getattr(s.person,"source_feat",""),scores=scores)
                    # The target and random stream are common within this
                    # class-level namespace. A changed opportunity invalidates AoE.
                    raw={};missing=[];codes={}
                    for lane in LANES:
                        relevant=ps[lane]+(ps[lane.replace("aoe","burst")] if lane.endswith("aoe") else [])
                        from extension_damage_compat import flags,licensed
                        active=frozenset(k for r in relevant for k in flags(r.turns));versions=licensed(physics,active) if active else ("official-0cd4cb57a7bde991",)
                        hashes=[ident(packed([SCOPE_ID,version,context,cls,lv,lane,targets()[lv,lane],engine.SEED,repr(keys[lane])])) for version in versions]
                        h=hashes[0]
                        codes[lane]=h
                        if h in fixed:raw[lane]=fixed[h];reused+=1;continue
                        entry=None
                        for k in hashes:
                            entry=cells.execute("SELECT v FROM result WHERE k=?",(bytes.fromhex(k),)).fetchone()
                            if entry:break
                        if entry:raw[lane]=json.loads(zlib.decompress(entry[0]));reused+=1
                        else:missing.append(lane)
                    if missing:
                        with character_context(s):
                            _,_,current=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ps,lanes=missing,
                                                      party=True,simulation=numeric,deployments=conditions)
                        with cells:
                            for l,v in current.items():
                                blob=zlib.compress(packed(v).encode(),3)
                                cells.execute("INSERT OR IGNORE INTO result VALUES (?,?)",(bytes.fromhex(codes[l]),blob))
                                raw[l]=v;fresh+=1
                    for l in LANES:
                        fixed[codes[l]]=raw[l]
                        records.append((key,int(related),s.label,weight,l,codes[l],s.source_digest))
            actual={r[5]:fixed[r[5]] for r in records}
            with NamedTemporaryFile(dir=folder,delete=False) as fp:
                with gzip.GzipFile(fileobj=fp,mode="wb",filename="",mtime=0,compresslevel=3) as z:
                    z.write(packed(dict(cls=cls,level=lv,identity=key,revision=input_tag,physics=physics,records=records,values=actual,
                                        choices=receipts)).encode())
                tmp=Path(fp.name)
            commit(tmp,subject_output);total_cards+=len(records)
            if len(fixed)>512:fixed.clear()
    finally:cells.close();numeric.close()
    return cls,lv,total_cards,fresh,round(time.perf_counter()-began,1)


def main():
    a=argparse.ArgumentParser();a.add_argument("--classes",nargs="+");a.add_argument("--ids",nargs="+")
    a.add_argument("--levels",type=int,nargs="+",default=list(range(1,21)));a.add_argument("--workers",type=int,default=4)
    a.add_argument("--export",action="store_true");a.add_argument("--export-ready",action="store_true");v=a.parse_args()
    if v.export or v.export_ready:
        from extension_damage_publish import publish
        publish(partial=v.export_ready);return
    data=subjects();classes=v.classes or sorted({data[k].cls for k in v.ids} if v.ids else {s.cls for s in data.values()})
    tag=code_stamp();jobs=[(c,i,v.ids or (),tag) for i in v.levels for c in classes if any(s.cls==c and s.limit>=i for s in data.values())]
    print("当前源",tag,len(jobs),"个职业等级",flush=True)
    failures=[]
    if v.workers==1:
        for task in jobs:
            try:print(run(task),flush=True)
            except Exception as exc:
                import traceback
                failures.append(task[:2]);print("待修复",task[:2],repr(exc),flush=True);traceback.print_exc()
    else:
        with ProcessPoolExecutor(v.workers) as pool:
            jobs={pool.submit(run,t):t[:2] for t in jobs}
            for f in as_completed(jobs):
                try:print(f.result(),flush=True)
                except Exception as exc:
                    import traceback
                    failures.append(jobs[f]);print("待修复",jobs[f],repr(exc),flush=True);traceback.print_exc()
    if failures:raise SystemExit(f"未完成的职业等级：{failures}")
if __name__=="__main__":main()
