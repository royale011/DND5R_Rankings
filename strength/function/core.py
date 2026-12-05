"""Numerical contracts and physical coordinates of the non-damage task bank."""
from __future__ import annotations
from dataclasses import dataclass
import gzip
import hashlib
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[2]
PUB=ROOT/"docs/work-notes/published-coverage"
PREVIEW=PUB/"overall-score-preview"
NOTES=PUB.parent
TEMP=ROOT/"tmp/published-coverage"
VERSION=1
CORE=("Artificer","Barbarian","Bard","Cleric","Druid","Fighter","Monk","Paladin","Ranger","Rogue","Sorcerer","Warlock","Wizard")
AXES=("自身生存与持续行动","队友防护、救援与恢复","控场与战场分隔","魔法反制与解除","团队增益与行动支援","战术机动与投送","侦察与情报","社交与交涉","环境探索与操作","制造、补给与长期准备","战役级解题")
AXIS_W=(.02,.01,.02,.01,.01,.01,.05,.03,.04,.03,.03)
CASE_W=(.40,.25,.20,.15)
FIELDS=("护持不中断","到时恢复一名伤者","护送两项交付","三人先攻","三人豁免","指定一人豁免","自身生存与持续行动","控场与战场分隔","魔法反制与解除","团队增益与行动支援","战术机动与投送","队友防护、救援与恢复","侦察与情报","社交与交涉","环境探索与操作","制造、补给与长期准备","战役级解题")
FIELD_W=(.02,.02,.02,.01,.005,.005,.01,.01,.005,.005,.005,.005,.025,.02,.02,.015,.02)
FIELD_GROUP=("五轮守闸",)*3+("先攻与豁免",)*3+("其余战斗",)*6+("情报","交涉","探索","补给","战役")
AXIS_GROUP=("其余战斗",)*6+("情报","交涉","探索","补给","战役")
MODULES=("五日","五轮守闸","先攻与豁免","其余战斗","情报","交涉","探索","补给","战役")
SEATS={"mixed":0,"bard":1}
PAID=" [已付款本职]"
LINKED=" [关联出版物]"
REF="Ref"
FIXED="Bard@fixed"


CONTROL_TASKS = Path(__file__).with_name("model") / "controlled-tasks.json"


def controlled_prompts():
    """Authored task labels only. Outcomes are always generated from the paid cards."""
    titles = json.loads(CONTROL_TASKS.read_bytes())
    if set(titles) != set(AXES) or any(
        not isinstance(v, list) or len(v) != 4 or
        not all(isinstance(s, str) and s.strip() for s in v)
        for v in titles.values()
    ):
        raise ValueError("Expected exactly four prompts per controlled axis")
    return titles


def tier(level):
    if type(level) is not int or not 1<=level<=20:raise ValueError("level must be an actual published level from 1 through 20")
    return 1+(level>=5)+(level>=11)+(level>=17)


def packed(value):
    return json.dumps(value,ensure_ascii=False,allow_nan=False,separators=(",",":"))


def sha(path):
    with Path(path).open("rb") as fp:return hashlib.file_digest(fp,"sha256").hexdigest()


def rows(path):
    import csv
    path=Path(path)
    with (gzip.open(path,"rt",encoding="utf-8-sig",newline="") if path.suffix==".gz" else path.open(encoding="utf-8-sig",newline="")) as f:
        yield from csv.DictReader(f)


def seat(x,b,h,team):
    busy=x-b
    free=max(x,b)-b if team==0 else max(x,h)-max(b,h)
    return 50*(busy+free)


def sampled_seat_batches(x,b,h,team):
    """Choose the free operator on the other batch; settle on the held-out one."""
    out=[]
    for j in (0,1):
        other=1-j
        busy=x[j]-b[j]
        if team==0:
            free=(x[j] if x[other]>b[other] else b[j])-b[j]
        else:
            free=(x[j] if x[other]>h[other] else h[j])-(b[j] if b[other]>h[other] else h[j])
        out.append(50*(busy+free))
    return tuple(out)


def sampled_seat(x,b,h,team):
    return sum(sampled_seat_batches(x,b,h,team))/2


def writes(db,sql,items,size=4000):
    block=[]
    for item in items:
        block.append(item)
        if len(block)>=size:
            db.executemany(sql,block)
            block=[]
    if block:db.executemany(sql,block)


META_SCHEMA="""
CREATE TABLE evidence(id INTEGER PRIMARY KEY,name TEXT UNIQUE,path TEXT,sha256 TEXT,status TEXT);
CREATE TABLE actor(id INTEGER PRIMARY KEY,name TEXT UNIQUE,class_name TEXT NOT NULL,cap INTEGER NOT NULL,official INTEGER NOT NULL,public INTEGER NOT NULL);
CREATE TABLE env(id INTEGER PRIMARY KEY,name TEXT NOT NULL UNIQUE);
CREATE TABLE region(actor INTEGER,lv INTEGER,env INTEGER,p REAL NOT NULL,PRIMARY KEY(actor,lv)) WITHOUT ROWID;
CREATE TABLE scenario(id INTEGER PRIMARY KEY,tier INTEGER,name TEXT,clock TEXT,briefing TEXT,combat REAL,sequence TEXT,tags TEXT,rest TEXT);
CREATE TABLE proposition(kind TEXT,idx INTEGER,branch INTEGER,tier INTEGER,prompt TEXT,unit TEXT,success TEXT,PRIMARY KEY(kind,idx,branch,tier)) WITHOUT ROWID;
CREATE TABLE preference(term TEXT PRIMARY KEY,channel TEXT,module TEXT,weight REAL,unit TEXT) WITHOUT ROWID;
CREATE TABLE resource_rule(id TEXT PRIMARY KEY,source TEXT,evidence INTEGER,constraints_json TEXT) WITHOUT ROWID;
CREATE TABLE dependency(resource TEXT,target_kind TEXT,target TEXT,role TEXT,condition_json TEXT,PRIMARY KEY(resource,target_kind,target,role)) WITHOUT ROWID;
CREATE TABLE source_state(name TEXT PRIMARY KEY,value TEXT) WITHOUT ROWID;
CREATE TABLE backend(id TEXT PRIMARY KEY,base TEXT NOT NULL,source INTEGER NOT NULL,manifest TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE executable(id TEXT,filename TEXT,sha256 TEXT,compressed BLOB NOT NULL,PRIMARY KEY(id,filename)) WITHOUT ROWID;
CREATE TABLE world(cohort INTEGER PRIMARY KEY,sha256 TEXT,data BLOB NOT NULL,source INTEGER NOT NULL);
CREATE TABLE inheritance(child TEXT,parent TEXT,kind TEXT,PRIMARY KEY(child,kind)) WITHOUT ROWID;
"""

SHARD_SCHEMA="""
CREATE TABLE day(cohort INTEGER,actor INTEGER,lv INTEGER,env INTEGER,di INTEGER,team INTEGER,rep INTEGER,mode INTEGER,
 policy INTEGER,seed INTEGER,n INTEGER,success REAL,combat REAL,civil REAL,primary_rate REAL,secondary_rate REAL,both_rate REAL,
 margin REAL,se REAL,rests REAL,spent REAL,source INTEGER,
 PRIMARY KEY(cohort,actor,lv,env,di,team,rep,mode)) WITHOUT ROWID;
CREATE TABLE field(cohort INTEGER,actor INTEGER,lv INTEGER,env INTEGER,job INTEGER,branch INTEGER,locked INTEGER,mode INTEGER,
 policy INTEGER,a REAL,b REAL,n INTEGER,source INTEGER,
 PRIMARY KEY(cohort,actor,lv,env,job,branch,locked,mode)) WITHOUT ROWID;
CREATE TABLE controlled(cohort INTEGER,actor INTEGER,lv INTEGER,mode INTEGER,panel BLOB,ward BLOB,alarm BLOB,civil BLOB,joint BLOB,
 panel_ref BLOB,panel_bard BLOB,source INTEGER,PRIMARY KEY(cohort,actor,lv,mode)) WITHOUT ROWID;
CREATE TABLE coverage(cohort INTEGER,actor INTEGER,lv INTEGER,env INTEGER,mode INTEGER,kind TEXT,source INTEGER,
 PRIMARY KEY(cohort,actor,lv,env,mode,kind)) WITHOUT ROWID;
CREATE TABLE reference_term(actor INTEGER,lv INTEGER,environment INTEGER,team INTEGER,module TEXT,contribution REAL,source INTEGER,
 PRIMARY KEY(actor,lv,environment,team,module)) WITHOUT ROWID;
CREATE TABLE gate(cohort INTEGER,actor INTEGER,lv INTEGER,env INTEGER,predicate TEXT,direct REAL,bridge REAL,threshold REAL,
 secondary_threshold REAL,prereq INTEGER,passed INTEGER,source INTEGER,PRIMARY KEY(cohort,actor,lv,env,predicate)) WITHOUT ROWID;
CREATE TABLE choice(id INTEGER PRIMARY KEY,sig TEXT UNIQUE,profile BLOB,actor_class TEXT,paid TEXT,source INTEGER);
CREATE TABLE facet(id INTEGER PRIMARY KEY,sig BLOB UNIQUE,value BLOB NOT NULL);
CREATE TABLE selection(cohort INTEGER,actor INTEGER,lv INTEGER,window INTEGER,stock INTEGER,ordinal INTEGER,choices BLOB,weight REAL,
 source INTEGER,PRIMARY KEY(cohort,actor,lv,window,stock,ordinal)) WITHOUT ROWID;
CREATE TABLE outcome(id INTEGER PRIMARY KEY,trial TEXT,template TEXT,quantity TEXT,unit TEXT,actor_role TEXT,target_role TEXT);
CREATE TABLE transition(id INTEGER PRIMARY KEY,trace TEXT,step INTEGER,time REAL,actor TEXT,target TEXT,action TEXT,
 before_state TEXT,costs TEXT,after_state TEXT,outcome TEXT,source INTEGER);
CREATE INDEX transition_trace ON transition(trace,step);
"""
