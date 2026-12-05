"""Import the last measured editions as numeric witnesses for migration, never as grades to average."""
from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path

from .scale import Calibration, DisplayBands
from .storage import NOTES, ROOT, checksum, csv_rows, new_database, read_only


SCHEMA = '''
CREATE TABLE provenance(key TEXT PRIMARY KEY, location TEXT NOT NULL, sha256 TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE subject(
    id INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, identity_key TEXT NOT NULL,
    class_name TEXT NOT NULL, en TEXT NOT NULL, zh TEXT NOT NULL, source TEXT NOT NULL,
    shelf TEXT NOT NULL, category TEXT NOT NULL, kind TEXT NOT NULL, level_limit INTEGER NOT NULL,
    CHECK(kind IN ('base','subclass','comparison','build')), CHECK(level_limit BETWEEN 1 AND 20)
);
CREATE INDEX subject_identity ON subject(identity_key,shelf);
CREATE TABLE calibration(tier INTEGER PRIMARY KEY, net_center REAL NOT NULL, index_center REAL NOT NULL, slope REAL NOT NULL);
CREATE TABLE tier(
    subject INTEGER NOT NULL REFERENCES subject(id), tier INTEGER NOT NULL, levels INTEGER NOT NULL,
    original_environment TEXT NOT NULL, PRIMARY KEY(subject,tier)
) WITHOUT ROWID;
CREATE TABLE witness(
    subject INTEGER NOT NULL, tier INTEGER NOT NULL, environment TEXT NOT NULL,
    mixed_net_pp REAL NOT NULL, bard_net_pp REAL NOT NULL, cap_start REAL NOT NULL,
    published_score REAL NOT NULL, PRIMARY KEY(subject,tier,environment),
    FOREIGN KEY(subject,tier) REFERENCES tier(subject,tier)
) WITHOUT ROWID;
CREATE TABLE historic_component(
    subject INTEGER NOT NULL, tier INTEGER NOT NULL, environment TEXT NOT NULL,
    component TEXT NOT NULL, mixed_contribution_pp REAL NOT NULL, bard_contribution_pp REAL NOT NULL,
    PRIMARY KEY(subject,tier,environment,component), FOREIGN KEY(subject,tier) REFERENCES tier(subject,tier)
) WITHOUT ROWID;
'''

ENV = {'标准':'standard','设定加权':'setting'}
BOOKS = {'同书与必要依赖':'same','关联书对照':'related'}


def public(output_dir: Path, snapshot: Path = NOTES / 'overall-score-preview') -> dict:
    proof_file = snapshot / 'personal-score-run.json'
    proof = json.loads(proof_file.read_text('utf8'))
    for name, expected in proof['files'].items():
        if checksum(snapshot / name) != expected:
            raise ValueError(('prior score edition is incomplete',name))
    curve_file = NOTES.parent / 'tier-adventure-days/field-trial/conversion.csv'
    identities_file = NOTES / 'identities.csv'
    if checksum(curve_file) != proof['scale']:
        raise ValueError('the calibration does not match the signed score edition')
    identities = {r['身份']:r for r in csv_rows(identities_file)}
    scores = list(csv_rows(snapshot / 'scores.csv'))
    grouped = defaultdict(list)
    for row in scores:
        grouped[row['身份']].append(row)
    ids = {k:i for i,k in enumerate(sorted(grouped),1)}
    bands = DisplayBands.existing()
    curves = {int(r['Tier']):Calibration(*(float(r[n]) for n in ('净增中心pp','档序中心','每pp斜率')))
              for r in csv_rows(curve_file)}
    path = output_dir / 'baseline.sqlite3'
    with new_database(path, SCHEMA) as db:
        for key, file in [('manifest',proof_file),('subjects',identities_file),('scale',curve_file),
                          ('scores',snapshot/'scores.csv'),('joint-contributions',snapshot/'components.csv.gz')]:
            location=file.relative_to(ROOT).as_posix() if file.is_relative_to(ROOT) else 'input/'+file.name
            db.execute('INSERT INTO provenance VALUES (?,?,?)', (key,location,checksum(file)))
        db.executemany('INSERT INTO calibration VALUES(?,?,?,?)',
                       [(t,c.net_center,c.index_center,c.slope) for t,c in curves.items()])
        for key, entries in grouped.items():
            row = entries[0]
            shelf = BOOKS[row['书目条件']]
            identity = key.removesuffix(' [关联出版物]') if shelf == 'related' else key
            subject = identities[identity]
            kind = 'base' if identity==subject['本职'] or identity.startswith('base:') else 'subclass'
            db.execute('INSERT INTO subject VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                       (ids[key],key,identity,subject['本职'],subject['名称'],subject['中文'] or subject['名称'],
                        subject['来源'],shelf,subject['范围'],kind,int(subject['截止级'])))
            db.executemany('INSERT INTO tier VALUES(?,?,?,?)',
                           [(ids[key],int(r['Tier']),int(r['本阶出版等级数']),ENV[r['主版本']]) for r in entries])
        sums = defaultdict(lambda:[0.,0.])
        for r in csv_rows(snapshot / 'components.csv.gz'):
            key = ids[r['身份']],int(r['Tier']),ENV[r['环境']]
            pair = float(r['混合贡献pp']),float(r['诗人贡献pp'])
            db.execute('INSERT INTO historic_component VALUES(?,?,?,?,?,?)', (*key,r['模块'],*pair))
            for i in (0,1):sums[key][i]+=pair[i]
        for r in scores:
            t=int(r['Tier']); sid=ids[r['身份']]
            for label,env in ENV.items():
                pair=sums[sid,t,env]
                cap=bands.archived_cap_start(r['标准资格上限' if env=='standard' else '设定资格上限'])
                old=float(r[label+'分']); curve=curves[t]
                _, continuous=curve.archived_project(sum(pair)/2,cap)
                if curve.archived_presentation(continuous,cap)!=old:
                    raise ValueError(('failed numeric baseline',r['身份'],t,env,old,continuous))
                db.execute('INSERT INTO witness VALUES(?,?,?,?,?,?,?)',(sid,t,env,*pair,cap,old))
    stats=verify(output_dir)
    if stats['primary_tiers']!=proof['canonical_tiers'] or stats['all_tiers']!=proof['all_book_tiers']:
        raise ValueError(('imported tier coverage',stats))
    return stats


def verify(output_dir: Path) -> dict:
    db=read_only(output_dir/'baseline.sqlite3')
    try:
        tiers=db.execute("SELECT count(*),sum(s.shelf='same') FROM tier t JOIN subject s ON s.id=t.subject").fetchone()
        n=db.execute('SELECT count(*) FROM witness').fetchone()[0]
        if n != 2*tiers[0]:raise ValueError('missing baseline environment')
        return {'subjects':db.execute('SELECT count(*) FROM subject').fetchone()[0],
                'primary_tiers':tiers[1],'all_tiers':tiers[0],'paired_environments':n}
    finally:db.close()
