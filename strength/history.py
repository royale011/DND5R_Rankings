"""Archive previous public scoring editions as separate numeric observations."""
from pathlib import Path

from .storage import ROOT,checksum,csv_rows,new_database


SOURCES={
    'initial-composite':'overall-score-trial/scores.csv',
    'tier-specific-days':'tier-adventure-days/trial/scores.csv',
    'tier-specific-duties':'tier-adventure-days/field-trial/scores.csv',
    'published-dec01':'published-coverage/scores.csv',
    'published-dec02':'published-coverage/overall-score-preview/scores.csv',
}
SCHEMA='''
CREATE TABLE edition(id TEXT PRIMARY KEY,source TEXT NOT NULL,sha256 TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE record(id INTEGER PRIMARY KEY,edition TEXT NOT NULL REFERENCES edition(id),subject TEXT NOT NULL,tier INTEGER NOT NULL,
    selected_environment TEXT,shelf TEXT,UNIQUE(edition,subject,tier));
CREATE TABLE contrast(record INTEGER NOT NULL REFERENCES record(id),measurement TEXT NOT NULL,value_pp REAL NOT NULL,
    PRIMARY KEY(record,measurement)) WITHOUT ROWID;
CREATE TABLE score(record INTEGER NOT NULL REFERENCES record(id),measurement TEXT NOT NULL,points REAL NOT NULL,
    PRIMARY KEY(record,measurement)) WITHOUT ROWID;
'''


def build(output_dir:Path):
    root=ROOT/'docs/work-notes';count=0
    with new_database(output_dir/'history.sqlite3',SCHEMA) as db:
        for tag,name in SOURCES.items():
            file=root/name;db.execute('INSERT INTO edition VALUES(?,?,?)',(tag,file.relative_to(ROOT).as_posix(),checksum(file)))
            for r in csv_rows(file):
                result=db.execute('INSERT INTO record(edition,subject,tier,selected_environment,shelf) VALUES(?,?,?,?,?)',
                                  (tag,r['身份'],int(r['Tier']),r.get('主版本'),r.get('书目条件'))).lastrowid
                for key,value in r.items():
                    if value=='':continue
                    if key.endswith('pp'):
                        db.execute('INSERT INTO contrast VALUES(?,?,?)',(result,key,float(value)))
                    elif key.endswith('分') or key=='未限档刻度':
                        db.execute('INSERT INTO score VALUES(?,?,?)',(result,key,float(value)))
                count+=1
    return {'editions':len(SOURCES),'historic_tiers':count}
