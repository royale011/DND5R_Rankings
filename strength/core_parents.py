"""Project the 13 complete official parents as soon as all of their actual comparison parties have signed."""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import json
from collections import defaultdict

from . import baseline,basis
from .damage.score import _terms
from .function import FunctionStore
from .report import CORE
from .scoring import Scores
from .bands import band
from .percentiles import displayed_position
from .score_tables import csv_bytes
from .storage import atomic_bytes,checksum,csv_rows,new_database,read_only,write_json


class SignedBaseResults:
    """The score reader can use the certified fixed-card export even on a host without all other careers."""
    def __init__(self, db, stage, proof):
        self.by_level=defaultdict(dict)
        ids={(r['identity'],r['level'],r['lane']):(r['who'],r['cell']) for r in db.execute(
            "SELECT i.identity,i.id AS who,c.id AS cell,c.level,c.lane FROM identity i JOIN cell c ON c.who=i.id WHERE i.shelf='same'")
            if r['identity'] in CORE}
        for row in csv_rows(stage/'damage-13-base-personal.csv.gz'):
            lv=int(row['level']);lane=row['lane'];who,cell=ids[row['identity'],lv,lane]
            self.by_level[who,lv][lane]={**row,'cell':cell,'evidence':proof,'method':'signed 13-base fixed-card reconstruction'}

    def person(self, who, level):
        return self.by_level[who,level]


def build(stage: Path, output: Path, gate_file: Path, gate_proof: Path):
    if output.resolve()==stage.resolve():
        raise ValueError('The completed parents need their own scoped directory')
    certification=json.loads(gate_proof.read_text('utf8'))
    if certification.get('complete') is not True:
        raise ValueError('The 13-parent qualification bank is incomplete')
    ready=stage/'damage-13-base-ready.json'
    signed=json.loads(ready.read_text('utf8'))
    from .damage.store import digest
    edition=digest(('strength-damage/v1','v2.41.4',{'resources':[],'scenes':[]}))
    if signed.get('edition')!=edition:
        raise ValueError('The 13-parent damage record uses a different edition')
    from .function.base_gate_inputs import read as check_fixed_inputs
    _,inputs=check_fixed_inputs(stage,edition)
    for field,value in {'base_input_receipt_sha256':checksum(ready),'function_current_sha256':checksum(stage/'function-current.sqlite3'),
                        'gate_db_sha256':checksum(gate_file),'damage_edition':edition}.items():
        if certification.get(field)!=value:raise ValueError(('Parent qualification is from another numeric edition',field))
    with closing(read_only(gate_file)) as db:
        gates={(r['who'],r['tier'],r['environment']):(r['cap_start_score'],json.loads(r['record'])) for r in db.execute('SELECT * FROM gate_tier') if r['who'] in CORE}
    if len(gates)!=len(CORE)*4*2 or any(not data[1] for data in gates.values()):
        raise ValueError('Each class requires eight evidenced qualification values')

    with closing(read_only(stage/'baseline.sqlite3')) as old,new_database(output/'baseline.sqlite3',baseline.SCHEMA) as new:
        new.executemany('INSERT INTO calibration VALUES(?,?,?,?)',old.execute('SELECT * FROM calibration'))
        for key in CORE:
            actor=old.execute('SELECT * FROM subject WHERE key=? AND kind=? AND shelf=?',(key,'base','same')).fetchone()
            if not actor or actor['level_limit']!=20:raise ValueError(('Incomplete core parent',key))
            new.execute('INSERT INTO subject VALUES(?,?,?,?,?,?,?,?,?,?,?)',tuple(actor))
            for name,columns in (('tier',4),('witness',7)):
                new.executemany(f"INSERT INTO {name} VALUES({','.join('?' for _ in range(columns))})",
                                old.execute('SELECT * FROM '+name+' WHERE subject=?',(actor['id'],)))
        for key,file in (('parent-damage',ready),('parent-gates',gate_file),('qualification-check',gate_proof)):
            new.execute('INSERT INTO provenance VALUES(?,?,?)',(key,file.name,checksum(file)))
    with FunctionStore(stage) as f,closing(read_only(stage/'damage.sqlite3')) as d:
        packet=SignedBaseResults(d,stage,inputs['base_personal_sha256'])
        def terms(who,lv,env,team,shelf):
            return [*f.current_score_terms(who,lv,env,team,shelf=shelf),*_terms(d,who,lv,env,team,shelf,overlay=packet)]
        counts=basis.build(output,providers=terms,gate_provider=lambda k,t,env,shelf:gates[k,t,env])
    scores=Scores(output)
    results=scores.evaluate()
    if len(results)!=52 or counts['level_team_environments']!=1040:
        raise ValueError('Wrong 13-parent coverage')
    head=['本职','英文名']
    for t in range(1,5):head.extend([f'T{t}综合档位',f'T{t}综合分',f'T{t}官方同阶 P'])
    rows=[]
    for k in sorted(CORE):
        row=[scores.by_key[k].zh,k]
        for t in range(1,5):
            result=results[k,t].primary
            row.extend([band(t,result.continuous),f'{result.displayed_score:.3f}',displayed_position(t,result.continuous)])
        rows.append(row)
    atomic_bytes(output/'13个基础职业.csv',csv_bytes(head,rows))
    scope_rows=[r for r in csv_rows(stage/'public-scope.csv') if r['identity'] in CORE and r['status']=='included']
    if len(scope_rows)!=len(CORE):raise ValueError('Core readiness needs 13 admitted publication identities')
    fields=tuple(scope_rows[0])
    atomic_bytes(output/'public-scope.csv',csv_bytes(fields,([r[n] for n in fields] for r in scope_rows)))
    matrix_sha=checksum(scores.path)
    receipt={'complete':True,'version':'core-parents-'+matrix_sha[:16],'kind':'verified-parent-slice',
             'subjects':list(CORE),'numeric_stages':52,'level_team_environments':1040,'qualified_environment_stages':len(gates),
             'matrix_sha256':matrix_sha,'roster_sha256':checksum(output/'baseline.sqlite3'),'dpr_receipt_sha256':checksum(ready),
             'function_current_sha256':checksum(stage/'function-current.sqlite3'),'gate_receipt_sha256':checksum(gate_proof),
             'score_table_sha256':checksum(output/'13个基础职业.csv'),'scope_sha256':checksum(output/'public-scope.csv')}
    write_json(output/'core-ready.json',receipt)
    return receipt


def publish(folder, storage):
    from .release import publish as seal
    proof=json.loads((folder/'core-ready.json').read_text('utf8'))
    for field,name in (('matrix_sha256','score-basis.sqlite3'),('roster_sha256','baseline.sqlite3'),
                       ('score_table_sha256','13个基础职业.csv'),('scope_sha256','public-scope.csv')):
        if proof[field]!=checksum(folder/name):raise ValueError(('Inconsistent parent slice',name))
    version=proof['version']
    seal(folder,version,root=storage,names=('baseline.sqlite3','score-basis.sqlite3','core-ready.json','public-scope.csv','13个基础职业.csv'),
         verification=proof,activate=False)
    view=storage/'score-tables'/version
    atomic_bytes(view/'13个基础职业.csv',(folder/'13个基础职业.csv').read_bytes())
    write_json(view/'core-ready.json',proof)
    return view
