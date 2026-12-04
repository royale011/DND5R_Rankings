"""Recheck lost, previously winning external-support choices before reporting a real decrease."""
from official_damage_atomic import replace
import argparse,csv,gzip,hashlib,json,os,sqlite3
from pathlib import Path
from tempfile import NamedTemporaryFile
from official_damage import CACHE,HERE,OPTIONAL_RULES_DICE,bounded_dice
from official_damage_certify import publish_database
from official_damage_export import HISTORY,save
from dpr.audit_publication import cfg_name
from dpr.retained_support import calculate,parts
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import CASES,CN,LANES,tier
from dpr.resource_matrix.scoring import VIEWS
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.deployment import preparation

def index():
    src=HISTORY/"profiles.csv.gz";p=CACHE/"historical-signed"/("support-"+str(src.stat().st_size)+"-"+str(src.stat().st_mtime_ns)+".sqlite3")
    def build(db):
        db.execute("CREATE TABLE records(id TEXT,lv INTEGER,lane TEXT,opt TEXT,base REAL,terms TEXT,PRIMARY KEY(id,lv,lane,opt)) WITHOUT ROWID")
        with gzip.open(src,"rt",encoding="utf-8-sig",newline="") as fp:
            def generate():
                for r in csv.DictReader(fp):
                    vv={s:(float(r[s+"可归因%"]),r[s+"路线"]) for s in ("ally","A","X0","Xs","Xt","sacrifice")}
                    yield r["身份"],int(r["等级"]),r["分项"],cfg_name(r["配置"]),float(r["条件未舍入%"]),json.dumps(vv,ensure_ascii=False,separators=(",",":"))
            db.executemany("INSERT INTO records VALUES (?,?,?,?,?,?)",generate())
    publish_database(p,build);return p

def directory(meta):return CACHE/("retained-"+meta["rules"]+"-"+meta["dice"])
def current_raw(cls,lv,folder):
    path=folder/f"{cls}-{lv}-all.json"
    if not path.is_file():return None,None
    raw=json.loads(path.read_text("utf8"));markers=[(path.stat().st_size,path.stat().st_mtime_ns)]
    if cls=="Fighter":
        from official_damage_sorrow import ID,directory
        src=directory()/f"Fighter-{lv}-filtered.json"
        if src.is_file():raw[ID]=json.loads(src.read_text("utf8"))[ID];markers.append((src.stat().st_size,src.stat().st_mtime_ns))
    if cls=="Wizard":
        from official_damage_egw import IDS,directory
        src=directory("tags")/f"Wizard-{lv}-filtered.json"
        if src.is_file():
            fitted=json.loads(src.read_text("utf8"));raw.update({k:fitted[k] for k in IDS});markers.append((src.stat().st_size,src.stat().st_mtime_ns))
    return raw,markers

def recheck(cls,lv,meta,conn):
    out=directory(meta);out.mkdir(exist_ok=True,parents=True);record=out/f"{cls}-{lv}.json"
    folder=CACHE/meta["folders"][cls]
    path=folder/f"{cls}-{lv}-all.json"
    if not path.exists():return 0
    # A repaired Sorrow/EGW gets a fresh receipt if its dedicated dataset arrives.
    inputs=[(path.stat().st_size,path.stat().st_mtime_ns)]
    if cls in ("Wizard","Fighter"):
        from official_damage_sorrow import directory as sd
        from official_damage_egw import directory as ed
        focus=(sd() if cls=="Fighter" else ed("tags"))/f"{cls}-{lv}-filtered.json"
        if focus.exists():inputs.append((focus.stat().st_size,focus.stat().st_mtime_ns))
    mark=json.dumps(inputs)
    if record.exists() and json.loads(record.read_text("utf8"))["mark"]==mark:return 0
    raw,_=current_raw(cls,lv,folder);specs={s.key:s for s in catalog()}
    initial=None;sampler=None;fixed={};notes=[];cached={}
    try:
        for k,sheets in raw.items():
            previous={(o,l):(b,json.loads(t)) for o,l,b,t in conn.execute("SELECT opt,lane,base,terms FROM records WHERE id=? AND lv=?",(k,lv))}
            for o,axes in sheets.items():
                for lane,v in axes.items():
                    old=previous.get((o,CN[lane]))
                    if old is None:continue
                    base,terms=old
                    wants=set()
                    for view,(amount,route) in terms.items():
                        if amount>v[view]["attributed"]+1e-9 and route!=v[view]["route"]:
                            wants.update(parts(route))
                    if not wants:continue
                    if initial is None:initial={l:engine.native(cls,lv,l) for l in LANES}
                    spec=specs.get(k)
                    # A full structural signature permits sharing one actual replay across two sources.
                    ports=measure.make_portfolios(cls,lv,spec,o,initial)
                    signature=(measure.lane_keys(ports,preparation(cls,lv,spec,o))[lane],tuple(sorted(wants)))
                    if signature not in cached:
                        if sampler is None:
                            bounded_dice(cls)
                            sampler=measure.JobCache(CACHE/("dice-"+meta["dice"])/f"{cls}-{lv}.sqlite3",
                                [CACHE/("dice-"+d)/f"{cls}-{lv}.sqlite3" for d in OPTIONAL_RULES_DICE if d!=meta["dice"]])
                        cached[signature]=calculate(cls,lv,lane,spec,o,initial,wants,256,8192,engine.SEED,sampler)
                    revised,actions=cached[signature]
                    if not actions:continue
                    if revised["base"]+1e-8<v["base"]:raise ValueError(("恢复真实选择后反而降低",k,lv,o,lane,v["base"],revised["base"]))
                    for view in ("N","own"):
                        for field in ("pct","attributed"):
                            if revised[view][field]!=v[view][field]:
                                raise ValueError(("外部支援修正改变个人投影",k,lv,o,lane,view,field,v[view][field],revised[view][field]))
                    if revised["base"]==v["base"] and all(revised[n]["attributed"]==v[n]["attributed"] for n in VIEWS):continue
                    fixed.setdefault(k,{}).setdefault(o,{})[lane]=revised
                    notes.extend((cls,k,lv,CN[lane],lane,o,a,base,v["base"],revised["base"],revised["base"]-v["base"]) for a in actions)
    finally:
        if sampler:sampler.close()
    with NamedTemporaryFile(dir=out,delete=False,mode="w",encoding="utf8") as fp:
        json.dump(dict(mark=mark,corrected=fixed,actions=notes),fp,ensure_ascii=False,separators=(",",":"));tmp=Path(fp.name)
    replace(tmp,record)
    return len(notes)

def changes(cls,lv,meta):
    f=directory(meta)/f"{cls}-{lv}.json"
    return json.loads(f.read_text("utf8"))["corrected"] if f.exists() else {}

def combine(raw,replacements):
    for k,options in replacements.items():
        if k not in raw:continue
        for o,axes in options.items():
            if o in raw[k]:raw[k][o].update(axes)
    return raw

def collect(meta):
    from dpr.retained_support import REGISTRY
    records=[]
    for f in sorted(directory(meta).glob("*.json")):records+=json.loads(f.read_text("utf8"))["actions"]
    save(REGISTRY.name,("测算底盘","身份","等级","分项","lane","固定代码","已复核动作","上版条件%","复核前条件%","复核后条件%","差pp"),records)
    return len(records)

def run(classes=None,levels=None):
    m=json.loads((CACHE/"active-run.json").read_text("utf8"))
    db=sqlite3.connect(index().as_uri()+"?mode=ro",uri=True)
    try:
        for cls in classes or CASES:
            for lv in levels or range(1,21):
                n=recheck(cls,lv,m,db)
                if n:print("已复核失落的动作",cls,lv,n,flush=True)
    finally:db.close()
    return collect(m)
if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("--classes",nargs="+");cli.add_argument("--levels",nargs="+",type=int)
    args=cli.parse_args();print("动作记录",run(args.classes,args.levels))

