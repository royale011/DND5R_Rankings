"""Rerun today's complete selection for every paid profile matching an archived elemental lane."""
import argparse
import hashlib
import json
import sqlite3
from pathlib import Path
from tempfile import NamedTemporaryFile

from official_damage import CACHE,ROOT,OPTIONAL_RULES_DICE,bounded_dice,setup
from official_damage_atomic import replace
from official_damage_element_cache import fingerprint
from official_damage_export import save
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation


def destination(meta):
    path=CACHE/("elemental-redecision-"+meta["rules"]+"-"+meta["dice"]);path.mkdir(exist_ok=True)
    return path


def repeats(lv,meta,*,count_only=False):
    cls="Artificer";work=destination(meta);receipt=work/f"Artificer-{lv}.json"
    if receipt.exists() and not count_only:
        j=json.loads(receipt.read_text("utf8"));return j["cards"],j["keys"],j["rows"]
    sources={}
    for rev in ("8b41172da3e6b75b","0ededce67b754ae5"):
        p=ROOT/f"tmp/dpr-elements-{rev}"/f"Artificer-{lv}-lanes.sqlite3"
        if not p.exists():continue
        db=sqlite3.connect(p.as_uri()+"?mode=ro",uri=True)
        try:
            for k,v in db.execute("SELECT key,value FROM result"):
                sources.setdefault(k,[]).append(v)
        finally:db.close()
    current=CACHE/meta["folders"][cls]/f"Artificer-{lv}-lanes.sqlite3"
    db=sqlite3.connect(current.as_uri()+"?mode=ro",uri=True)
    try:
        approved={}
        for k,vs in sources.items():
            row=db.execute("SELECT value FROM result WHERE key=?",(k,)).fetchone()
            if row:
                v=json.loads(row[0]);signature=fingerprint(v)
                if any(fingerprint(json.loads(old))==signature for old in vs):approved[k]=v
    finally:db.close()
    initial={l:engine.native(cls,lv,l) for l in LANES};observed=set();paid=0;checks=[]
    bounded_dice(cls)
    proof=sqlite3.connect(work/f"validated-{lv}.sqlite3",timeout=45)
    proof.execute("CREATE TABLE IF NOT EXISTS matches(k TEXT PRIMARY KEY,v BLOB NOT NULL) WITHOUT ROWID")
    samples=measure.JobCache(CACHE/("dice-"+meta["dice"])/f"{cls}-{lv}.sqlite3",
        [CACHE/("dice-"+d)/f"{cls}-{lv}.sqlite3" for d in OPTIONAL_RULES_DICE if d!=meta["dice"]])
    try:
        for spec in [None,*[s for s in catalog() if s.cls==cls]]:
            who=spec.key if spec else cls
            for opt in probabilities(cls,lv,spec):
                ports=measure.make_portfolios(cls,lv,spec,opt,initial);scope=preparation(cls,lv,spec,opt)
                keys={l:repr(k) for l,k in measure.lane_keys(ports,scope).items()}
                matching=[l for l in LANES if keys[l] in approved];paid+=len(matching)
                need=[l for l in matching if keys[l] not in observed]
                if not count_only and need:
                    valid={l:fingerprint(approved[keys[l]]) for l in need}
                    fresh=[l for l in need if proof.execute("SELECT v FROM matches WHERE k=?",(keys[l],)).fetchone()!=(valid[l],)]
                    new={}
                    if fresh:
                        _,_,new=engine.solve_class_level(cls,lv,256,8192,engine.SEED,portfolios=ports,
                                                         lanes=fresh,party=True,deployments=scope,simulation=samples)
                    for l in fresh:
                        k=keys[l];old=approved[k];actual=new[l]
                        if old!=actual:
                            different=[name for name in old.keys()|actual.keys() if old.get(name)!=actual.get(name)]
                            diagnostic=work/f"diff-{lv}-{l}.json"
                            diagnostic.write_text(json.dumps(dict(who=who,option=opt,lane=l,key=k,fields=different,
                                old=old,current=actual),ensure_ascii=False),encoding="utf8")
                            raise ValueError((who,lv,opt,l,"现行完整选路与归档不等",different,diagnostic))
                        with proof:proof.execute("INSERT OR REPLACE INTO matches VALUES (?,?)",(k,valid[l]))
                    checks.extend((who,lv,opt,l,hashlib.sha256(keys[l].encode()).hexdigest(),valid[l].hex()) for l in need)
                observed.update(keys[l] for l in need)
    finally:samples.close();proof.close()
    if not count_only:
        with NamedTemporaryFile(dir=work,mode="w",encoding="utf8",delete=False) as fp:
            json.dump(dict(cards=paid,keys=len(observed),rows=checks),fp,ensure_ascii=False,separators=(",",":"));tmp=Path(fp.name)
        replace(tmp,receipt)
    return paid,len(observed),checks


def collect(meta):
    checks=[]
    for p in sorted(destination(meta).glob("Artificer-*.json")):checks.extend(json.loads(p.read_text("utf8"))["rows"])
    save("dpr-elemental-current-decisions.csv",("代表身份","等级","代表配置","lane","完整候选签名","现行选路与旧发布逐字段相同的SHA256"),checks)


def main():
    a=argparse.ArgumentParser();a.add_argument("--levels",type=int,nargs="+",default=[19,20,17,18,10,11,12,13,14,15,16])
    a.add_argument("--count-only",action="store_true");v=a.parse_args()
    meta=json.loads((CACHE/"active-run.json").read_text("utf8"))
    if setup()[:2]!=(meta["rules"],meta["dice"]):raise ValueError("正式批次指纹不符")
    for lv in v.levels:
        cards,keys,_=repeats(lv,meta,count_only=v.count_only)
        print("元素配置匹配与现行选路",lv,cards,keys,flush=True)
        if not v.count_only:collect(meta)

if __name__=="__main__":main()
