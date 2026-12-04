"""Subentries of a granted channel option inherit its acquisition and spend the same one use."""
from __future__ import annotations
from pathlib import Path
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile

from .schema import pack

IDENTITY="Wizard/Theurgy/Arcana Domain/AU"
PARENT="Modify Magic"
CHILDREN=("Fortifying Spell","Tenacious Spell")
CONDITION="option of Modify Magic; choose one effect when paying one use of Channel Arcana"

def install(db):
    from .sources import ROOT,at_pointer
    found={}
    owner=db.execute("SELECT object_id FROM career WHERE identity=?",(IDENTITY,)).fetchone()[0]
    for level,rid,name,file,pointer in db.execute("""SELECT g.level,r.id,r.name,r.file,r.pointer
          FROM feature_gate g JOIN resource r ON g.resource_id=r.id WHERE g.identity=? AND r.source='AU'""",(IDENTITY,)):
        if name in (*CHILDREN,PARENT):
            found[name]=(level,rid,at_pointer(json.loads((ROOT/file).read_bytes()),pointer))
    if set(found)!=set((*CHILDREN,PARENT)):raise ValueError("Arcana-domain subobjects not resolved")
    level,parent,rule=found[PARENT]
    refs={v["subclassFeature"].split("|")[0] for v in rule["entries"] if isinstance(v,dict) and v.get("type")=="refSubclassFeature"}
    if level!=3 or refs!=set(CHILDREN):raise ValueError("the printed channel hierarchy changed")
    for name in CHILDREN:
        g,rid,raw=found[name]
        if raw.get("consumes")!={"name":"Channel Divinity","amount":1} or g not in (3,6):
            raise ValueError(("unexpected channel use or level",name,g))
        db.execute("UPDATE feature_gate SET level=3,condition=? WHERE identity=? AND resource_id=?",(CONDITION,IDENTITY,rid))
        db.execute("UPDATE dependency SET pointer='3' WHERE source_id=? AND target_id=? AND relation='career_feature_gate'",(owner,rid))
        db.execute("INSERT OR IGNORE INTO dependency VALUES(?,?,?,?)",(rid,parent,"option_of","/consumes"))
    db.execute("INSERT OR IGNORE INTO selector VALUES(?,?,?,?,?,?,?)",("channel-choice:"+parent,parent,"channel option","choose exactly one","when casting a spell",pack([found[n][1] for n in CHILDREN]),"/entries"))
    db.execute("INSERT OR IGNORE INTO budget VALUES(?,?,?,?,?,?,?)",("channel-payment:"+parent,parent,"per use",pack({"pool":"Channel Divinity or mapped Channel Arcana","uses":1,"action":"none"}),"one option per shared use",pack({"options":CHILDREN}),"/entries/0"))

def patch_generation(directory):
    """Rewrite only the index into a fresh file and publish the new index checksum last."""
    from .sources import ROOT
    from .schema import digest
    directory=Path(directory);index=directory/"resource-index.sqlite3";mp=directory/"resource-manifest.json"
    manifest=json.loads(mp.read_bytes());sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
    previous=sha(index)
    if previous!=manifest['files'][index.name]:raise ValueError("index checksum mismatch before patch")
    proof_path=directory/'resource-channel-arcana-proof.json'
    if proof_path.is_file() and json.loads(proof_path.read_bytes()).get("after")==previous:return previous
    with tempfile.TemporaryDirectory(prefix=".channel-options-",dir=directory) as temp:
        td=Path(temp);new=td/index.name;shutil.copyfile(index,new)
        c=sqlite3.connect(new);before=list(c.execute("SELECT level,resource_id FROM feature_gate WHERE identity=? AND (resource_id LIKE '%Fortifying%20Spell/%' OR resource_id LIKE '%Tenacious%20Spell/%') ORDER BY resource_id",(IDENTITY,)))
        install(c);c.commit()
        after=list(c.execute("SELECT level,resource_id FROM feature_gate WHERE identity=? AND (resource_id LIKE '%Fortifying%20Spell/%' OR resource_id LIKE '%Tenacious%20Spell/%') ORDER BY resource_id",(IDENTITY,)))
        if len(after)!=2 or any(g!=3 for g,r in after):raise ValueError(after)
        if c.execute("PRAGMA foreign_key_check").fetchone() or c.execute("PRAGMA quick_check").fetchone()[0]!='ok':raise ValueError("patched resource index invalid")
        for table in ('selector','budget','dependency'):manifest['counts'][table]=c.execute('SELECT COUNT(*) FROM '+table).fetchone()[0]
        c.close();new_sha=sha(new);manifest['files'][index.name]=new_sha
        for f in (Path(__file__),Path(__file__).with_name('build.py')):manifest['builder'][f.resolve().relative_to(ROOT).as_posix()]=sha(f)
        pm=td/mp.name;pm.write_text(json.dumps(manifest,sort_keys=True,indent=2,ensure_ascii=False)+'\n','utf8')
        proof={'identity':IDENTITY,'before':previous,'after':new_sha,'previous_gates':before,'new_gates':after,'pool':'one shared Channel Arcana use','official_native_level':3,'other_resource_shards_changed':0}
        pr=td/proof_path.name;pr.write_text(json.dumps(proof,ensure_ascii=False,sort_keys=True,indent=2)+'\n','utf8')
        os.replace(new,index);os.replace(pm,mp);os.replace(pr,proof_path)
    return new_sha
