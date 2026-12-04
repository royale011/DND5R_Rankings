"""Sign an individual level/lane as soon as all of its precommitted character sheets have exact inputs."""
from official_damage_atomic import replace
import argparse,csv,gzip,hashlib,json,math,sqlite3,subprocess,sys,os,time
from collections import defaultdict
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile
from official_damage import CACHE,HERE,ROOT,DEFAULT_ARCHIVE,OPTIONAL_RULES_DICE,PRIOR_CANDIDATE_RUNS,archive_inputs,key_function
FIELDS=("base","unit","scarce","rich")
def metrics(v):
    return [*(v[n] for n in FIELDS),*(v[p][s] for s in ("attributed","pct") for p in ("N","own"))]
def digest(key):return hashlib.sha256(repr(key).encode()).digest()
def personal_keys(ports,scopes,keys):
    from dpr.resource_matrix.model import Access,LANES
    from dpr.resource_matrix.scoring import fits
    from dpr.resource_matrix.subclasses.deployment import relevant_scopes,required
    own={l:[r for r in rr if fits(r.access,Access(spend=1))] for l,rr in ports.items()}
    projected=keys(own,scopes);proof={}
    for lane in (l for l in LANES if l.endswith("aoe")):
        solo=lane.replace("aoe","burst")
        tags={tag for l in (lane,solo) for r in ports[l] for tag in (r.deploy,r.conditions) if tag}
        visible=frozenset(t for l in (lane,solo) for r in own[l] for tag in (r.deploy,r.conditions) for t in required(tag))
        shares=relevant_scopes(scopes,tags,lane=lane)["base"]
        # Preserve every nonzero summand. A new extrinsic condition can split
        # this final floating sum even when the personal actions are identical.
        partition=tuple(sorted((tuple(sorted(state&visible)),float(p).hex()) for state,p in shares.items() if p))
        proof[lane]=(projected[lane],partition)
    return proof
def signed_value(v):
    return json.dumps(v,separators=(",",":"),allow_nan=False)
def publish_database(target,build):
    target.parent.mkdir(exist_ok=True,parents=True)
    if target.exists():return
    with NamedTemporaryFile(dir=target.parent,delete=False) as tmp:name=Path(tmp.name)
    try:
        db=sqlite3.connect(name);db.execute("PRAGMA synchronous=OFF")
        try:build(db);db.commit()
        finally:db.close()
        replace(name,target)
    finally:name.unlink(missing_ok=True)

def index_published():
    from dpr.audit_publication import cfg_name
    from official_damage_export import HISTORY
    source=HISTORY/"profiles.csv.gz"
    folder=CACHE/"historical-signed";target=folder/("publication-"+str(source.stat().st_size)+"-"+str(source.stat().st_mtime_ns)+".sqlite3")
    def build(db):
        db.execute("CREATE TABLE options(id TEXT,lv INTEGER,lane TEXT,code TEXT,v TEXT, PRIMARY KEY(id,lv,lane,code)) WITHOUT ROWID")
        with gzip.open(source,"rt",encoding="utf-8-sig",newline="") as fp:
            fields=("条件未舍入%","部署加权有效%","稀少%","丰富%","N可归因%","own可归因%","N有效%","own有效%")
            def records():
                for r in csv.DictReader(fp):
                    yield r["身份"],int(r["等级"]),r["分项"],cfg_name(r["配置"]),signed_value([float(r[k]) for k in fields])
            db.executemany("INSERT INTO options VALUES (?,?,?,?,?)",records())
    publish_database(target,build);return target

def old_index(snapshot,raw,cls,lv,published,outdir,base_only):
    sys.path.insert(0,str(snapshot))
    from dpr.resource_matrix.model import CN,LANES,Access
    from dpr.resource_matrix.scoring import fits
    from dpr.resource_matrix.engine import native
    from dpr.resource_matrix.subclasses import measure
    from dpr.resource_matrix.subclasses.catalog import catalog
    from dpr.resource_matrix.subclasses.deployment import preparation
    def build(db):
        db.execute("CREATE TABLE receipts(k BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
        ref=sqlite3.connect(published.as_uri()+"?mode=ro",uri=True)
        roster={s.key:s for s in catalog()}
        initial={l:native(cls,lv,l) for l in LANES}
        job=json.loads(raw.read_text("utf8"))
        for who,sheets in job.items():
            if base_only and who!=cls:continue
            if who in ("Fighter/Purple Dragon Knight (Banneret)/SCAG","Wizard/Bladesinging/TCE","Warlock/The Celestial/XGE"):continue
            for opt,data in sheets.items():
                rows={l:json.loads(v) for l,v in ref.execute("SELECT lane,v FROM options WHERE id=? AND lv=? AND code=?",(who,lv,opt))}
                if not rows:continue
                ports=measure.make_portfolios(cls,lv,roster.get(who),opt,initial)
                scopes=preparation(cls,lv,roster.get(who),opt);full=key_function()(ports,scopes)
                personal=personal_keys(ports,scopes,key_function())
                for l in LANES:
                    v=metrics(data[l]);original=rows.get(CN[l])
                    # Compare ALL material fields per fixed sheet against the actual
                    # published file; one weighted tie cannot approve a different card.
                    if original is None or v!=original:continue
                    db.execute("INSERT OR IGNORE INTO receipts VALUES (?,?)",(b'F'+digest(full[l]),signed_value(v)))
                    # All AoE candidates survive screening. Ineligible equipment,
                    # support or alternative-build routes cannot displace an N/own
                    # entrant. Keep the complete solo action comparison in the key.
                    if l.endswith("aoe"):
                        val=signed_value(v[4:])
                        old=db.execute("SELECT v FROM receipts WHERE k=?",(b'P'+digest(personal[l]),)).fetchone()
                        if old and old[0]!=val:
                            db.execute("UPDATE receipts SET v='null' WHERE k=?",(b'P'+digest(personal[l]),))
                        elif old is None:db.execute("INSERT INTO receipts VALUES (?,?)",(b'P'+digest(personal[l]),val))
        ref.close()
    publish_database(outdir,build)

def packed(x):
    return json.dumps(x,ensure_ascii=False,separators=(",",":"),allow_nan=False)

def source_roots(cls,lv,folders):
    active=folders[cls]
    out=[active/f"{cls}-{lv}-lanes.sqlite3"]
    for version in PRIOR_CANDIDATE_RUNS:
        out.extend(CACHE.glob(f"results-{version}-*/{cls}-{lv}-lanes.sqlite3"))
    if cls=="Fighter":out.extend(CACHE.glob(f"sorrow-final-*/Fighter-{lv}-lanes.sqlite3"))
    if cls=="Wizard":out.extend(CACHE.glob(f"egw-tags-*/Wizard-{lv}-lanes.sqlite3"))
    return tuple(dict.fromkeys(p for p in out if p.is_file()))

def summary_file(meta,cls,lv,base):
    return CACHE/("signed-"+meta["rules"]+"-"+meta["dice"])/f"{cls}-{lv}-{'base' if base else 'all'}.json"

def class_level(cls,lv,folders,meta,pub,base_only):
    from dpr.resource_matrix.model import Access,LANES
    from dpr.resource_matrix.engine import native
    from dpr.resource_matrix.scoring import fits
    from dpr.resource_matrix.subclasses import measure
    from dpr.resource_matrix.subclasses.adoption import probabilities
    from dpr.resource_matrix.subclasses.catalog import catalog
    from dpr.resource_matrix.subclasses.deployment import preparation
    target=summary_file(meta,cls,lv,base_only);target.parent.mkdir(exist_ok=True,parents=True)
    if target.exists():
        old=json.loads(target.read_text("utf8"))
        if old["complete"]:return
    snapshot,oldraw=archive_inputs(DEFAULT_ARCHIVE,cls,lv)
    dbs=[]
    for f in source_roots(cls,lv,folders):
        db=sqlite3.connect(f.as_uri()+"?mode=ro",uri=True,timeout=10)
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='result'").fetchone():dbs.append(db)
        else:db.close()
    oldfile=None;legacy=None
    history=CACHE/"historical-signed"
    if snapshot:
        oldfile=history/f"{cls}-{lv}-{'base' if base_only else 'all'}-{pub.stem}-partition.sqlite3"
        if not oldfile.exists():
            subprocess.run([sys.executable,"-B","-X","utf8",str(Path(__file__).resolve()),"--old",str(snapshot),str(oldraw),cls,str(lv),
                str(pub),str(oldfile),"base" if base_only else "all"],check=True)
        legacy=sqlite3.connect(oldfile.as_uri()+"?mode=ro",uri=True)
    expected=[None] if base_only else [None,*[s for s in catalog() if s.cls==cls and s.name!="Eldritch Knight"]]
    initial={l:native(cls,lv,l) for l in LANES};known={};partial={};rc={}
    if cls=="EldritchKnight":expected=[None]
    def get(key):
        if key not in known:
            v=None
            for db in dbs:
                found=db.execute("SELECT value FROM result WHERE key=?",(repr(key),)).fetchone()
                if found:v=metrics(json.loads(found[0]));break
            if v is None and legacy:
                found=legacy.execute("SELECT v FROM receipts WHERE k=?",(b'F'+digest(key),)).fetchone()
                if found:v=json.loads(found[0])
            known[key]=v
        return known[key]
    try:
        for spec in expected:
            who=spec.key if spec else cls;p=probabilities(cls,lv,spec);acc=defaultdict(list)
            for opt,w in p.items():
                ports=measure.make_portfolios(cls,lv,spec,opt,initial);scopes=preparation(cls,lv,spec,opt)
                keys=measure.lane_keys(ports,scopes)
                remain=[l for l in LANES if l.endswith("aoe") and get(keys[l]) is None]
                pk=personal_keys(ports,scopes,measure.lane_keys) if remain and legacy else {}
                for lane in LANES:
                    value=get(keys[lane]);evidence=b'F'+digest(keys[lane])
                    if value is None and lane in pk:
                        evidence=b'P'+digest(pk[lane]);found=legacy.execute("SELECT v FROM receipts WHERE k=?",(evidence,)).fetchone()
                        v=json.loads(found[0]) if found else None
                        if v is not None:value=[None]*4+v
                    if value is not None:acc[lane].append((opt,w,value,evidence.hex()))
            for lane,v in acc.items():
                if len(v)!=len(p):continue
                columns=[math.fsum(w*x[i] for _,w,x,_ in v) if all(x[i] is not None for _,_,x,_ in v) else None for i in range(8)]
                proof=hashlib.sha256(packed([(o,w,h) for o,w,_,h in v]).encode()).hexdigest()
                partial[who+"|"+lane]=[columns,len(v),proof]
        if cls=="EldritchKnight":
            ek=next(s for s in catalog() if s.name=="Eldritch Knight")
            if probabilities(cls,lv,ek)==probabilities(cls,lv):
                for l in LANES:
                    if (a:=partial.get(cls+"|"+l)):partial[ek.key+"|"+l]=a
        full=all(x[0][0] is not None for x in partial.values())
        expected_n=(len(expected)+int(cls=="EldritchKnight"))*len(LANES)
        with NamedTemporaryFile(mode="w",encoding="utf8",dir=target.parent,delete=False) as f:
            json.dump(dict(method=2,complete=full and len(partial)==expected_n,rows=partial,
                           inspected_full=len(known),matched_full=sum(v is not None for v in known.values()),
                           remaining_keys=[digest(k).hex() for k,v in known.items() if v is None]),
                      f,ensure_ascii=False,separators=(",",":"))
            temporary=Path(f.name)
        replace(temporary,target)
    finally:
        for db in dbs:db.close()
        if legacy:legacy.close()

def import_domain_receipts(meta):
    from dpr.resource_matrix.model import LANES
    from dpr.resource_matrix.engine import native
    from dpr.resource_matrix.subclasses import measure
    from dpr.resource_matrix.subclasses.adoption import probabilities
    from dpr.resource_matrix.subclasses.catalog import catalog
    from dpr.resource_matrix.subclasses.deployment import preparation
    source=CACHE.parent/"official/nova-physical/domains"
    views=CACHE/("personal-views-"+meta["rules"]+"-"+meta["dice"]);views.mkdir(exist_ok=True)
    matches={s.key:s for s in catalog() if s.cls=="Cleric"}
    for path in source.glob("Cleric-*.json"):
        lv=int(path.stem.rsplit("-",1)[1]);target=views/f"Cleric-{lv}-nova-views.json"
        if target.exists() and target.stat().st_mtime_ns>=path.stat().st_mtime_ns and json.loads(target.read_text("utf8")).get("candidate_terms_merged"):
            continue
        entry=json.loads(path.read_text("utf8"))
        if (entry["rules"],entry["dice"])!=(meta["rules"],meta["dice"]):continue
        start={l:native("Cleric",lv,l) for l in LANES};verified={};allterms=defaultdict(dict)
        for who,level,lane,option,w,signature,n,own,raw_n,raw_own,_ in entry["terms"]:
            if who not in matches or level!=lv:raise ValueError((who,level))
            key=who,option
            if key not in verified:
                spec=matches[who];ports=measure.make_portfolios("Cleric",lv,spec,option,start)
                verified[key]=measure.lane_keys(ports,preparation("Cleric",lv,spec,option))
            if digest(verified[key][lane]).hex()!=signature:raise ValueError((who,lv,option,lane,"候选签名不符"))
            allterms[who,lane][option]=(w,(n,own,raw_n,raw_own))
        for tag,(v,n,_) in entry["rows"].items():
            who,lane=tag.rsplit("|",1);weights=probabilities("Cleric",lv,matches[who]);terms=allterms[who,lane]
            if len(weights)!=n or weights.keys()!=terms.keys() or any(w!=terms[o][0] for o,w in weights.items()):
                raise ValueError((who,lv,lane,"固定配置及其份额不齐"))
            if any(math.fsum(w*terms[o][1][i] for o,w in weights.items())!=v[i+4] for i in range(4)):
                raise ValueError((who,lv,lane,"逐配置归因复算不同"))
        local=sqlite3.connect(views/f"personal-Cleric-{lv}.sqlite3",timeout=90)
        try:
            local.execute("CREATE TABLE IF NOT EXISTS terms(k BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
            with local:
                for (who,lane),cards in allterms.items():
                    for option,(_,values) in cards.items():
                        ident=digest(verified[who,option][lane])
                        prior=local.execute("SELECT v FROM terms WHERE k=?",(ident,)).fetchone()
                        if prior and json.loads(prior[0])!=list(values):raise ValueError((who,lv,lane,option,"已存四列不等"))
                        local.execute("INSERT OR IGNORE INTO terms VALUES (?,?)",(ident,json.dumps(list(values))))
        finally:local.close()
        with NamedTemporaryFile(mode="w",encoding="utf8",dir=views,delete=False) as f:
            json.dump(dict(method=3,candidate_terms_merged=True,rows=entry["rows"]),f,ensure_ascii=False,separators=(",",":"));tmp=Path(f.name)
        replace(tmp,target)

def collect(meta):
    from dpr.resource_matrix.model import CN,tier
    from official_damage_export import save
    parts=CACHE/("signed-"+meta["rules"]+"-"+meta["dice"]);out={}
    views=CACHE/("personal-views-"+meta["rules"]+"-"+meta["dice"])
    for f in sorted([*parts.glob("*.json"),*views.glob("*-views.json")]):
        lv=int(f.stem.removesuffix("-views").split('-')[-2])
        record=json.loads(f.read_text("utf8"))
        for tag,(v,n,proof) in record["rows"].items():
            if v[0] is None and record.get("method") not in (2,3):continue
            who,l=tag.rsplit('|',1);k=who,lv,l;old=out.get(k)
            if old and any(a is not None and b is not None and a!=b for a,b in zip(v,old[0])):raise ValueError(("已签两种方法出现不同值",k,v,old[0]))
            if not old or v[0] is not None:out[k]=(v,n,proof,record.get("method"))
    corrected=set();registry=HERE/"dpr-retained-actions.csv"
    if registry.is_file():
        with registry.open(encoding="utf-8-sig",newline="") as fp:
            corrected={(r["身份"],int(r["等级"]),r["lane"]) for r in csv.DictReader(fp)}
    ready=HERE/"dpr-ready-levels.csv.gz"
    if ready.is_file():
        with gzip.open(ready,"rt",encoding="utf-8-sig",newline="") as fp:
            for current in csv.DictReader(fp):
                if current.get("规则指纹")!=meta["rules"] or current.get("投骰指纹")!=meta["dice"]:continue
                k=current["身份"],int(current["等级"]),current["lane"]
                if k not in out:continue
                for i,col in enumerate(("N可归因%","own可归因%","N有效%","own有效%"),4):
                    if out[k][0][i]!=float(current[col]):
                        raise ValueError(("完整结果与逐栏证据数值不同",k,col,out[k][0][i],current[col]))
                if k in corrected and int(current.get("支援动作复核") or 0):
                    v,n,h,_=out[k]
                    v[:4]=[float(current[col]) for col in ("查档用未舍入%","部署加权有效%","稀少%","丰富%")]
                    out[k]=(v,n,hashlib.sha256((h+current["查档用未舍入%"]).encode()).hexdigest(),4);corrected.remove(k)
    rows=[]
    for (k,lv,l),(v,n,h,method) in sorted(out.items()):
        if (k,lv,l) in corrected:v=[None]*4+v[4:]
        reason=("含实测支援动作复核" if method==4 else "完整固定配置与行动等价" if v[0] is not None else
                "仅 N/own：保留正式入围骰式、定额资源与环境" if method==3 or (k,lv,l) in corrected else "仅 N/own：范围候选全数保留")
        rows.append((k,lv,tier(lv),CN[l],l,v[0],None if v[0] is None else v[0]-v[1],v[1],*v[4:],n,reason,h,meta["rules"],meta["dice"]))
    save("dpr-certified-lanes.csv.gz",("身份","等级","Tier","分项","lane","查档用未舍入%","本体加权有效%","部署加权有效%",
        "N可归因%","own可归因%","N有效%","own有效%","非零固定配置数","依据","配置与输入指纹","规则指纹","投骰指纹"),rows)
    return len(rows)

def main():
    cli=argparse.ArgumentParser();cli.add_argument("--old",nargs=7);cli.add_argument("--classes",nargs="+");cli.add_argument("--levels",type=int,nargs="+");cli.add_argument("--all-subclasses",action="store_true");cli.add_argument("--no-collect",action="store_true");cli.add_argument("--follow-subclasses",action="store_true");cli.add_argument("--collect-only",action="store_true")
    args=cli.parse_args()
    if args.old:
        s,r,c,lv,p,target,mode=args.old;old_index(Path(s),Path(r),c,int(lv),Path(p),Path(target),mode=="base");return
    sys.path.insert(0,str(ROOT));from dpr.resource_matrix.model import CASES
    m=json.loads((CACHE/"active-run.json").read_text("utf8"))
    if args.collect_only:print("签出",collect(m),flush=True);return
    pub=index_published();folders={k:CACHE/v for k,v in m["folders"].items()}
    classes=args.classes or list(CASES);levels=args.levels or [*range(17,21),*range(11,17),*range(5,11),*range(1,5)]
    flush=0.
    widths=(True,False) if args.follow_subclasses else (not args.all_subclasses,)
    for base in widths:
        for lv in levels:
            for c in classes:
                class_level(c,lv,folders,m,pub,base)
                if not args.no_collect and time.monotonic()-flush>=20:
                    print("逐栏签出",lv,c,collect(m),flush=True);flush=time.monotonic()
            if not args.no_collect:print("逐栏签出",lv,collect(m),flush=True)
            else:print("候选签名已写入",lv,flush=True)
if __name__=="__main__":main()

