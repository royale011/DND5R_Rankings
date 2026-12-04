"""Merge whole manuscript confirmations only when their character and peer comparisons match."""
import argparse
from contextlib import closing
import gzip
import hashlib
import json
import os
import sqlite3
import tempfile
from pathlib import Path
from .core import packed,sha
from .named_scenes import addr,program_for
from .named_results import NAME
from .named_profiles import inputs
from strength.storage import write_json
from strength.damage.named_cards import card


def publish(stage):
    stage=Path(stage)
    with tempfile.NamedTemporaryFile(dir=stage,delete=False) as f:temp=Path(f.name)
    proofs=[];refs=[]
    try:
        with closing(sqlite3.connect(temp)) as result,closing(sqlite3.connect((stage/"damage-build-cards.sqlite3").resolve().as_uri()+"?mode=ro",uri=True)) as src:
            from .store import FunctionStore
            from .kernel import materialize
            with FunctionStore(stage) as f:programs={n:materialize(f,n).name for n in ('named','named:steel')}
            result.executescript("""CREATE TABLE build(identity TEXT,variant TEXT,level INTEGER,scene BLOB,controlled BLOB,
                source_card TEXT,scene_receipt TEXT,controlled_receipt TEXT,PRIMARY KEY(identity,variant,level)) WITHOUT ROWID;
                CREATE TABLE loadout(identity TEXT,variant TEXT,level INTEGER,source_card TEXT,receipt TEXT,description BLOB,
                    PRIMARY KEY(identity,variant,level)) WITHOUT ROWID;
                CREATE TABLE reference(level INTEGER PRIMARY KEY,input_sha TEXT,physical TEXT,source_sha TEXT);""")
            for key,variant,lv,law in src.execute("SELECT id,variant,level,proof FROM build ORDER BY id,variant,level"):
                p=addr(key,variant,lv);c=p.with_suffix(".controlled.gz");origin=card(stage,key,lv,variant)
                s=json.loads(gzip.decompress(p.read_bytes()));t=json.loads(gzip.decompress(c.read_bytes()))
                cs=hashlib.sha256(packed(origin).encode()).hexdigest()
                qs=hashlib.sha256(packed([origin,inputs(origin),sha(Path(__file__).with_name("named_control.py"))]).encode()).hexdigest()
                program=program_for(origin)
                if program=='named:steel':
                    from .steel_named import signature
                    if t.get('steel_signature')!=signature(qs):raise ValueError(('unsigned actual EFA named joint and rescue controls',key,lv))
                if s["physical"]!=programs[program] or s["character_sha"]!=cs or s["samples"]!=512 or s["errors"] or qs!=t["inputs"]:raise ValueError(("outdated named card",key,variant,lv))
                ref=p.parent/"fixed-reference.scenes.gz"
                if lv not in refs:
                    r=json.loads(gzip.decompress(ref.read_bytes()))
                    if r["samples"]!=512 or r["errors"] or r["physical"]!=programs['named']:raise ValueError(("named peer suite",lv))
                    result.execute("INSERT INTO reference VALUES (?,?,?,?)",(lv,r["input_sha"],r["physical"],sha(ref)));refs.append(lv)
                if len(t["panel"])!=11 or any(len(axis)!=4 for axis in t["panel"]) or len(t["ward"])!=16 or len(t["alarm"])!=24 or len(t["joint"])!=12:raise ValueError((key,lv,"incomplete independent dimensions"))
                result.execute("INSERT INTO build VALUES (?,?,?,?,?,?,?,?)",(key,variant,lv,p.read_bytes(),c.read_bytes(),law,sha(p),sha(c)))
                choices={"paid_character":inputs(origin),"level":lv,"class_progression":origin["levels"],"stats":origin["stats"],
                         "hp":origin["hit_points"],"source_card":law,"source":origin["source_path"],"source_line":origin["progression_line"],
                         "source_sha256":origin["source_sha256"],"printed_and_open_choices":origin["model_assumptions"],
                         "locked_equipment":origin.get("locked_equipment",[]),"attunements":origin.get("occupied_attunements",[])}
                data=packed(choices).encode()
                result.execute("INSERT INTO loadout VALUES (?,?,?,?,?,?)",(key,variant,lv,law,hashlib.sha256(data).hexdigest(),gzip.compress(data,mtime=0)))
                proofs.append((key,variant,lv,law,s["input_sha"],t["inputs"]))
            if len(proofs)!=320 or len(refs)!=20:raise ValueError(("manuscript range",len(proofs),refs))
            result.commit()
            if result.execute("PRAGMA quick_check").fetchone()!=("ok",):raise ValueError("named numeric input integrity")
        out=stage/NAME;os.replace(temp,out)
        write_json(stage/"function-builds-verification.json",{"complete":True,"physical_characters":len(proofs),"two_actual_confirmation_worlds":512,
                   "trained_strategies":48,"independent_cases":44,"field_roles":17,"evidence":proofs,"database":out.name,"sha256":sha(out),
                   "named_physical_programs":programs,"steel_reference_basis":"only the EFA specialist owns a defender; none of the fixed support and comparison characters have the grant"})
    finally:temp.unlink(missing_ok=True)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("stage",type=Path);publish(p.parse_args().stage)
