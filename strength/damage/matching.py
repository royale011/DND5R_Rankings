"""Certify where a later review can reuse the same priced damage choices as a measured peer."""
from collections import defaultdict
from contextlib import closing
from math import fsum
from pathlib import Path
import os
import sqlite3
from .handoff import COLUMNS
from .store import LANES,connection,digest,file_sha

FILE='damage-matched-levels.sqlite3'


def observation(terms,value):
    masses=defaultdict(list)
    for t in terms:masses[t['measurement']].append(float(t['weight']))
    numeric=digest([float(value[c]).hex() for c in COLUMNS])
    funded=digest((numeric,sorted((k,fsum(v).hex()) for k,v in masses.items())))
    return funded,numeric,value['proof'],len(terms),len(masses)


def save(stage,edition,cases):
    root=Path(stage);file=root/FILE;temp=root/(FILE+'.new-'+str(os.getpid()));lane_count=0
    with closing(sqlite3.connect(temp)) as db,db:
        db.executescript('''CREATE TABLE IF NOT EXISTS lane(identity TEXT,shelf TEXT,level INTEGER,class TEXT,lane TEXT,funded TEXT,numeric TEXT,
              source TEXT,fixed INTEGER,distinct_observations INTEGER,PRIMARY KEY(identity,shelf,level,lane)) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS level(identity TEXT,shelf TEXT,level INTEGER,class TEXT,funded TEXT,numeric TEXT,
              source TEXT,PRIMARY KEY(identity,shelf,level)) WITHOUT ROWID;
            CREATE INDEX IF NOT EXISTS by_funded_lane ON lane(class,level,lane,funded);
            CREATE INDEX IF NOT EXISTS by_numbers_lane ON lane(class,level,lane,numeric);
            CREATE INDEX IF NOT EXISTS by_funded_level ON level(class,level,funded);
            CREATE INDEX IF NOT EXISTS by_numbers_level ON level(class,level,numeric);
            CREATE TABLE IF NOT EXISTS definition(name TEXT PRIMARY KEY,value TEXT) WITHOUT ROWID;''')
        db.execute('DELETE FROM lane');db.execute('DELETE FROM level')
        for (identity,shelf,level,cls),rows in sorted(cases.items()):
            if set(rows)!=set(LANES):raise ValueError(('unclosed six-lane equality case',identity,shelf,level))
            db.executemany('INSERT INTO lane VALUES(?,?,?,?,?,?,?,?,?,?)',((identity,shelf,level,cls,lane,*rows[lane]) for lane in LANES))
            db.execute('INSERT INTO level VALUES(?,?,?,?,?,?,?)',(identity,shelf,level,cls,*[digest([(lane,rows[lane][i]) for lane in LANES]) for i in range(3)]));lane_count+=len(rows)
        db.executemany('INSERT OR REPLACE INTO definition VALUES(?,?)',(('edition',edition),('funded','same paid share for each registered joint physical observation and ten exact values'),
            ('numeric','same ten unrounded values under the funded standard exercise'),('scope','same underlying class and actual character level. Named EX and non-damage resources are separately assessed.')))
        groups={}
        for col in ('funded','numeric'):
            groups[col]=db.execute('SELECT count(*),coalesce(sum(n),0) FROM (SELECT count(*) n FROM level GROUP BY class,level,'+col+' HAVING count(*)>1)').fetchone()
        if db.execute('PRAGMA quick_check').fetchone()[0]!='ok':raise ValueError('damage peer index integrity')
    os.replace(temp,file)
    return {'file':file.name,'sha256':file_sha(file),'identity_shelf_levels':len(cases),'lanes':lane_count,
            'same_funded_groups':groups['funded'][0],'members_in_funded_groups':groups['funded'][1],
            'same_numeric_groups':groups['numeric'][0],'members_in_numeric_groups':groups['numeric'][1]}


def matches(stage,identity,level,*,shelf='same',lane=None,kind='funded'):
    """Return same-class receipts using the complete funded menu or the ten reported numbers."""
    if kind not in ('funded','numeric') or lane is not None and lane not in LANES:raise ValueError((kind,lane))
    file=Path(stage)/FILE
    if not file.is_file():
        from .query import NeedsReplay
        raise NeedsReplay('the fully checked same-class damage index is pending')
    table='lane' if lane else 'level';extra=' AND lane=?' if lane else '';opts=(lane,) if lane else ()
    with closing(connection(file)) as db:
        r=db.execute('SELECT class,'+kind+' FROM '+table+' WHERE identity=? AND shelf=? AND level=?'+extra,(identity,shelf,level,*opts)).fetchone()
        if r is None:raise KeyError((identity,shelf,level,lane))
        return [dict(t) for t in db.execute('SELECT identity,shelf,level,source FROM '+table+' WHERE class=? AND '+kind+'=? AND level=?'+extra+' AND (identity<>? OR shelf<>?) ORDER BY identity,shelf',
                                             (r[0],r[1],level,*opts,identity,shelf))]
