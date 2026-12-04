"""Materialise the numeric task coordinates used by the final score, at level and tier grain."""
from __future__ import annotations

import json
import math
import sqlite3
import struct
from collections import defaultdict
from contextlib import ExitStack, closing, contextmanager
from pathlib import Path

from .contracts import ENVIRONMENTS,GROUP_WEIGHTS,TEAMS,Term,tier
from .storage import new_database,read_only


SCHEMA = '''
CREATE TABLE layout(id INTEGER PRIMARY KEY);
CREATE TABLE coordinate(
    layout INTEGER NOT NULL REFERENCES layout(id), slot INTEGER NOT NULL, term_id TEXT NOT NULL,
    group_id TEXT NOT NULL CHECK(group_id IN ('days','damage','field','control')),
    default_weight REAL NOT NULL CHECK(default_weight>=0),
    PRIMARY KEY(layout,slot), UNIQUE(layout,term_id)
) WITHOUT ROWID;
CREATE INDEX coordinate_id ON coordinate(term_id,layout);
CREATE TABLE term_description(term_id TEXT PRIMARY KEY, label TEXT NOT NULL) WITHOUT ROWID;
CREATE TABLE level_basis(
    subject INTEGER NOT NULL, level INTEGER NOT NULL CHECK(level BETWEEN 1 AND 20),
    environment INTEGER NOT NULL CHECK(environment IN (0,1)), team INTEGER NOT NULL CHECK(team IN (0,1)),
    layout INTEGER NOT NULL REFERENCES layout(id), values_f64le BLOB NOT NULL,
    PRIMARY KEY(subject,level,environment,team)
) WITHOUT ROWID;
CREATE TABLE tier_basis(
    subject INTEGER NOT NULL, tier INTEGER NOT NULL CHECK(tier BETWEEN 1 AND 4),
    environment INTEGER NOT NULL CHECK(environment IN (0,1)), team INTEGER NOT NULL CHECK(team IN (0,1)),
    layout INTEGER NOT NULL REFERENCES layout(id), values_f64le BLOB NOT NULL, covered_levels INTEGER NOT NULL,
    PRIMARY KEY(subject,tier,environment,team,layout)
) WITHOUT ROWID;
CREATE TABLE gate(
    subject INTEGER NOT NULL, tier INTEGER NOT NULL, environment INTEGER NOT NULL,
    cap_start_score REAL NOT NULL, evidence TEXT NOT NULL, PRIMARY KEY(subject,tier,environment)
) WITHOUT ROWID;
'''


def pack(values):
    return struct.pack(f'<{len(values)}d',*values)


def unpack(data):
    if len(data)%8:raise ValueError('Truncated numeric vector')
    return struct.unpack(f'<{len(data)//8}d',data)


class Materializer:
    def __init__(self, db: sqlite3.Connection):
        self.db=db
        known=defaultdict(list)
        for lid,key,group,w in db.execute('SELECT layout,term_id,group_id,default_weight FROM coordinate ORDER BY layout,slot'):
            known[lid].append((key,group,w))
        self.layouts={tuple(v):k for k,v in known.items()}
        self.labels={r[0] for r in db.execute('SELECT term_id FROM term_description')}

    def add(self, subject, level, environment, team, observed):
        observed=list(observed)
        for row in observed:
            key=row['term_id'];label=row.get('label') or row.get('task_name')
            if label and key not in self.labels:
                self.db.execute('INSERT INTO term_description VALUES(?,?)',(key,str(label)));self.labels.add(key)
        terms=sorted((Term(r['term_id'],r['group'],float(r['raw_seat_pp']),float(r['default_weight'])) for r in observed),
                     key=lambda r:r.term_id)
        if not terms or len({t.term_id for t in terms})!=len(terms):
            raise ValueError(('missing or repeated score coordinate',subject,level,environment,team))
        signature=tuple((t.term_id,t.group,t.default_weight) for t in terms)
        layout=self.layouts.get(signature)
        if layout is None:
            for group,budget in GROUP_WEIGHTS.items():
                measured=math.fsum(t.default_weight for t in terms if t.group==group)
                if not math.isclose(measured,budget,rel_tol=0,abs_tol=1e-10):
                    raise ValueError(('baseline task weights',subject,level,group,measured,budget))
            layout=max(self.layouts.values(),default=0)+1
            self.layouts[signature]=layout
            self.db.execute('INSERT INTO layout VALUES(?)',(layout,))
            self.db.executemany('INSERT INTO coordinate VALUES(?,?,?,?,?)',
                                ((layout,i,*entry) for i,entry in enumerate(signature)))
        values=tuple(t.raw_seat_pp for t in terms)
        self.db.execute('INSERT OR REPLACE INTO level_basis VALUES(?,?,?,?,?,?)',
                        (subject,level,environment,team,layout,pack(values)))
        return layout,values


@contextmanager
def domain_readers(output_dir, *, current=False):
    from .function import FunctionStore
    from .damage import Reader
    with FunctionStore(output_dir) as functions, Reader(output_dir,edition=None if current else '') as damage:
        yield functions,damage


def score_rows(readers,who,lv,env,team,shelf,*,domains=('function','damage'),current=False):
    functions,damage=readers;out=[]
    if 'function' in domains:
        profile=who+' [关联出版物]' if shelf=='related' else who
        get_terms=functions.current_score_terms if current else functions.score_terms
        out.extend(get_terms(profile,lv,environment=env,team=team))
    if 'damage' in domains:out.extend(damage.score_terms(who,lv,environment=env,team=team,shelf=shelf))
    return out


def build(output_dir: Path, *, providers=None, gate_provider=None, selected=None,
          roster_name='baseline.sqlite3', basis_name='score-basis.sqlite3') -> dict:
    """Compile one release from the two domains. No dice are sampled here."""
    with ExitStack() as stack:
        base=stack.enter_context(closing(read_only(output_dir/roster_name)))
        if providers is None:
            sources=stack.enter_context(domain_readers(output_dir))
            def providers(who,lv,env,team,shelf):
                return score_rows(sources,who,lv,env,team,shelf)
        filename=basis_name if selected is None else Path(basis_name).stem+'-sample.sqlite3'
        db=stack.enter_context(new_database(output_dir/filename,SCHEMA,page_size=16384)); writer=Materializer(db)
        count=0;covered=0
        for subject in base.execute('SELECT * FROM subject ORDER BY id'):
            if selected is not None and subject['key'] not in selected:continue
            sid=subject['id']; natural=subject['identity_key']; shelf=subject['shelf']
            stages={r['tier']:r['levels'] for r in base.execute('SELECT tier,levels FROM tier WHERE subject=?',(sid,))}
            totals=defaultdict(list)
            for lv in range(1,subject['level_limit']+1):
                t=tier(lv)
                for e,env in enumerate(ENVIRONMENTS):
                    for j,team in enumerate(TEAMS):
                        terms=providers(natural,lv,env,team,shelf)
                        layout,values=writer.add(sid,lv,e,j,terms)
                        totals[t,e,j,layout].append(values);count+=1
            for (t,e,j,l),arrays in totals.items():
                vec=tuple(math.fsum(col)/stages[t] for col in zip(*arrays,strict=True))
                db.execute('INSERT INTO tier_basis VALUES(?,?,?,?,?,?,?)',(sid,t,e,j,l,pack(vec),len(arrays)))
            for t in stages:
                for e,env in enumerate(ENVIRONMENTS):
                    if gate_provider:
                        cap,proof=gate_provider(natural,t,env,shelf)
                    else:
                        cap=base.execute('SELECT cap_start FROM witness WHERE subject=? AND tier=? AND environment=?',(sid,t,env)).fetchone()[0]
                        proof={'type':'prior_numeric_gate','subject':natural,'tier':t,'environment':env,'shelf':shelf}
                    db.execute('INSERT INTO gate VALUES(?,?,?,?,?)',(sid,t,e,cap,json.dumps(proof,ensure_ascii=False,separators=(',',':'))))
                covered+=1
        return {'level_team_environments':count,'subject_tiers':covered,'numeric_layouts':len(writer.layouts)}


def refresh(output_dir, targets, *, domains=('function','damage'), destination=None, current=False):
    """Replace selected measured domains in an unpublished staging matrix, in one transaction."""
    if (output_dir/'release.json').exists():raise ValueError('A sealed release is immutable; use a variant or a new stage')
    if not domains or set(domains)-{'function','damage'}:raise ValueError(('unknown domains',domains))
    todo=sorted(set(targets));changed_levels=0
    target_db=destination or output_dir/'score-basis.sqlite3'
    with closing(read_only(output_dir/'baseline.sqlite3')) as base, closing(sqlite3.connect(target_db)) as db, domain_readers(output_dir,current=current) as sources:
        db.execute('PRAGMA foreign_keys=ON');db.execute('BEGIN IMMEDIATE');writer=Materializer(db)
        layouts={v:k for k,v in writer.layouts.items()}
        try:
            for key,t,env in todo:
                subject=base.execute('SELECT * FROM subject WHERE key=?',(key,)).fetchone()
                if not subject:raise KeyError(key)
                entity=subject['id'];e=ENVIRONMENTS.index(env)
                lo=(1,5,11,17)[t-1];hi=min((4,10,16,20)[t-1],subject['level_limit']);n=hi-lo+1
                if n<=0:raise ValueError(('unpublished tier',key,t))
                db.execute('DELETE FROM tier_basis WHERE subject=? AND tier=? AND environment=?',(entity,t,e))
                for j,team in enumerate(TEAMS):
                    sums=defaultdict(list)
                    for lv in range(lo,hi+1):
                        old=db.execute('SELECT layout,values_f64le FROM level_basis WHERE subject=? AND level=? AND environment=? AND team=?',(entity,lv,e,j)).fetchone()
                        if old is None:raise ValueError(('missing prior level vector',key,lv,env,team))
                        keep=[dict(term_id=term,group=g,default_weight=w,raw_seat_pp=value)
                              for (term,g,w),value in zip(layouts[old[0]],unpack(old[1]),strict=True)
                              if ('damage' if g=='damage' else 'function') not in domains]
                        new=score_rows(sources,subject['identity_key'],lv,env,team,subject['shelf'],domains=domains,current=current)
                        layout,raw=writer.add(entity,lv,e,j,[*keep,*new]);sums[layout].append(raw);changed_levels+=1
                    for layout,arrays in sums.items():
                        output=tuple(math.fsum(col)/n for col in zip(*arrays,strict=True))
                        db.execute('INSERT INTO tier_basis VALUES(?,?,?,?,?,?,?)',(entity,t,e,j,layout,pack(output),len(arrays)))
            db.commit()
        except BaseException:
            db.rollback();raise
    return {'tier_environments':len(todo),'updated_level_team_rows':changed_levels,'domains':list(domains)}
