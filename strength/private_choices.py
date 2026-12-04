"""Index the personal manuscripts' printed permissions, actual prepared menus and derived statistics."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from pathlib import Path
import gzip
import hashlib
import json
import math
import runpy
import zlib

from .private_archive import TRIAL
from .resources.schema import resource_id
from .storage import PRIVATE, ROOT, checksum, new_database, read_only


SCHEMA = '''
CREATE TABLE origin(id INTEGER PRIMARY KEY,path TEXT UNIQUE NOT NULL,sha256 TEXT NOT NULL);
CREATE TABLE feature(subject TEXT,acquired INTEGER,name TEXT,source INTEGER REFERENCES origin,source_line INTEGER,
    PRIMARY KEY(subject,acquired,source_line)) WITHOUT ROWID;
CREATE TABLE permission(subject TEXT,mode TEXT,acquired INTEGER,spell_id TEXT,name TEXT,rule_source INTEGER REFERENCES origin,
    PRIMARY KEY(subject,mode,acquired,spell_id)) WITHOUT ROWID;
CREATE TABLE feature_rule(subject TEXT,name TEXT,acquired INTEGER,effect TEXT,conditions TEXT,operands TEXT,
    source INTEGER REFERENCES origin,source_line INTEGER,PRIMARY KEY(subject,name,effect)) WITHOUT ROWID;
CREATE TABLE card(id INTEGER PRIMARY KEY,digest TEXT UNIQUE NOT NULL,class_name TEXT,body BLOB NOT NULL);
CREATE TABLE operand(card INTEGER REFERENCES card,term TEXT,unit TEXT,value REAL NOT NULL,
    PRIMARY KEY(card,term)) WITHOUT ROWID;
CREATE TABLE selection(card INTEGER REFERENCES card,relation TEXT,kind TEXT,name TEXT,resource_id TEXT,
    PRIMARY KEY(card,relation,kind,name)) WITHOUT ROWID;
CREATE INDEX candidates ON selection(kind,name,card);
CREATE TABLE menu(subject TEXT,level INTEGER,window INTEGER,stock INTEGER,offer INTEGER,share REAL CHECK(share>=0),
    stock_share REAL CHECK(stock_share>=0),source INTEGER REFERENCES origin,
    PRIMARY KEY(subject,level,window,stock,offer)) WITHOUT ROWID;
CREATE TABLE alternative(subject TEXT,level INTEGER,window INTEGER,stock INTEGER,offer INTEGER,card INTEGER REFERENCES card,
    PRIMARY KEY(subject,level,window,stock,offer,card),
    FOREIGN KEY(subject,level,window,stock,offer) REFERENCES menu) WITHOUT ROWID;
'''

ATTRS = ('str', 'dex', 'con', 'int', 'wis', 'cha')
SKILLS = ('Athletics', 'Stealth', 'Tools', 'Investigation', 'Arcana', 'Perception', 'Survival',
          'Insight', 'Persuasion', 'Deception', 'Intimidation', 'Nature', 'Medicine')


def build(folder=PRIVATE, source=TRIAL, *, plan=None, target=None):
    from .formal_private import private_path
    folder=private_path(folder)
    plan=plan or {}
    home=ROOT/'homebrews'
    def named(path):
        return private_path(home/path)
    cache = source / '.cache'
    printed = runpy.run_path(str(source / 'catalogue.py'))
    sheets = printed['CAT']
    locks = json.loads((source / 'source-lock.json').read_text('utf8'))['sources']
    base_cards=named(plan['base_cards']) if 'base_cards' in plan else cache
    world_file=base_cards/'world.json.gz'
    world = json.loads(gzip.decompress(world_file.read_bytes()))
    spells = world['spells']
    history_file=folder/'source-history.json'
    history=json.loads(history_file.read_bytes()) if history_file.is_file() else {}
    revised=plan.get('sources',{})
    replacements={k:named(v) for k,v in plan.get('replacement_menus',{}).items()}
    number = 0
    alternatives = 0
    offers = 0
    seen = {}
    with new_database(private_path(target or folder/'private-choices.sqlite3'), SCHEMA) as db:
        def origin(p):
            loc = p.resolve().relative_to(ROOT.resolve()).as_posix()
            found = db.execute('SELECT id FROM origin WHERE path=?', (loc,)).fetchone()
            if found:
                return found[0]
            return db.execute('INSERT INTO origin(path,sha256) VALUES(?,?)', (loc, checksum(p))).lastrowid

        def spell_id(name):
            published = spells.get(name, {}).get('source')
            return resource_id('spell', published, name) if published else None

        origin(source / 'catalogue.py')
        origin(world_file)
        for key, sheet in sheets.items():
            config=revised.get(key,{})
            expected=config.get('sha256',locks[key])
            path = named(sheet['file'])
            if checksum(path)!=expected and not config and expected in history:path=named(history[expected])
            if checksum(path)!=expected:raise ValueError(('Private rule manuscript changed',key))
            book = origin(path)
            db.executemany('INSERT INTO feature VALUES(?,?,?,?,?)',
                           ((key, lv, name, book, line) for lv, line, name in config.get('features',sheet['features'])))
            for rule in config.get('rules',()):
                db.execute('INSERT INTO feature_rule VALUES(?,?,?,?,?,?,?,?)',
                           (key,rule['name'],rule['level'],rule['effect'],json.dumps(rule['conditions'],ensure_ascii=False),
                            json.dumps(rule['operands'],ensure_ascii=False),book,rule['line']))
            by_mode = defaultdict(set)
            for level in range(1, 21):
                for mode in printed['modes'](key, level):
                    allowed = printed['grants'](key, level, mode)
                    for name in sorted(allowed - by_mode[mode]):
                        rid = spell_id(name)
                        if not rid:
                            raise ValueError(('Granted spell has no source in the fixed magic rules', key, name))
                        db.execute('INSERT INTO permission VALUES(?,?,?,?,?,?)', (key, mode, level, rid, name, book))
                    by_mode[mode] = set(allowed)

        def card(raw):
            body = json.dumps(raw, sort_keys=True, ensure_ascii=False, allow_nan=False,
                              separators=(',', ':')).encode('utf8')
            sig = hashlib.sha256(body).hexdigest()
            if sig in seen:
                return seen[sig]
            cid = db.execute('INSERT INTO card(digest,class_name,body) VALUES(?,?,?)',
                             (sig, raw['cls'], zlib.compress(body, 3))).lastrowid
            seen[sig] = cid
            for key, desc, unit in (('ac', 'armor_class', 'AC'), ('hp', 'hit_points', 'HP'),
                                    ('dc', 'save_dc', 'DC'), ('speed', 'movement', 'feet'), ('atts', 'weapon_attacks', 'count'),
                                    ('pb', 'proficiency_bonus', 'modifier'), ('prepCapacity', 'occupied_preparations', 'count')):
                if raw.get(key) is not None:
                    db.execute('INSERT INTO operand VALUES(?,?,?,?)', (cid, desc, unit, raw[key]))
            for field, names in (('stat', ATTRS), ('save', ATTRS), ('skills', SKILLS)):
                for name, val in zip(names, raw[field], strict=True):
                    db.execute('INSERT INTO operand VALUES(?,?,?,?)', (cid, field + '.' + name, 'modifier', val))
            for i, slots in enumerate(raw.get('slots', []), 1):
                db.execute('INSERT INTO operand VALUES(?,?,?,?)', (cid, f'slots.{i}', 'count', slots))
            for field, relation, kind in (('trained','proficient','skill'), ('gear','equipped','item'),
                                         ('known','available_on_card','spell'), ('hbSpells','subclass_grant','spell'),
                                         ('releasable','replaceable_preparation','spell'), ('free','free_use','spell')):
                for value in raw.get(field, ()):
                    if not isinstance(value, str):
                        raise ValueError(('Unexpected private sheet selection', field, value))
                    db.execute('INSERT OR IGNORE INTO selection VALUES(?,?,?,?,?)',
                               (cid, relation, kind, value, spell_id(value) if kind == 'spell' else None))
            return cid

        for level in range(1, 21):
            path = base_cards / f'level-{level}.json.gz'
            sheet = json.loads(gzip.decompress(path.read_bytes()))
            src = origin(path)
            if sheet['lv'] != level or not math.isclose(sum(sheet['gearWeights']), 1, abs_tol=1e-10):
                raise ValueError(('Invalid private inventory', level))
            alternatives_by_family={}
            for subject, directory in replacements.items():
                alt_path=directory/f'level-{level}.json.gz'
                alternative=json.loads(gzip.decompress(alt_path.read_bytes()))
                if alternative['lv']!=level or alternative['gearWeights']!=sheet['gearWeights'] or subject not in sheet['families']:
                    raise ValueError(('Mismatched private replacement menu',subject,level))
                alternatives_by_family[subject]=alternative,origin(alt_path)
            used={i for subject,windows in sheet['families'].items() if subject not in replacements for stocks in windows
                  for menus in stocks for indices,_ in menus for i in indices}
            cards = {i:card(sheet['profiles'][i]) for i in sorted(used)}
            for subject, windows in sheet['families'].items():
                card_ids,menu_origin=cards,src
                if subject in alternatives_by_family:
                    replacement,menu_origin=alternatives_by_family[subject]
                    windows=replacement['families'][subject]
                    used={i for stocks in windows for menus in stocks for indices,_ in menus for i in indices}
                    card_ids={i:card(replacement['profiles'][i]) for i in sorted(used)}
                for w, stocks in enumerate(windows):
                    for k, menus in enumerate(stocks):
                        if not math.isclose(sum(share for _, share in menus), 1, abs_tol=1e-9):
                            raise ValueError(('Private prepared offers do not sum to one', subject, level, w, k))
                        for offer, (indices, share) in enumerate(menus):
                            coord = subject, level, w, k, offer
                            db.execute('INSERT INTO menu VALUES(?,?,?,?,?,?,?,?)', (*coord, share, sheet['gearWeights'][k], menu_origin))
                            selected = {card_ids[i] for i in indices}
                            if not selected:
                                raise ValueError(('Empty private preparation offer', coord))
                            db.executemany('INSERT INTO alternative VALUES(?,?,?,?,?,?)', ((*coord, cid) for cid in sorted(selected)))
                            offers += 1
                            alternatives += len(selected)
            number += len(sheet['profiles'])
    return {'manuscripts': len(sheets), 'frozen_input_cards':number,'base_packet_rows_read': number, 'distinct_cards': len(seen),
            'offers': offers, 'legal_alternatives_in_offers': alternatives}


def choices(folder, subject, level, window, stock):
    pointer=folder/'private-current.json'
    entry=json.loads(pointer.read_bytes()) if pointer.is_file() else {}
    name=entry.get('choices','private-choices.sqlite3')
    if Path(name).name!=name or not name.endswith('.sqlite3'):raise ValueError('Invalid private choice-store name')
    with closing(read_only(folder / name)) as db:
        records = []
        access=[]
        optional=[]
        if db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='feature_rule'").fetchone():
            for r in db.execute('SELECT * FROM feature_rule WHERE subject=? AND acquired<=? ORDER BY acquired,source_line',
                                (subject.removeprefix('HB/'),level)):
                conditions=json.loads(r['conditions'])
                rule={**dict(r),'conditions':conditions,'operands':json.loads(r['operands'])}
                if isinstance(conditions,dict) and conditions.get('optional') is True:
                    optional.append(rule)
                else:
                    access.append(rule)
        params = subject, level, window, stock
        for row in db.execute('SELECT * FROM menu WHERE subject=? AND level=? AND window=? AND stock=? ORDER BY offer', params):
            cards = []
            for cid, body in db.execute('SELECT c.id,c.body FROM card c JOIN alternative a ON a.card=c.id WHERE '
                                        'a.subject=? AND a.level=? AND a.window=? AND a.stock=? AND a.offer=? ORDER BY c.id', (*params,row['offer'])):
                cards.append({'profile': json.loads(zlib.decompress(body)),
                              'operands': [dict(r) for r in db.execute('SELECT term,unit,value FROM operand WHERE card=?', (cid,))],
                              'selections': [dict(r) for r in db.execute('SELECT relation,kind,name,resource_id FROM selection WHERE card=?', (cid,))]})
            records.append({'share': row['share'], 'stock_share': row['stock_share'], 'alternatives': cards,
                            'feature_rules':access,'optional_feature_rules':optional})
        if not records:
            raise KeyError(('No measured preparation window', *params))
        return records
