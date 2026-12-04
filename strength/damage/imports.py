"""Normalize signed endpoint, career, formation and opportunity receipts; import is restartable."""
import json
import math
from collections import Counter
from functools import lru_cache
from pathlib import Path
from .store import (ROOT,HERE,STAGE,PREVIEW,CN,VIEWS,SHELVES,add_source,calculation_name,connection,create,
                    digest,file_sha,get_meta,identity_id,legacy_imports,packed,parse_name,physical_shard,
                    read_rows,set_meta,shard_name)

OFFICIAL_DICE="caa303dfb63e0873df54780efe31bb222962357d0f93424965773a56a9fe8408"
EXPANDED_DICE="34149ac4a07638b85660e989a5885fff94dd4671633f749212c3bd91107594b7"


def source_folder(name):
    candidates=(STAGE/name,PREVIEW/"inputs"/name,HERE/name)
    return next((p for p in candidates if p.is_file()),candidates[0])


def start(db,path,role,expected=None):
    evidence=add_source(db,path,role)
    if expected:
        current=db.execute("SELECT sha256 FROM source WHERE id=?",(evidence,)).fetchone()[0]
        if expected!=current:raise ValueError(("published receipt hash mismatch",path,expected,current))
    finished=db.execute("SELECT 1 FROM snapshots WHERE key=? AND source=?",(role,evidence)).fetchone()
    return evidence,bool(finished)


def finish(db,role,evidence):
    db.execute("INSERT OR REPLACE INTO snapshots VALUES(?,?)",(role,evidence));db.commit()


def identities(db):
    @lru_cache(None)
    def who(key,shelf,cls,method):
        if not cls:
            cls=key.split("/")[0].removeprefix("base:")
        db.execute("INSERT OR IGNORE INTO identity(identity,shelf,calculation_key,base,method) VALUES(?,?,?,?,?)",
                   (key,shelf,calculation_name(key,shelf),cls,method))
        if method in ("official","expanded"):
            db.execute("UPDATE identity SET base=?,method=? WHERE identity=? AND shelf=?",(cls,method,key,shelf))
        return identity_id(db,key,shelf)
    @lru_cache(110000)
    def unit(person,level,lane):
        db.execute("INSERT OR IGNORE INTO cell(who,level,lane) VALUES(?,?,?)",(person,level,lane))
        return db.execute("SELECT id FROM cell WHERE who=? AND level=? AND lane=?",(person,level,lane)).fetchone()[0]
    return who,unit


def endpoints(db,who,unit):
    preview=json.loads((PREVIEW/"personal-score-run.json").read_text("utf8"))
    scores={r["身份"]:r["本职"] for r in read_rows(PREVIEW/"scores.csv")}
    fallback=PREVIEW/"damage-levels.csv.gz";meta=preview["files"]["damage-levels.csv.gz"]
    if isinstance(meta,dict):meta=meta["sha256"]
    evidence,done=start(db,fallback,"paired-personal-endpoints",meta)
    if not done:
        for r in read_rows(fallback):
            k,shelf=parse_name(r["身份"]);lv=int(r["等级"]);lane=CN[r["分项"]]
            slot=unit(who(k,shelf,scores.get(r["身份"],""),"branch-pair"),lv,lane)
            key=digest((evidence,r["身份"],lv,lane,r["N可归因%"],r["own可归因%"]))
            db.execute("INSERT OR IGNORE INTO personal VALUES(?,?,?,?,?,?,?,?)",
                       (slot,r["N可归因%"],r["own可归因%"],None,None,key,evidence,"measured-parent-and-branch"))
        finish(db,"paired-personal-endpoints",evidence)
    for method,name,receipt in (("official","official-barbs-dpr-personal-ready.csv.gz","official-damage-personal-run.json"),
                                ("expanded","extension-damage-personal-levels.csv.gz","extension-damage-personal-run.json")):
        path=source_folder(name);signed=json.loads(source_folder(receipt).read_text("utf8"))
        if not signed["complete"]:raise ValueError(receipt)
        evidence,done=start(db,path,method+"-personal",signed["sha256"])
        if done:continue
        count=0
        for r in read_rows(path):
            k=r["身份"];shelf=SHELVES.get(r.get("书架","原书"),"same");lv=int(r["等级"]);lane=r["lane"]
            c=unit(who(k,shelf,r.get("本职") or scores.get(k) or k.split("/")[0],method),lv,lane)
            # This is the actual origin sheet, including the two holdout builds.
            proof=r.get("本人选卡及物理SHA256") or r["证据SHA256"]
            db.execute("INSERT OR REPLACE INTO personal VALUES(?,?,?,?,?,?,?,?)",
                       (c,r["N可归因%"],r["own可归因%"],r["N有效%"],r["own有效%"],proof,evidence,"signed-personal"))
            count+=1
        if count!=signed["rows"]:raise ValueError((name,count,signed["rows"]))
        finish(db,method+"-personal",evidence)


def settings(db,who):
    from .regions import source
    path=source()
    ev,done=start(db,path,"paired-local-seat-windows")
    if done:return
    for r in read_rows(path):
        key,shelf=parse_name(r["身份"])
        try:person=identity_id(db,key,shelf)
        except KeyError:continue
        q=tuple(r[side+col+"净增pp"] for side in ("通用","设定") for col in ("混合","诗人"))
        reps=tuple(r[side+col+"差pp"] for side in ("甲","乙") for col in ("混合","诗人"))
        for i in (0,1):
            if not math.isclose(float(q[2+i])-float(q[i]),(float(reps[i])+float(reps[2+i]))/2,abs_tol=1e-7):
                raise ValueError(("scene comparison did not reproduce",r["身份"],r["窗口"]))
        db.execute("INSERT OR REPLACE INTO local_window VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (person,int(r["等级"]),r["环境"],int(r["窗口"]),*q,*reps,ev))
    finish(db,"paired-local-seat-windows",ev)


def stage_proofs(method):
    if method=="official":
        doc=json.loads((STAGE/"official-barbs-dpr-staging.json").read_text("utf8"))
        return doc["sha256"]
    meta=json.loads((STAGE/"extension-barbs-dpr-ready-run.json").read_text("utf8"))
    return {meta["file"]:meta["sha256"]}


def tables(db,method,who,unit):
    official=method=="official";prefix="official-barbs-dpr-full-ready-" if official else "extension-barbs-dpr-ready-"
    proofs=stage_proofs(method)
    level=STAGE/(prefix+"levels.csv.gz");ev,done=start(db,level,method+"-full",proofs.get(level.name))
    if not done:
        for r in read_rows(level):
            key=r["身份"];shelf=SHELVES.get(r.get("书架","原书"),"same")
            cell=unit(identity_id(db,key,shelf),int(r["等级"]),r["lane"])
            gate=int(r['具名队伍增益候选已核'])
            proof=r.get("物理与选择签名") or digest((ev,cell,r["规则指纹"],r["投骰指纹"]))
            db.execute("INSERT OR REPLACE INTO full VALUES(?,?,?,?,?,?,?,?,?,?)",(cell,r["查档用未舍入%"],
                       r["部署加权有效%"],r["本体加权有效%"],r["稀少%"],r["丰富%"],r["条件EX见证"],gate,proof,ev))
        finish(db,method+"-full",ev)
    fixed=STAGE/(prefix+"fixed.csv.gz");ev,done=start(db,fixed,method+"-fixed",proofs.get(fixed.name))
    if not done:
        for r in read_rows(fixed):
            shelf=SHELVES.get(r.get("书架","原书"),"same");cell=unit(identity_id(db,r["身份"],shelf),int(r["等级"]),r["lane"])
            vals=(r["DPR配置"],r["实际准备银光"],r["实际腾位"],r["原配置份额"],r["联合份额"],r["物理机会SHA256"]) if official else (
                  r["固定配置"],"False","",r["份额"],r["份额"],r["物理SHA256"])
            db.execute("INSERT OR REPLACE INTO fixed VALUES(?,?,?,?,?,?,?,?)",(cell,*vals,ev))
        finish(db,method+"-fixed",ev)
    return STAGE/(prefix+"opportunities.csv.gz"),proofs


def insert_physical(db,key,value):
    body=packed(value)
    db.execute("INSERT OR REPLACE INTO payload VALUES(?,?,?)",(key,body,digest(body)))
    from dpr.resource_matrix.scoring import VIEWS as budgets
    from dataclasses import astuple
    states=value["deployments"] or {"ordinary":value}
    for scope,out in states.items():
        distribution=out.get("weights") or {v:1. for v in ("base","scarce","rich","own_only","no_build","double_build","extreme")}
        db.execute("INSERT OR REPLACE INTO state VALUES(?,?,?,?,?,?,?,?)",(key,scope,out["base"],out["unit"],out["scarce"],out["rich"],
                   distribution["base"],json.dumps(distribution,separators=(",",":"))))
        db.executemany("INSERT OR REPLACE INTO projection VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
              ((key,scope,v,*astuple(budgets[v]),out[v]["damage"],out[v]["unitDamage"],out[v]["raw"],out[v]["unitRaw"],
                out[v]["attributed"],out[v]["unitAttributed"],out[v]["route"],out[v]["ledger"])
               for v in VIEWS))


def import_physical(db,output,method,path,proofs):
    ev,done=start(db,path,method+"-physical",proofs.get(path.name))
    if done:return
    physics=OFFICIAL_DICE if method=="official" else EXPANDED_DICE
    shards={}
    try:
        for i,r in enumerate(read_rows(path),1):
            key,raw=r.values()
            if db.execute("SELECT 1 FROM physical WHERE key=?",(key,)).fetchone():continue
            code=key[:2]
            if code not in shards:
                sh=physical_shard(output,key,write=True);sh.execute("PRAGMA cache_size=-128");shards[code]=sh
            insert_physical(shards[code],key,json.loads(raw))
            db.execute("INSERT INTO physical VALUES(?,?,?,?)",(key,shard_name(key),ev,physics))
            if i%1024==0:
                for sh in shards.values():sh.commit()
                db.commit()
        for sh in shards.values():sh.commit()
        finish(db,method+"-physical",ev)
    finally:
        for sh in shards.values():sh.close()


def build(output_dir,*,detailed=True):
    output=Path(output_dir)
    if (output/"damage-manifest.json").is_file():
        from .seal import check
        restored=check(output,deep=detailed)
        if not restored.get("full_numeric_grid"):raise ValueError(("published damage assets incomplete",restored))
        return restored
    db=create(output)
    from .reference import make as make_reference
    if get_meta(db,"damage_score_reference") is None:make_reference(output)
    try:
        legacy_imports();who,unit=identities(db)
        endpoints(db,who,unit);settings(db,who)
        from .comparators import import_matched
        import_matched(db)
        from .comparison_keys import import_map
        import_map(db)
        for method in ("official","expanded"):
            path,proofs=tables(db,method,who,unit)
            if detailed:import_physical(db,output,method,path,proofs)
        set_meta(db,"source_tag","v2.41.4")
        set_meta(db,"unit","physical HP and full-precision percentage points; weights separate")
        db.commit()
        return dict(cells=db.execute("SELECT COUNT(*) FROM cell").fetchone()[0],
                    personal=db.execute("SELECT COUNT(*) FROM personal").fetchone()[0],
                    full=db.execute("SELECT COUNT(*) FROM full").fetchone()[0],
                    fixed=db.execute("SELECT COUNT(*) FROM fixed").fetchone()[0],
                    physical=db.execute("SELECT COUNT(*) FROM physical").fetchone()[0])
    finally:db.close()
