"""A named combat result is recorded separately from raw percentage screens and stage-band letters."""
from __future__ import annotations
from contextlib import closing
from functools import cache
from pathlib import Path
import csv
import json
from .store import ROOT,HERE,CN,connection,read_rows,digest,file_sha,packed,unpack

NAME="damage-witness.sqlite3"
OLD_PATH=ROOT/"docs/work-notes/dpr-class-matrix/official/deployment-ex.csv"

def number(x):
    if x is None:return None
    try:return float(x)
    except (ValueError,TypeError):return None

def build(output_dir):
    from .edition import patch_proof
    stamp=patch_proof()
    extras=(OLD_PATH,HERE/"dpr-sorrow-conditional-ex.csv",HERE/"meteor-staff-witness.csv")
    if not all(f.is_file() for f in extras):raise FileNotFoundError([str(f) for f in extras if not f.is_file()])
    out=Path(output_dir);db=connection(out/NAME,write=True)
    try:
        db.executescript("""CREATE TABLE IF NOT EXISTS witness(id TEXT PRIMARY KEY,subject TEXT NOT NULL,tier INTEGER NOT NULL,lane TEXT NOT NULL,
            level INTEGER,kind TEXT NOT NULL,enemy TEXT NOT NULL,task TEXT NOT NULL,route TEXT NOT NULL,success REAL,both_success REAL,
            stage_lower REAL,stage_upper REAL,judgement TEXT NOT NULL,source TEXT NOT NULL,source_sha TEXT NOT NULL,
            row_num INTEGER NOT NULL,detail BLOB NOT NULL) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS witness_subject ON witness(subject,tier,lane);
            CREATE TABLE IF NOT EXISTS verified_input(k TEXT PRIMARY KEY,v BLOB NOT NULL) WITHOUT ROWID;""")
        totals={}
        with db:
            db.execute("INSERT OR REPLACE INTO verified_input VALUES(?,?)",("rules_and_XMM",packed(stamp)))
            for file in extras[:2]:
                sha=file_sha(file);s=0
                for i,r in enumerate(read_rows(file),2):
                    if r["分项"] not in CN:continue
                    verdict=r["判定"].strip()
                    kind="confirmed_route" if verdict=="条件EX" else "confirmed_stage" if verdict in ("阶段EX","EX") else "control"
                    key=digest((sha,i,r))
                    db.execute("INSERT OR REPLACE INTO witness VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                        (key,r["身份"],int(r["Tier"]),CN[r["分项"]],int(r["等级"]) if r["等级"].isdigit() else None,kind,
                         r["目标"],r["任务"],r["资源／路线"],number(r["单场或单回合成功率"]),number(r["两战均成功率"]),
                         number(r["阶段下界"]),number(r["阶段上界"]),verdict,file.relative_to(ROOT).as_posix(),sha,i,packed(r)))
                    s+=1
                totals[file.name]=s
            staff=[dict(r) for r in read_rows(extras[2])];db.execute("INSERT OR REPLACE INTO verified_input VALUES(?,?)",
                   ("double-Meteor-Swarm-SCC-interactions",packed({"source":extras[2].relative_to(ROOT).as_posix(),"sha256":file_sha(extras[2]),"cases":staff})))
        return {"counts":totals,"staff_cases":len(staff),"target_XMM_sha":stamp["targets_sha256"]}
    finally:db.close()

def for_lane(folder,identity,tier,lane,*,edition=None,intervention=None,unchanged_stage=False,variant="default"):
    file=Path(folder)/NAME
    if not file.is_file():return {"status":"named-receipt-import-pending","routes":[],"stage":[],"pending":[]}
    identity="EldritchKnight" if identity.startswith("Fighter/Eldritch Knight/") else identity
    candidates=[identity]
    if identity=="EldritchKnight":candidates+=["Fighter/Eldritch Knight/XPHB"]
    if identity.startswith("build:") and variant=="Fighter2_turret" and identity.endswith("咒唤微元素炮台"):
        # Same number of levels alone cannot prove source weapon, invocation, boon and handedness.
        return {"status":"requires-complete-build-certificate","routes":[],"stage":[],"pending":["Compare the complete Fighter2_turret resource/action ledger with the historical ValorTurret witness."]}
    with closing(connection(file)) as db:
        prior=[dict(r) for k in candidates for r in db.execute("SELECT * FROM witness WHERE subject=? AND tier=? AND lane=? ORDER BY id",(k,tier,lane))]
    active=intervention or {};mutations=active.get("resources",[]);scenes=active.get("scenes",[])
    changed=bool(mutations or any(s["op"]!="mix" for s in scenes))
    if mutations and all("/KibblesWarlordPlayerPack/" in m["id"] for m in mutations) and not identity.startswith(("Warlord/","base:Warlord/")) and not scenes:
        changed=False
    accepted=[];stage=[];pending=[]
    for row in prior:
        kind=row["kind"]
        if kind=="control":continue
        x={k:row[k] for k in ("id","subject","tier","lane","level","enemy","task","route","success","both_success","stage_lower","stage_upper","source","source_sha","row_num")}
        x["source_claim"]=unpack(row["detail"]).get("依据","")
        if changed:
            x["revalidation"]="changed resource or encounter; named joint trial required";pending.append(x);continue
        if kind=="confirmed_stage":
            if (edition and not unchanged_stage) or scenes:
                x["revalidation"]="reweight this named task across every new level/card/resource state";pending.append(x)
            elif x["stage_lower"] is not None and x["stage_lower"]>=.5:stage.append(x)
            continue
        value=x["both_success"] if lane.endswith("sustained") and x["both_success"] is not None else x["success"]
        if value is not None and value>=.5:
            x["revalidation"]="same named actor, resources, target and timing; lower bound for this explicitly retained precondition"
            accepted.append(x)
    return {"status":"conditional" if accepted else "no-certified-named-route","routes":accepted,"stage":stage,"pending":pending}
