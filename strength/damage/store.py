"""Versioned SQLite ledgers for measured damage and the physical decisions producing it."""
from __future__ import annotations

import csv
import gzip
import hashlib
import json
import os
import sqlite3
import sys
import zlib
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
HERE = ROOT / "docs/work-notes/published-coverage"
STAGE = ROOT / "tmp/published-coverage/parity/results"
PREVIEW = HERE / "overall-score-preview"
LANES = ("close_sustained", "ranged_sustained", "close_burst", "ranged_burst", "close_aoe", "ranged_aoe")
CN = {"近距持续":"close_sustained","远程持续":"ranged_sustained","近距爆发":"close_burst",
      "远程爆发":"ranged_burst","近距范围":"close_aoe","远程范围":"ranged_aoe"}
VIEWS = ("N","own","build","item","ally","A","X0","Xs","Xt","sacrifice")
SHELVES = {"原书":"same","关联":"related","关联单换":"selective"}
SCHEMA = 1


def legacy_imports():
    if str(HERE) not in sys.path:
        sys.path.insert(0,str(HERE))
    from extension_damage_sources import subjects
    return subjects


def digest(blob):
    if not isinstance(blob,bytes):
        blob=json.dumps(blob,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
    return hashlib.sha256(blob).hexdigest()


def packed(raw):
    return zlib.compress(json.dumps(raw,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode(),3)


def unpack(blob):
    return json.loads(zlib.decompress(blob))


def file_sha(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def read_rows(path):
    csv.field_size_limit(max(csv.field_size_limit(), 256 << 20))
    opening=gzip.open if path.suffix==".gz" else open
    with opening(path,"rt",encoding="utf-8-sig",newline="") as stream:
        yield from csv.DictReader(stream)


def connection(path, *, write=False):
    db=sqlite3.connect(path if write else path.resolve().as_uri()+"?mode=ro",uri=not write,timeout=90)
    db.row_factory=sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("PRAGMA busy_timeout=90000")
    if write:
        db.execute("PRAGMA journal_mode=WAL")
        db.execute("PRAGMA synchronous=NORMAL")
    return db


def create(output):
    output=Path(output);output.mkdir(parents=True,exist_ok=True)
    db=connection(output/"damage.sqlite3",write=True)
    db.executescript("""
    CREATE TABLE IF NOT EXISTS metadata(name TEXT PRIMARY KEY,value TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS source(id INTEGER PRIMARY KEY,location TEXT NOT NULL UNIQUE,sha256 TEXT NOT NULL,role TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS identity(id INTEGER PRIMARY KEY,identity TEXT NOT NULL,shelf TEXT NOT NULL,
        calculation_key TEXT NOT NULL UNIQUE,base TEXT NOT NULL,method TEXT NOT NULL,UNIQUE(identity,shelf));
    CREATE TABLE IF NOT EXISTS cell(id INTEGER PRIMARY KEY,who INTEGER NOT NULL REFERENCES identity,level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 20),lane TEXT NOT NULL,
        UNIQUE(who,level,lane));
    CREATE TABLE IF NOT EXISTS personal(cell INTEGER PRIMARY KEY REFERENCES cell,n TEXT NOT NULL,own TEXT NOT NULL,n_raw TEXT,own_raw TEXT,proof TEXT NOT NULL,
        evidence INTEGER NOT NULL REFERENCES source,method TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS full(cell INTEGER PRIMARY KEY REFERENCES cell,base TEXT NOT NULL,unit TEXT NOT NULL,owner TEXT NOT NULL,
        scarce TEXT NOT NULL,rich TEXT NOT NULL,conditional_ex TEXT,party_verified INTEGER NOT NULL,proof TEXT NOT NULL,evidence INTEGER NOT NULL REFERENCES source);
    CREATE TABLE IF NOT EXISTS fixed(cell INTEGER NOT NULL REFERENCES cell,profile TEXT NOT NULL,preparation TEXT NOT NULL,funded_slot TEXT NOT NULL,
        profile_weight TEXT NOT NULL,weight TEXT NOT NULL,physics_key TEXT NOT NULL,evidence INTEGER NOT NULL REFERENCES source,
        PRIMARY KEY(cell,profile,preparation)) WITHOUT ROWID;
    CREATE INDEX IF NOT EXISTS fixed_physics ON fixed(physics_key);
    CREATE TABLE IF NOT EXISTS physical(key TEXT PRIMARY KEY,shard TEXT NOT NULL,evidence INTEGER NOT NULL REFERENCES source,physics TEXT NOT NULL) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS local_window(who INTEGER NOT NULL REFERENCES identity,level INTEGER NOT NULL,environment TEXT NOT NULL,ordinal INTEGER NOT NULL,
        generic_mixed TEXT NOT NULL,generic_bard TEXT NOT NULL,local_mixed TEXT NOT NULL,local_bard TEXT NOT NULL,
        a_mixed TEXT NOT NULL,a_bard TEXT NOT NULL,b_mixed TEXT NOT NULL,b_bard TEXT NOT NULL,evidence INTEGER NOT NULL REFERENCES source,
        PRIMARY KEY(who,level,environment,ordinal)) WITHOUT ROWID;
    CREATE TABLE IF NOT EXISTS task(id TEXT PRIMARY KEY,who INTEGER NOT NULL REFERENCES identity,level INTEGER NOT NULL,lane TEXT NOT NULL,profile TEXT NOT NULL,
        reason TEXT NOT NULL,edition TEXT NOT NULL,status TEXT NOT NULL,receipt TEXT,lease TEXT,updated_at TEXT, UNIQUE(who,level,lane,profile,reason,edition)) WITHOUT ROWID;
    CREATE INDEX IF NOT EXISTS task_status ON task(status,who,level,lane);
    CREATE TABLE IF NOT EXISTS snapshots(key TEXT PRIMARY KEY,source INTEGER NOT NULL REFERENCES source) WITHOUT ROWID;
    """)
    if db.execute("PRAGMA user_version").fetchone()[0] not in (0,SCHEMA):
        raise ValueError("Incompatible damage schema")
    db.execute(f"PRAGMA user_version={SCHEMA}")
    return db


def shard_name(key):
    return "damage-physical-"+key[:2]+".sqlite3"


def physical_shard(output,key,*,write=False):
    db=connection(Path(output)/shard_name(key),write=write)
    if write:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS payload(key TEXT PRIMARY KEY,body BLOB NOT NULL,content_sha TEXT NOT NULL) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS projection(key TEXT NOT NULL REFERENCES payload,scope TEXT NOT NULL,view TEXT NOT NULL,
            budget_spend INTEGER,budget_build INTEGER,budget_gear INTEGER,budget_allies INTEGER,budget_setup INTEGER,
            hp REAL,unit_hp REAL,raw_hp REAL,unit_raw_hp REAL,attributed_pct REAL,unit_attributed_pct REAL,
            raw_route TEXT,ledger TEXT,PRIMARY KEY(key,scope,view)) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS state(key TEXT NOT NULL REFERENCES payload,scope TEXT NOT NULL,central REAL NOT NULL,
            deployed REAL NOT NULL,scarce REAL,rich REAL,normal_weight REAL NOT NULL,weights TEXT NOT NULL,
            PRIMARY KEY(key,scope)) WITHOUT ROWID;
        """)
    return db


def calculation_name(key,shelf):
    if shelf=="same":return key
    if shelf=="selective":return key+" [关联出版物·仅换燃烧之手]"
    return key+" [关联出版物]"


def parse_name(key):
    for suffix,shelf in ((" [关联出版物·仅换燃烧之手]","selective"),(" [关联出版物]","related")):
        if key.endswith(suffix):return key.removesuffix(suffix),shelf
    return key,"same"


def add_source(db,path,role):
    path=Path(path).resolve();location=path.relative_to(ROOT).as_posix() if path.is_relative_to(ROOT) else str(path)
    sha=file_sha(path);old=db.execute("SELECT id,sha256 FROM source WHERE location=?",(location,)).fetchone()
    if old is not None and old["sha256"]!=sha:
        raise ValueError(("Input changed after signed import; build into a new directory",location,old["sha256"],sha))
    db.execute("INSERT OR IGNORE INTO source(location,sha256,role) VALUES(?,?,?)",(location,sha,role))
    return db.execute("SELECT id FROM source WHERE location=?",(location,)).fetchone()[0]


def set_meta(db,name,value):
    db.execute("INSERT OR REPLACE INTO metadata VALUES(?,?)",(name,json.dumps(value,ensure_ascii=False,separators=(",",":"))))


def get_meta(db,name,default=None):
    r=db.execute("SELECT value FROM metadata WHERE name=?",(name,)).fetchone()
    return json.loads(r[0]) if r else default


def identity_id(db,who,shelf="same"):
    who,in_key=parse_name(who);shelf=in_key if in_key!="same" else SHELVES.get(shelf,shelf)
    row=db.execute("SELECT id FROM identity WHERE identity=? AND shelf=?",(who,shelf)).fetchone()
    if row is None:raise KeyError((who,shelf))
    return row[0]


def evidence_source(db,key):
    r=db.execute("SELECT * FROM source WHERE id=?",(key,)).fetchone()
    if r is None:raise KeyError(key)
    return dict(r)
