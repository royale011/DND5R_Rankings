"""Portable scoring operands. The published reader needs only this JSON and numeric SQLite tables."""
from collections import Counter,defaultdict
from functools import lru_cache
from math import isclose
from pathlib import Path
import ast
import hashlib
import json
import os
from .store import ROOT,HERE,CN,LANES,connection,file_sha,get_meta,set_meta,read_rows,digest

VERSION="damage-seat-reference/1"
SPEND={"持续":1/3,"爆发":2/3,"范围":1/2}

def physical_edition(db):
    return get_meta(db,"authoritative_dpr_edition") or get_meta(db,"authoritative_class_edition")


@lru_cache(maxsize=32)
def _view_sha(path,size,modified):return file_sha(path)


def published_edition(directory,scope="classes"):
    """Return the certified version for class scoring or for class plus manuscript scoring."""
    from contextlib import closing
    if scope not in ("classes","all"):raise ValueError(scope)
    root=Path(directory);by_class=scope=="classes"
    manifest=root/("damage-class-ready.json" if by_class else "damage-manifest.json")
    if not manifest.is_file():return None
    doc=json.loads(manifest.read_bytes())
    if not doc.get("complete"):return None
    view=doc.get("tier_views",{});name="damage-class-tiers.sqlite3" if by_class else "damage-tiers.sqlite3"
    path=root/name
    if not doc.get("all_fixed_numerically_cross_checked") or view.get("file")!=name or not path.is_file():
        raise ValueError(("signed DPR phase missing its verified numerical tier view",scope))
    stat=path.stat()
    if _view_sha(path.resolve(),stat.st_size,stat.st_mtime_ns)!=view.get("sha256"):raise ValueError(("DPR tier view checksum",scope))
    with closing(connection(root/"damage.sqlite3")) as db:
        actual=physical_edition(db) if by_class else get_meta(db,"authoritative_dpr_edition")
    if not actual or actual!=doc.get("edition"):raise ValueError(("DPR phase version and physical version differ",scope,actual,doc.get("edition")))
    return actual

def seat(x,b,h):
    x,b,h=(min(1.,max(0.,v)) for v in (x,b,h))
    q=100*(x-b);alternative=100*(max(x,b)-b);held=100*(max(x,h)-max(b,h))
    return (q+alternative)/2,(q+held)/2

def replace_damage(level,lane,target):
    if lane.endswith("aoe"):return 0.
    hp=target["hp"];prof=2+(level-1)//4
    hit=min(.95,max(.05,(21+prof+2-target["ac"])/20))
    freq=Counter({0:1-hit})
    for a in range(1,7):
        freq[a+2]+=(hit-.05)/6
        for b in range(1,7):freq[a+b+2]+=.05/36
    rounds=3 if lane.endswith("sustained") else 1
    state={0:1.}
    for _ in range(rounds):
        nxt=defaultdict(float)
        for x,p in state.items():
            for y,q in freq.items():nxt[min(hp,x+y)]+=p*q
        state=nxt
    return sum(hp_lost*p for hp_lost,p in state.items())/(rounds*hp)

def make(output,targets_file=None,*,require_comparison=True):
    output=Path(output);doc=ROOT/"docs/work-notes/tier-adventure-days/field-trial/reference.py"
    node=next(x for x in ast.parse(doc.read_text("utf8")).body if isinstance(x,ast.Assign) and any(isinstance(t,ast.Name) and t.id=="LANES" for t in x.targets))
    windows=ast.literal_eval(node.value)
    if [len(w) for w in windows]!=[8]*4:raise ValueError("four tiers each require eight named windows")
    if targets_file:
        file=Path(targets_file);target_doc=json.loads(file.read_text("utf8"))
        panel={(int(l),k):v for l,row in target_doc.items() for k,v in row.items()}
        target_receipt=file_sha(file)
    else:
        from dpr.resource_matrix.model import targets
        panel=targets();target_receipt=digest(sorted((l,k,target) for (l,k),target in panel.items()))
    values=[]
    for lv in range(1,21):
        for lane in LANES:
            t=panel[lv,lane];z=replace_damage(lv,lane,t)
            values.append(dict(level=lv,lane=lane,reference_fraction=z,reference_hp_pct=100*z,target_hp=t["hp"],
                               targets=t["count"],ac=t["ac"],target_cr=t["cr"],rounds=3 if lane.endswith("sustained") else 1))
    receipt={"version":VERSION,"units":{"reference_fraction":"fraction of target HP per round","reference_hp_pct":"HP percentage points per round",
             "raw_seat_pp":"same-role seat gain, percentage points","default_weight":"fraction of complete overall score"},
             "operator":{"name":"paired replacement and occupied seat","weight":[.5,.5],"mixed":["100*(subject-ref)","100*(max(subject,ref)-ref)"],
                         "bard":["100*(subject-ref)","100*(max(subject,bard)-max(ref,bard))"],"bounds":[0,1]},
             "resource_views":{lane:{"ordinary":1-SPEND[k[-2:]],"own":SPEND[k[-2:]],"combined_overall_weight":.05/6} for k,lane in CN.items()},
             "windows":[{"tier":i+1,"ordinal":j,"lane":CN[name],"name":site,"view":"own" if paid else "N","overall_weight":.05/8}
                        for i,group in enumerate(windows) for j,(name,paid,site) in enumerate(group)],
             "reference":values,"provenance":{"targets":target_receipt,"published_window_spec":file_sha(doc)}}
    if require_comparison:
        from collections import Counter,defaultdict
        from dpr.resource_matrix.model import targets as native_targets,proficiency
        source_root=ROOT/"docs/work-notes/overall-score-trial/missions.py"
        seat_source=HERE/"model_scores.py"
        scope={"Counter":Counter,"defaultdict":defaultdict,"targets":native_targets,"proficiency":proficiency}
        for source,names in ((source_root,("duties","ref_damage")),(seat_source,("pair",))):
            tree=ast.parse(source.read_text("utf8"))
            for name in names:
                spec=next(item for item in tree.body if isinstance(item,ast.FunctionDef) and item.name==name)
                spec.decorator_list=[]
                exec(compile(ast.Module([spec],[]),str(source),"exec"),scope)
        ref_damage,pair=scope["ref_damage"],scope["pair"]
        current_panel=native_targets()
        if any(t!=current_panel[k] for k,t in panel.items()):raise ValueError("target inputs differ from current XMM medians")
        receipt["provenance"]["replacement_formula_sha256"]=file_sha(source_root)
        receipt["provenance"]["seat_formula_sha256"]=file_sha(seat_source)
        for x in values:
            if ref_damage(x["level"],x["lane"])!=x["reference_fraction"]:raise ValueError(("reference drift",x))
        for x,b,h in ((0.,.2,.5),(.2,.4,.1),(1.,0.,.5),(.6,.5,.6),(0.,0.,0.),(.99,.3,.45)):
            if tuple(pair(x,b,h))!=seat(x,b,h):raise ValueError(("seat contrast drift",x,b,h))
        receipt["provenance"]["independent_comparison"]={"reference_exact":120,"same_window_operands":32,"operator_exact":6}
    path=output/"damage-score-reference.json";tmp=path.with_suffix(".pending")
    output.mkdir(parents=True,exist_ok=True);tmp.write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+"\n","utf8");os.replace(tmp,path)
    store=output/"damage.sqlite3"
    if store.is_file():
        db=connection(store,write=True)
        try:
            db.execute("CREATE TABLE IF NOT EXISTS campaign_share(identity TEXT NOT NULL,level INTEGER NOT NULL,region TEXT NOT NULL,weight REAL NOT NULL,PRIMARY KEY(identity,level)) WITHOUT ROWID")
            with db:
                db.executemany("INSERT OR REPLACE INTO campaign_share VALUES(?,?,?,?)",
                     ((r["人物"],int(r["等级"]),r["环境"],float(r["场景内采用率"])) for r in read_rows(HERE/"setting-shares.csv.gz")))
                set_meta(db,"damage_score_reference",receipt)
        finally:db.close()
    return receipt

@lru_cache(maxsize=8)
def decoded(text):
    rec=json.loads(text)
    if rec["version"]!=VERSION:raise ValueError(("unsupported damage score reference",rec["version"]))
    refs={(r["level"],r["lane"]):r["reference_fraction"] for r in rec["reference"]}
    labels={lane:name for name,lane in CN.items()}
    windows=[[] for _ in range(4)]
    for row in rec["windows"]:
        windows[row["tier"]-1].append((labels[row["lane"]],row["view"]=="own",row["name"]))
    shares={labels[lane][-2:]:r["own"] for lane,r in rec["resource_views"].items()}
    if len(refs)!=120 or list(map(len,windows))!=[8]*4:raise ValueError("incomplete score reference")
    return shares,windows,seat,lambda lv,lane:refs[lv,lane]

def load(db):
    row=db.execute("SELECT value FROM metadata WHERE name='damage_score_reference'").fetchone()
    if row is None:
        folder=Path(db.execute("PRAGMA database_list").fetchone()[2]).parent
        return decoded((folder/"damage-score-reference.json").read_text("utf8"))
    return decoded(row[0])
