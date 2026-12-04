"""Publish self-contained, per-level SQLite shards below normal single-file repository limits."""
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import zlib
from .core import SHARD_SCHEMA,tier


def partition(path,*,remove_source=True):
    path=Path(path)
    for t in range(1,5):
        parent=path/f"function-t{t}.sqlite3"
        if not parent.is_file():
            if not all((path/f"function-l{n:02}.sqlite3").is_file() for n in range(1,21) if tier(n)==t):
                raise ValueError(("incomplete level partitions",t))
            continue
        for lv in range(1,21):
            if tier(lv)!=t:continue
            dest=path/f"function-l{lv:02}.sqlite3"
            with tempfile.NamedTemporaryFile(dir=path,prefix=".function-split-",delete=False) as fp:tmp=Path(fp.name)
            db=sqlite3.connect(tmp.resolve().as_uri()+"?mode=rwc",uri=True)
            try:
                db.execute("PRAGMA synchronous=OFF");db.execute("PRAGMA temp_store=MEMORY");db.executescript(SHARD_SCHEMA)
                db.execute("ATTACH DATABASE ? AS original",(parent.resolve().as_uri()+"?mode=ro",))
                for table in ("day","field","controlled","coverage","reference_term","gate","selection"):
                    db.execute(f"INSERT INTO {table} SELECT * FROM original.{table} WHERE lv=?",(lv,))
                wanted=set()
                for blob, in db.execute("SELECT choices FROM selection"):wanted.update(json.loads(zlib.decompress(blob)))
                db.execute("CREATE TEMP TABLE required_choice(id INTEGER PRIMARY KEY)")
                db.executemany("INSERT INTO required_choice VALUES (?)",((k,) for k in wanted))
                db.execute("INSERT INTO choice SELECT c.* FROM original.choice c JOIN required_choice r ON c.id=r.id")
                needed=set()
                for blob, in db.execute("SELECT profile FROM choice"):
                    profile=json.loads(zlib.decompress(blob))
                    for k,value in profile.items():
                        group=value.values() if k=="publication" and isinstance(value,dict) else (value,)
                        needed.update(i for tag,i in group if tag)
                db.execute("CREATE TEMP TABLE required_facet(id INTEGER PRIMARY KEY)")
                db.executemany("INSERT INTO required_facet VALUES (?)",((k,) for k in needed))
                db.execute("INSERT INTO facet SELECT f.* FROM original.facet f JOIN required_facet r ON r.id=f.id")
                db.execute("INSERT INTO outcome SELECT * FROM original.outcome")
                if lv==(1,5,11,17)[t-1]:db.execute("INSERT INTO transition SELECT * FROM original.transition")
                db.commit()
                if db.execute("PRAGMA quick_check").fetchone() != ("ok",):raise ValueError(("corrupt level partition",lv))
            finally:db.close()
            os.replace(tmp,dest)
    if remove_source:
        for t in range(1,5):(path/f"function-t{t}.sqlite3").unlink(missing_ok=True)


def union(root,t):
    db=sqlite3.connect(":memory:",uri=True)
    db.row_factory=sqlite3.Row
    schemas=[]
    for lv in range(1,21):
        if tier(lv)!=t:continue
        name=f"lv{lv:02}";schemas.append(name)
        db.execute(f"ATTACH DATABASE ? AS {name}",((Path(root)/f"function-l{lv:02}.sqlite3").resolve().as_uri()+"?mode=ro",))
    for table in ("day","field","controlled","coverage","reference_term","gate","selection","choice","facet","outcome","transition"):
        src=schemas[:1] if table=="outcome" else schemas
        db.execute(f"CREATE TEMP VIEW {table} AS "+" UNION ALL ".join(f"SELECT * FROM {name}.{table}" for name in src))
    db.execute("PRAGMA query_only=ON")
    return db
