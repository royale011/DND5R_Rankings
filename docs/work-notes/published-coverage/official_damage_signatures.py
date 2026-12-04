"""Persist the input of every paid fixed sheet alongside the published physical numbers."""
import argparse
import csv
import gzip
import hashlib
import json
import os
import sys
import sqlite3
from functools import cache
from pathlib import Path
from tempfile import NamedTemporaryFile

from official_damage import CACHE,ROOT,setup
from official_damage_atomic import replace
sys.path.insert(0,str(ROOT))
from dpr.resource_matrix import engine
from dpr.resource_matrix.model import CASES,LANES,targets
from dpr.resource_matrix.subclasses import measure
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from dpr.resource_matrix.subclasses.deployment import preparation


def text_hash(text):
    return hashlib.sha256(text.encode()).hexdigest()


@cache
def calculation_rules():
    matrix=ROOT/"dpr/resource_matrix"
    # Deliberately conservative. A changed post-menu engine or opponent book
    # requires independent proof of compatibility before moving an old result.
    paths={*matrix.glob("*.py"),*matrix.glob("*.mjs"),*(matrix/"subclasses").glob("*.mjs")}
    for name in ("actor_origins","artificer_elements","deployment","party_model","team_advantage","team_frequency","team_opportunity"):
        paths.add(matrix/"subclasses"/(name+".py"))
    paths.update(ROOT/f for f in ("dpr/area_routing.py","dpr/area_conditions.py","dpr/core/reference.py",
                                  "5etools-src/data/bestiary/bestiary-xmm.json","5etools-src/data/items.json",
                                  "5etools-src/data/items-base.json","5etools-src/data/magicvariants.json"))
    paths={p for p in paths if p.name not in ("__main__.py","rank_bands.py")}
    h=hashlib.sha256()
    for p in sorted(paths):
        h.update(p.relative_to(ROOT).as_posix().encode());h.update(b"\0");h.update(p.read_bytes());h.update(b"\0")
    return h.hexdigest()


def fixed_inputs(cls,lv,meta):
    if os.environ.get("DND5R_EGW_SPELL_SCOPE","tags")!="tags":raise ValueError("正式签名需要已登记的严格法表")
    d=CACHE/("fixed-sheets-"+meta["rules"]+"-"+meta["dice"]);d.mkdir(exist_ok=True)
    out=d/f"{cls}-{lv}.json";context=calculation_rules()
    if out.exists():
        j=json.loads(out.read_text("utf8"))
        if j.get("scorer")==context:return j["sheets"]
    native={l:engine.native(cls,lv,l) for l in LANES};sheets={}
    specs=[None,*[s for s in catalog() if s.cls==cls and s.name!="Eldritch Knight"]]
    for spec in specs:
        who=spec.key if spec else cls;sheets[who]={}
        for opt in probabilities(cls,lv,spec):
            ps=measure.make_portfolios(cls,lv,spec,opt,native);sc=preparation(cls,lv,spec,opt)
            keys=measure.lane_keys(ps,sc)
            detail={}
            for lane in LANES:
                normalized=dict(chassis=cls,level=lv,lane=lane,target=targets()[lv,lane],seed=engine.SEED,
                                samples=(256,8192),portfolio=repr(keys[lane]))
                detail[lane]=text_hash(json.dumps(normalized,sort_keys=True,ensure_ascii=False,separators=(",",":")))
            sheets[who][opt]=detail
    if cls=="EldritchKnight":
        official=next(s for s in catalog() if s.name=="Eldritch Knight")
        if probabilities(cls,lv,official)!=probabilities(cls,lv):raise ValueError("比较构筑与正式奥法骑士的份额分离")
        sheets[official.key]=sheets[cls]
    with NamedTemporaryFile(dir=d,mode="w",encoding="utf8",delete=False) as f:
        json.dump(dict(scorer=context,sheets=sheets),f,ensure_ascii=False,separators=(",",":"));tmp=Path(f.name)
    replace(tmp,out);return sheets


MEASURES=("条件未舍入%","部署贡献%","稀少%","丰富%","N可归因%","own可归因%","N有效%","own有效%")


def archived_index(manifest_path):
    """Index the durable release after verifying the same bytes signed by the final audit."""
    manifest=json.loads(manifest_path.read_text("utf8"));name="dpr-measured-profiles.csv.gz"
    source=manifest_path.parent/name;expected=manifest["sha256"][name]
    with source.open("rb") as stream:
        if hashlib.file_digest(stream,"sha256").hexdigest()!=expected:raise ValueError("正式固定配置文件校验失败")
    path=CACHE/("published-sheets-"+expected+".sqlite3");path.parent.mkdir(parents=True,exist_ok=True)
    if path.exists():return path
    with NamedTemporaryFile(dir=path.parent,delete=False) as f:temporary=Path(f.name)
    db=sqlite3.connect(temporary)
    try:
        db.execute("CREATE TABLE inputs(k BLOB PRIMARY KEY,v TEXT,extra INTEGER NOT NULL) WITHOUT ROWID")
        with db,gzip.open(source,"rt",encoding="utf-8-sig",newline="") as fp:
            for r in csv.DictReader(fp):
                key=bytes.fromhex(r["候选成本与部署SHA256"]);extra=int(r["补入既有支援动作"])
                value=json.dumps([float(r[c]) for c in MEASURES],separators=(",",":"))
                prior=db.execute("SELECT v,extra FROM inputs WHERE k=?",(key,)).fetchone()
                if prior is None:db.execute("INSERT INTO inputs VALUES (?,?,?)",(key,value,extra))
                elif not prior[1] and (extra or prior[0]!=value):
                    # A different result under the same input or an individually
                    # added support action requires a fresh full-support replay.
                    db.execute("UPDATE inputs SET v=NULL,extra=1 WHERE k=?",(key,))
    finally:db.close()
    replace(temporary,path);return path


def lookup(manifest_path,who,level,option,lane):
    meta=json.loads(manifest_path.read_text("utf8"));rules,dice,_,_=setup()
    if meta.get("fixed_input_rule_sha256")!=calculation_rules() or meta.get("dice")!=dice:
        return {"判定":"求解条件或骰核不同，需要复测或单独验证相容性"}
    if who in CASES:chassis=who
    else:
        subject=next(s for s in catalog() if s.key==who)
        chassis="EldritchKnight" if subject.name=="Eldritch Knight" else subject.cls
    if not 1<=level<=20 or lane not in LANES:raise ValueError("等级或分项不符")
    fixed=fixed_inputs(chassis,level,{"rules":rules,"dice":dice})[who]
    if option not in fixed:return {"判定":"该预设在此等级没有正份额"}
    key=fixed[option][lane]
    index=sqlite3.connect(archived_index(manifest_path).as_uri()+"?mode=ro",uri=True)
    try:found=index.execute("SELECT v,extra FROM inputs WHERE k=?",(bytes.fromhex(key),)).fetchone()
    finally:index.close()
    result={"身份":who,"等级":level,"固定选择":option,"分项":lane,"候选成本与部署SHA256":key}
    if found and not found[1]:
        result.update(判定="与已发布的行、目标、成本和机会相同",**dict(zip(MEASURES,json.loads(found[0]))))
    else:result["判定"]="需要核对已恢复的支援选择" if found else "需按新候选实测"
    return result


def main():
    cli=argparse.ArgumentParser();cli.add_argument("--classes",nargs="+",default=list(CASES))
    cli.add_argument("--levels",nargs="+",type=int,default=list(range(1,21)))
    cli.add_argument("--lookup",nargs=4,metavar=("IDENTITY","LEVEL","OPTION","LANE"))
    cli.add_argument("--manifest",type=Path,default=Path(__file__).with_name("dpr-run.json"))
    a=cli.parse_args()
    if a.lookup:
        identity,lv,opt,lane=a.lookup
        print(json.dumps(lookup(a.manifest,identity,int(lv),opt,lane),ensure_ascii=False,indent=2));return
    meta=json.loads((CACHE/"active-run.json").read_text("utf8"))
    if setup()[:2]!=(meta["rules"],meta["dice"]):raise ValueError("正式批次指纹已经变更")
    for cls in a.classes:
        for lv in a.levels:fixed_inputs(cls,lv,meta)
        print("固定选卡输入",cls,flush=True)

if __name__=="__main__":main()
