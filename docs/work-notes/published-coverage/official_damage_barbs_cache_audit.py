"""Share already-rolled identical physical jobs between classes on the same version."""
import argparse
import sqlite3
import time
from official_damage_barbs_inputs import SCRATCH


def ledger(dice):
    return SCRATCH/('shared-dice-'+dice)


def reader(dice,level):
    p=ledger(dice)/f'level-{level}.sqlite3'
    if not p.is_file():return None
    db=sqlite3.connect(p.as_uri()+'?mode=ro',uri=True,timeout=15)
    try:
        row=db.execute('SELECT source FROM stamp').fetchone()
        if not row or row!=(dice,):raise ValueError(('跨职业物理签名',p,row,dice))
        return db
    except sqlite3.OperationalError:
        db.close();return None  # First writer has yet to commit its schema.


def collect(dice):
    home=ledger(dice);home.mkdir(parents=True,exist_ok=True)
    folder=SCRATCH/('dice-'+dice[:16]);groups={}
    for file in folder.glob('*-*.sqlite3'):
        try:level=int(file.stem.rsplit('-',1)[1])
        except ValueError:continue
        groups.setdefault(level,[]).append(file)
    additions=paired=0
    for level,files in groups.items():
        db=sqlite3.connect((home/f'level-{level}.sqlite3').as_uri()+'?mode=rwc',uri=True,timeout=30)
        try:
            db.execute('PRAGMA journal_mode=WAL')
            with db:
                db.execute('CREATE TABLE IF NOT EXISTS stamp (source TEXT PRIMARY KEY) WITHOUT ROWID')
                db.execute('INSERT OR IGNORE INTO stamp VALUES (?)',(dice,))
                if db.execute('SELECT source FROM stamp').fetchall()!=[(dice,)]:raise ValueError('混入不同物理版本')
                db.execute('CREATE TABLE IF NOT EXISTS dice (h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID')
                db.execute('CREATE TABLE IF NOT EXISTS scanned (path TEXT PRIMARY KEY, mtime INTEGER, size INTEGER) WITHOUT ROWID')
            for file in files:
                st=file.stat();signature=(st.st_mtime_ns,st.st_size)
                if db.execute('SELECT mtime,size FROM scanned WHERE path=?',(file.name,)).fetchone()==signature:continue
                db.execute('ATTACH DATABASE ? AS X',(file.resolve().as_uri()+'?mode=ro',))
                try:
                    if not db.execute("SELECT 1 FROM X.sqlite_master WHERE type='table' AND name='dice'").fetchone():continue
                    with db:
                        # The source hash covers complete target, event list, sample
                        # count and seed. Independently reject any overlapping hash
                        # that recovered a different result on another class.
                        if db.execute('SELECT 1 FROM X.dice s JOIN main.dice m ON s.h=m.h WHERE s.v<>m.v LIMIT 1').fetchone():
                            raise ValueError(('相同骰核与物理事件出现不同结果',file))
                        count=db.execute('SELECT count(*) FROM X.dice').fetchone()[0]
                        cur=db.execute('INSERT OR IGNORE INTO main.dice SELECT h,v FROM X.dice')
                        additions+=cur.rowcount;paired+=count-cur.rowcount
                        db.execute('INSERT OR REPLACE INTO scanned VALUES (?,?,?)',(file.name,*signature))
                finally:db.execute('DETACH DATABASE X')
        finally:db.close()
    return additions,paired


if __name__=='__main__':
    from official_damage_barbs_kernel import program
    from official_damage_barbs_extension import combined
    p=argparse.ArgumentParser();p.add_argument('--watch',action='store_true');a=p.parse_args()
    while True:
        for physics in (program()[1],combined()[1]):print(physics[:16],collect(physics),flush=True)
        if not a.watch:break
        time.sleep(300)
