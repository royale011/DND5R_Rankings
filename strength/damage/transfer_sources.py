"""Portable, byte-verified copies of the evaluator snapshots used by real host transfers."""
from contextlib import closing
from pathlib import Path
import hashlib
import json
import sqlite3
import zlib
from .store import ROOT,connection,digest,file_sha

FILE='damage-transfer-sources.sqlite3'


def archive(stage,grants):
    from .assignment import policy
    stage=Path(stage);needed={g['source']['source_bundle'] for g in grants};bindings=[]
    if not needed:return None
    if (stage/'damage.sqlite3').is_file():
        with closing(connection(stage/'damage.sqlite3')) as primary:
            if primary.execute("SELECT 1 FROM sqlite_master WHERE name='producing_bundle'").fetchone():
                for g in grants:
                    for lane,proof,snapshot,machine in primary.execute('''SELECT c.lane,p.proof,p.source_snapshot,p.host FROM producing_bundle p
                          JOIN current_cell v ON v.edition=p.edition AND v.cell=p.cell AND v.proof=p.proof JOIN cell c ON c.id=p.cell
                          JOIN identity i ON i.id=c.who WHERE i.identity=? AND i.shelf=? AND c.level=? AND p.edition=?''',(*g['case'],policy()['edition'])):
                        if machine!=g['receiver']:
                            from .pause_takeover import authorized
                            prior=authorized(stage,*g['case'])
                            if machine!='NERO-FLOW' or not prior or lane in prior['frozen_completed_lanes']:
                                raise ValueError(('transferred physical result signed on an unauthorized host',g['case'],lane,machine,g['receiver']))
                        bindings.append((g['proof'],lane,proof,snapshot,machine));needed.add(snapshot)
    path=stage/FILE;frozen=ROOT/'tmp/strength-vectors/damage-code'
    with closing(sqlite3.connect(path)) as db,db:
        db.executescript('''CREATE TABLE IF NOT EXISTS snapshot(id TEXT PRIMARY KEY,manifest BLOB NOT NULL,smoke BLOB NOT NULL) WITHOUT ROWID;
                    CREATE TABLE IF NOT EXISTS member(snapshot TEXT,name TEXT,sha256 TEXT,PRIMARY KEY(snapshot,name)) WITHOUT ROWID;
                    CREATE TABLE IF NOT EXISTS content(sha256 TEXT PRIMARY KEY,raw_length INTEGER NOT NULL,compressed BLOB NOT NULL) WITHOUT ROWID;
                    CREATE TABLE IF NOT EXISTS signed_lane(assignment TEXT,lane TEXT,proof TEXT,snapshot TEXT,host TEXT,
                        PRIMARY KEY(assignment,lane,proof,snapshot,host)) WITHOUT ROWID;''')
        for h in sorted(needed):
            if len(h)!=64 or any(c not in '0123456789abcdef' for c in h):raise ValueError('invalid frozen evaluator ID')
            prior=db.execute('SELECT manifest,smoke FROM snapshot WHERE id=?',(h,)).fetchone()
            if prior:manifest,smoke=map(json.loads,prior)
            else:
                src=frozen/h;manifest=json.loads((src/'snapshot-ready.json').read_bytes());smoke=json.loads((src/'worker-smoke.json').read_bytes())
            if digest(manifest)!=h or smoke.get('source_bundle')!=h or not smoke.get('worker_entries_loaded'):
                raise ValueError(('invalid transferred-case source snapshot',h))
            if not prior:
                for name,expected in sorted(manifest.items()):
                    if Path(name).name!=name:raise ValueError(name)
                    body=(src/name).read_bytes()
                    if hashlib.sha256(body).hexdigest()!=expected:raise ValueError(('transferred source member changed',h,name))
                    db.execute('INSERT OR IGNORE INTO content VALUES(?,?,?)',(expected,len(body),zlib.compress(body,6)))
                    db.execute('INSERT OR REPLACE INTO member VALUES(?,?,?)',(h,name,expected))
                db.execute('INSERT INTO snapshot VALUES(?,?,?)',(h,json.dumps(manifest,sort_keys=True).encode(),json.dumps(smoke,sort_keys=True).encode()))
            actual={}
            for name,key,n,compressed in db.execute('SELECT m.name,c.sha256,c.raw_length,c.compressed FROM member m JOIN content c ON c.sha256=m.sha256 WHERE m.snapshot=?',(h,)):
                body=zlib.decompress(compressed)
                if len(body)!=n or hashlib.sha256(body).hexdigest()!=key:raise ValueError(('damaged archived physical evaluator',h,name))
                actual[name]=key
            if actual!=manifest:raise ValueError(('archived evaluator members differ',h))
        db.executemany('INSERT OR IGNORE INTO signed_lane VALUES(?,?,?,?,?)',bindings);db.commit()
        if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('transferred evaluator archive integrity')
    return {'file':FILE,'sha256':file_sha(path),'versions':sorted(needed),'signed_lane_sources':len(bindings),
            'role':'receipt-bound release sources and independently recorded evaluator snapshots that signed actual transferred lanes'}
