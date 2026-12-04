"""Pack funded options once per unique set and keep every versioned file transfer-sized."""
import argparse
from contextlib import closing,ExitStack
import json
import os
from pathlib import Path
import sqlite3
import tempfile
import zlib
from .core import sha
from strength.storage import write_json


def pack(directory):
    directory=Path(directory)
    main=directory/"function-causal.sqlite3"
    note=directory/"function-causal-shards.json"
    if note.is_file() and json.loads(note.read_bytes())["main"]==sha(main):return
    with tempfile.TemporaryDirectory(dir=directory,prefix=".function-facts-") as scratch,ExitStack() as stack:
        tmp=Path(scratch)
        src=stack.enter_context(closing(sqlite3.connect(main.resolve().as_uri()+"?mode=ro",uri=True)))
        stem=tmp/main.name;base=stack.enter_context(closing(sqlite3.connect(stem.resolve().as_uri()+"?mode=rwc",uri=True)))
        base.execute("PRAGMA synchronous=OFF")
        base.execute("ATTACH DATABASE ? AS prior",(main.resolve().as_uri()+"?mode=ro",))
        for table,sql in src.execute("SELECT name,sql FROM sqlite_master WHERE type='table' ORDER BY name"):
            if table=="loadout":continue
            base.execute(sql)
            base.execute(f"INSERT INTO {table} SELECT * FROM prior.{table}")
        dbs={};counts={}
        template=src.execute("SELECT sql FROM sqlite_master WHERE name='loadout'").fetchone()[0]
        for i in "0123456789abcdef":
            db=stack.enter_context(closing(sqlite3.connect(tmp/f"function-loadout-{i}.sqlite3")));dbs[i]=db
            db.execute("PRAGMA synchronous=OFF");db.execute(template);counts[i]=0
        def compress(x):return zlib.compress(x.encode(),6)
        for h,pre,access,gear in src.execute("SELECT * FROM loadout ORDER BY hash"):
            shard=h[0]
            dbs[shard].execute("INSERT INTO loadout VALUES(?,?,?,?)",(h,compress(pre),compress(access),compress(gear)))
            counts[shard]+=1
        base.commit()
        for db in dbs.values():db.commit()
        for db in (base,*dbs.values()):
            if db.execute("PRAGMA quick_check").fetchone()!=("ok",):raise ValueError("invalid causal fact shard")
        if sum(counts.values())!=src.execute("SELECT count(*) FROM loadout").fetchone()[0]:raise ValueError("incomplete option rows")
        stack.close()
        for part in sorted(tmp.glob("function-loadout-*.sqlite3")):os.replace(part,directory/part.name)
        os.replace(stem,main)
    proof={p.name:sha(p) for p in sorted(directory.glob("function-loadout-*.sqlite3"))}
    write_json(note,{"main":sha(main),"parts":proof,"counts":counts,"compression":"zlib UTF-8 canonical JSON","coverage":"one row per distinct choices/access/gear digest"})


def facts(directory):
    directory=Path(directory);main=directory/"function-causal.sqlite3";note=directory/"function-causal-shards.json"
    receipt=json.loads(note.read_bytes())
    if receipt.get("fact_parts"):
        if receipt["main"]!=sha(main):raise ValueError("causal source or fact manifest mismatch")
        return
    with tempfile.TemporaryDirectory(dir=directory,prefix=".function-facts-") as work,ExitStack() as files:
        temp=Path(work);thin=temp/main.name
        original=files.enter_context(closing(sqlite3.connect(main.resolve().as_uri()+"?mode=ro",uri=True)))
        small=files.enter_context(closing(sqlite3.connect(thin.resolve().as_uri()+"?mode=rwc",uri=True)))
        small.execute("ATTACH DATABASE ? AS prior",(main.resolve().as_uri()+"?mode=ro",))
        parts={}
        for letter in "0123456789abcdef":
            conn=files.enter_context(closing(sqlite3.connect(temp/f"function-facts-{letter}.sqlite3")))
            conn.execute("PRAGMA synchronous=OFF");parts[letter]=conn
        sizes={}
        for name,sql in original.execute("SELECT name,sql FROM sqlite_master WHERE type='table'"):
            if name not in ("profile","derived","initial_state"):
                small.execute(sql);small.execute(f"INSERT INTO {name} SELECT * FROM prior.{name}");continue
            for dest in parts.values():dest.execute(sql)
            count=0
            for row in original.execute(f"SELECT * FROM {name}"):
                h=row[1].hex() if name=="profile" else row[0]
                conn=parts[h[0]];conn.execute(f"INSERT INTO {name} VALUES ({','.join(['?']*len(row))})",row);count+=1
            sizes[name]=count
        for q in (small,*parts.values()):
            q.commit()
            if q.execute("PRAGMA quick_check").fetchone()!=("ok",):raise ValueError("invalid per-prefix fact shard")
        files.close()
        for file in sorted(temp.glob("function-facts-*.sqlite3")):os.replace(file,directory/file.name)
        os.replace(thin,main)
    receipt.update(main=sha(main),fact_parts={p.name:sha(p) for p in sorted(directory.glob("function-facts-*.sqlite3"))},fact_counts=sizes)
    write_json(note,receipt)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);root=p.parse_args().output;pack(root);facts(root)
