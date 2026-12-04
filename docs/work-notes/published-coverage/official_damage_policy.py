"""Certify a whole single-target policy after the REAL coarse screen, without rerolling its finalists."""
import argparse,dataclasses,gzip,hashlib,json,os,sqlite3
from pathlib import Path
from tempfile import gettempdir
from official_damage import ROOT,CACHE,OPTIONAL_RULES_DICE,bounded_dice
from official_damage_personal import frontier
from dpr.resource_matrix.engine import extend,native,route_job,SEED,solve_class_level
from dpr.resource_matrix.model import Route,Access,LANES,targets
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.actor_origins import mark_origins
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation,relevant_scopes
class Missing(Exception):pass
def old_key(j,n,seed):
    physical=dict(j,turns=[[measure.dice_event(e) for e in tr] for tr in j["turns"]])
    body=json.dumps(physical,sort_keys=True,separators=(",",":")).encode()
    return hashlib.blake2b(f"{n}/{seed}/".encode()+body,digest_size=16).digest()
class Stored:
    def __init__(self,files):
        self.dbs=[sqlite3.connect(p.as_uri()+"?mode=ro",uri=True,timeout=30) for p in dict.fromkeys(files) if p.is_file()]
        self.hot={}
    def __call__(self,jobs,n,seed):
        keys=[old_key(j,n,seed) for j in jobs];need=set(keys)-self.hot.keys()
        for db in self.dbs:
            arr=list(need)
            for i in range(0,len(arr),500):
                group=arr[i:i+500];marks=','.join('?' for k in group)
                for k,v in db.execute(f"SELECT h,v FROM dice WHERE h IN ({marks})",group):
                    self.hot[k]=json.loads(v);need.remove(k)
            if not need:break
        if need:raise Missing()
        res=[self.hot[k] for k in keys]
        if len(self.hot)>125000:self.hot.clear()
        return res
    def close(self):
        for db in self.dbs:db.close()

def checkpoint(cls,lv,lane,ports,scopes,stored):
    assert not lane.endswith("aoe")
    t=targets()[lv,lane];rs=mark_origins(cls,lv,lane,extend(cls,lv,lane,ports[lane],t))
    empty=Route("无有效路线",[[] for _ in range(3 if lane.endswith("sustained") else 1)],reach=5 if lane.startswith("close") else 120,ledger="已检索的候选在该情形没有可用伤害。",loadout="无")
    pairs=[];jobs=[];indexes={};seen=set()
    for r in [empty,*rs]:
        j=route_job(cls,lv,lane,r,t)
        ident=json.dumps(j,sort_keys=True,separators=(",",":"))
        if ident not in indexes:indexes[ident]=len(jobs);jobs.append(j)
        i=indexes[ident]
        alias=r.name if "［长投］" in r.name or "［近投］" in r.name else ""
        s=(i,r.access,r.reach,r.loadout,r.occupied,r.portable_area,r.deploy,r.unit_opportunity,alias)
        if s not in seen:seen.add(s);pairs.append((r,i))
    keep=frontier(lane,pairs,stored,jobs);winners=[(r,i) for r,i in pairs if i in keep]
    # The older policy format predates these fields. An old hash cannot certify
    # a condition or funding source it did not encode; those cases run normally.
    if any(r.conditions or r.deploy=="magen" for r,i in winners):return None
    vals={};reps=[]
    for r,i in winners:
        if i not in vals:vals[i]=old_key(jobs[i],8192,SEED^142173).hex()
        reps.append((r.name,r.turns,dataclasses.astuple(r.access),r.reach,r.ledger,r.loadout,r.boon,r.conc,r.occupied,r.portable_area,r.deploy,r.unit_opportunity,vals[i]))
    terms=relevant_scopes(scopes,{r.deploy for r,i in winners},lane=lane)
    shares=[(v,[(sorted(scope),w) for scope,w in states.items()]) for v,states in terms.items()]
    basis=(cls,lv,lane,8192,SEED^142173,reps,[],shares)
    sig=hashlib.sha256(json.dumps(basis,sort_keys=True,ensure_ascii=False,allow_nan=False,separators=(",",":")).encode()).hexdigest()
    return sig,len(pairs),len(winners)

def sha(p):
    with p.open("rb") as fp:return hashlib.file_digest(fp,"sha256").hexdigest()
def probe(lv,limit,lanes):
    cls="Paladin";root=Path(gettempdir())/"dnd5r-fighting-style-delta"
    first=next((root/"runs").glob("0bbc9b7c7350ba57-*"));release=next((root/"owner-retention/runs").glob("9785c3419047c1c7-*"))
    original=next((first/"measurements").glob(f"results-*/{cls}-{lv}-all.json"))
    authoritative=next((release/"measurements").glob(f"results-*/{cls}-{lv}-all.json"))
    baseline=sha(original)
    if sha(authoritative)!=baseline:raise ValueError("两个历史版本的整级原始发布不相同")
    source=first/"lanes"/f"{cls}-{lv}.sqlite3"
    if not source.exists():return (lv,0,0,0,0)
    old=sqlite3.connect(source.as_uri()+"?mode=ro",uri=True);exists=old.execute("SELECT 1 FROM sqlite_master WHERE name='exact_policy'").fetchone()
    if not exists:old.close();return (lv,0,0,0,0)
    m=json.loads((CACHE/"active-run.json").read_text());folder=CACHE/m["folders"][cls];folder.mkdir(exist_ok=True)
    db=sqlite3.connect(folder/f"{cls}-{lv}-lanes.sqlite3",timeout=90)
    db.execute("CREATE TABLE IF NOT EXISTS result(key TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID")
    db.execute("CREATE TABLE IF NOT EXISTS verified_policy(key TEXT PRIMARY KEY,policy TEXT,source TEXT,checked INTEGER) WITHOUT ROWID")
    already=db.execute("SELECT COUNT(*) FROM verified_policy WHERE checked=1").fetchone()[0]
    files=[CACHE/("dice-"+v)/f"{cls}-{lv}.sqlite3" for v in sorted(OPTIONAL_RULES_DICE)]
    stored=Stored(files);bounded_dice()
    sample=measure.JobCache(CACHE/("dice-"+m['dice'])/f"{cls}-{lv}.sqlite3",files)
    initial={l:native(cls,lv,l) for l in LANES}
    scanned=miss=matched=wrote=0;seen=set()
    try:
        specs=[None,*[s for s in catalog() if s.cls==cls]]
        for spec in specs:
            for opt in measure.options(cls,lv,spec):
                ps=measure.make_portfolios(cls,lv,spec,opt,initial);scope=preparation(cls,lv,spec,opt);keys=measure.lane_keys(ps,scope)
                for lane in lanes:
                    full=repr(keys[lane])
                    if full in seen:continue
                    seen.add(full)
                    current=db.execute("SELECT 1 FROM result WHERE key=?",(full,)).fetchone()
                    if current:continue
                    scanned+=1
                    try:probe_result=checkpoint(cls,lv,lane,ps,scope,stored)
                    except Missing:miss+=1;probe_result=None
                    if probe_result:
                        digest,nroutes,nfinal=probe_result
                        found=old.execute("SELECT payload,source FROM exact_policy WHERE signature=?",(digest,)).fetchone()
                        if found:
                            matched+=1;v=json.loads(found[0]);v["routes"]=nroutes
                            if v["finalists"]!=nfinal:raise ValueError("历史入围数不符")
                            witness=not already
                            if witness:
                                _,_,new=solve_class_level(cls,lv,256,8192,SEED,portfolios=ps,lanes=[lane],party=True,simulation=sample,deployments=scope)
                                if new[lane]!=v:
                                    different=[k for k in set(new[lane])|set(v) if new[lane].get(k)!=v.get(k)]
                                    raise ValueError(("独立同场结果不等",cls,lv,lane,different[:10]))
                                already=1
                            with db:
                                db.execute("INSERT OR IGNORE INTO result VALUES (?,?)",(full,json.dumps(v,ensure_ascii=False,separators=(",",":"))))
                                db.execute("INSERT OR IGNORE INTO verified_policy VALUES (?,?,?,?)",(full,digest,baseline,int(witness)))
                            wrote+=1
                    if limit and scanned>=limit:return lv,scanned,miss,matched,wrote
    finally:stored.close();sample.close();old.close();db.close()
    return lv,scanned,miss,matched,wrote
if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("--levels",nargs="+",type=int,default=[20]);cli.add_argument("--limit",type=int,default=50)
    cli.add_argument("--lanes",nargs="+",default=["ranged_burst","ranged_sustained"])
    a=cli.parse_args()
    for l in a.levels:print("旧版整表一致、入围物理逐项确认",probe(l,a.limit,a.lanes),flush=True)

