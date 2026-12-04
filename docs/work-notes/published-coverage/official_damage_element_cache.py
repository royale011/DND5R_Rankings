"""Restore fixed Artificer sheets from their published elemental revision, by complete input."""
import hashlib
import json
import sqlite3
import argparse
from datetime import datetime,timezone
from pathlib import Path
from tempfile import gettempdir

from official_damage import CACHE,ROOT
from official_damage_certify import index_published,metrics
from official_damage_export import save
from dpr.resource_matrix.model import CN,LANES


def fingerprint(v):
    canonical=json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(",",":")).encode()
    return hashlib.sha256(canonical).digest()


def numeric():
    from dpr.resource_matrix.subclasses.__main__ import fingerprint as code_fingerprint
    from official_damage import OPTIONAL_RULES_DICE
    from official_damage_cache import merge
    reference=Path(gettempdir())/"dnd5r-fighting-style-delta/owner-retention/release-candidates/eebc43635d42de9b/snapshot/dpr/resource_matrix"
    verified={"simulate.mjs":"7d6d20f8b643fcf9290eb85a677dff536a48e7068d2b423b40e46d9686d880aa",
              "martial_events.mjs":"468ba5553f84547d7b2c022a86c6741284c2117277184f533941e03420a45b98",
              "orb.mjs":"cc283c3c78342b7f4bc11ff8fc1dc16b4bc8d4dd4836408ac1105bb99e7c2707"}
    actual={f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in reference.rglob("*.mjs")}
    if actual!=verified or code_fingerprint(reference.rglob("*.mjs"))!="2931dc51ac0f5904":
        raise ValueError("元素发布时的数值程序未获确认")
    meta=json.loads((CACHE/"active-run.json").read_text("utf8"));target=CACHE/("dice-"+meta["dice"])
    if meta["dice"] not in OPTIONAL_RULES_DICE or not (Path(__file__).parent/"dpr-dice-certificate.csv").is_file():
        raise ValueError("该骰式库需要先核对原规则至本版的模拟器变更")
    lo=datetime(2026,11,29,tzinfo=timezone.utc).timestamp()
    hi=datetime(2026,12,1,3,39,20,tzinfo=timezone.utc).timestamp()
    receipts=[]
    for rev in ("8b41172da3e6b75b","0ededce67b754ae5"):
        old=ROOT/"tmp"/("dpr-elements-"+rev)
        files=[(int(p.stem.split("-")[1]),p) for p in (old/"dice").glob("Artificer-*.sqlite3")]
        files.extend((int(p.name.split("-")[0]),p) for p in (old/"prefill").glob("*.sqlite3"))
        for lv,p in sorted(files,key=lambda t:(-t[0],t[1].as_posix())):
            if not lo<=p.stat().st_mtime<hi:raise ValueError(("来源在已核的版本区间之外",p))
            common,added=merge(target/f"Artificer-{lv}.sqlite3",p)
            receipts.append((p.relative_to(ROOT).as_posix(),"2931dc51ac0f5904",meta["dice"],lv,common,added))
        print("元素骰式",rev,len(receipts),sum(r[5] for r in receipts),flush=True)
    save("dpr-elemental-dice-reuse.csv",("元素登记库","发布时骰核","兼容现行骰核","等级","已有结果逐一相等","新增相同输入骰式"),receipts)


def run():
    live=json.loads((CACHE/"active-run.json").read_text("utf8"))
    dest=CACHE/live["folders"]["Artificer"];history=ROOT/"tmp/dpr-elements-8b41172da3e6b75b"
    stage=json.loads((history/"published-stage.json").read_text("utf8"))
    if stage!={"verified":True,"samples":8192}:raise ValueError("需要核准的元素正式发布")
    index=sqlite3.connect(index_published().as_uri()+"?mode=ro",uri=True)
    receipts=[]
    try:
        for lv in (*range(19,21),17,18,*range(10,17)):
            accepted=set();filename=f"Artificer-{lv}-lanes.sqlite3"
            sources=[p/filename for p in (history,ROOT/"tmp/dpr-elements-0ededce67b754ae5") if (p/filename).is_file()]
            if not sources:continue
            raw=json.loads((history/f"Artificer-{lv}-all.json").read_text("utf8"))
            for who,cards in raw.items():
                for option,data in cards.items():
                    ref={lane:json.loads(v) for lane,v in index.execute(
                        "SELECT lane,v FROM options WHERE id=? AND lv=? AND code=?",(who,lv,option))}
                    for l in LANES:
                        if ref.get(CN[l])==metrics(data[l]):accepted.add(fingerprint(data[l]))
            current=sqlite3.connect(dest/f"Artificer-{lv}-lanes.sqlite3",timeout=120)
            inserted=overlap=0
            try:
                current.execute("CREATE TABLE IF NOT EXISTS result(key TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID")
                seen=set()
                for source in sources:
                    old=sqlite3.connect(source.as_uri()+"?mode=ro",uri=True)
                    try:
                        with current:
                            for key,v in old.execute("SELECT key,value FROM result"):
                                result=json.loads(v)
                                if fingerprint(result) not in accepted or key in seen:continue
                                same=current.execute("SELECT value FROM result WHERE key=?",(key,)).fetchone()
                                if same:
                                    if json.loads(same[0])!=result:raise ValueError((lv,key,"相同已付行动有不同输出"))
                                    overlap+=1
                                else:current.execute("INSERT INTO result VALUES (?,?)",(key,v));inserted+=1
                                seen.add(key)
                    finally:old.close()
            finally:current.close()
            receipts.append((lv,len(accepted),overlap,inserted));print(lv,overlap,inserted,flush=True)
    finally:index.close()
    save("dpr-elemental-profile-reuse.csv",("等级","八列同正式发布的固定配置结果","重合候选及完整结果均相等","新增完整候选供现行来源匹配"),receipts)

if __name__=="__main__":
    cli=argparse.ArgumentParser();cli.add_argument("--numeric",action="store_true")
    if cli.parse_args().numeric:numeric()
    else:run()
