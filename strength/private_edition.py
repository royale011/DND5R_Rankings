"""Combine the current measured parent with the private, independently measured same-world subclass contrast."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
import hashlib
import json
import math
from pathlib import Path

from . import private_terms
from .basis import pack, unpack
from .contracts import TEAMS, tier
from .report import CORE
from .scale import Calibration
from .scoring import Scores
from .storage import ROOT,checksum, new_database, read_only, write_json


LIMITS = '''
CREATE TABLE stage(subject TEXT,tier INTEGER,cap_start_score REAL NOT NULL,evidence TEXT NOT NULL,
    PRIMARY KEY(subject,tier)) WITHOUT ROWID;
CREATE TABLE parent_stage(class_name TEXT,tier INTEGER,cap_start_score REAL NOT NULL,display_score REAL NOT NULL,
    PRIMARY KEY(class_name,tier)) WITHOUT ROWID;
'''


def selected(folder, *, original=False):
    pointer=folder/'private-current.json'
    if original or not pointer.is_file():
        return folder/'private-basis.sqlite3',folder/'private.sqlite3','private-vectors-v1'
    spec=json.loads(pointer.read_text('utf8'))
    for key in ('basis','limits'):
        name=spec[key]
        if Path(name).name!=name or '/' in name or '\\' in name or not name.endswith('.sqlite3'):
            raise ValueError(('Invalid private edition file',name))
    return folder/spec['basis'],folder/spec['limits'],spec['edition']


def update(folder, public, measurements=None):
    from .formal_private import private_path
    folder=private_path(folder)
    home=(ROOT/'homebrews').resolve()
    old_pointer=folder/'private-current.json'
    predecessor=json.loads(old_pointer.read_bytes()) if old_pointer.is_file() else {}
    default=home/predecessor['contrast_file'] if predecessor.get('contrast_file') else folder/'private-updated-contrasts.sqlite3'
    measured=private_path(measurements or default)
    witness=json.loads(measured.with_suffix('.json').read_text('utf8'))
    if witness.get('complete') is not True or witness.get('sha256')!=checksum(measured):
        raise ValueError('Private same-world changes have not been certified')
    plan_file=measured.parent/'choice-edition.json'
    choice_plan=None
    if plan_file.is_file():
        choice_plan=json.loads(plan_file.read_bytes())
        if choice_plan.get('schema')!=1:raise ValueError('Unsupported private choice revision')
        if predecessor.get('choice_plan'):
            prior_plan_file=private_path(home/predecessor['choice_plan'])
            if checksum(prior_plan_file)!=predecessor['choice_plan_sha256']:raise ValueError('The preceding private menu specification changed')
            prior_plan=json.loads(prior_plan_file.read_bytes())
            missing_rules=set(prior_plan.get('sources',{}))-set(choice_plan.get('sources',{}))
            missing_menus=set(prior_plan.get('replacement_menus',{}))-set(choice_plan.get('replacement_menus',{}))
            if missing_menus and prior_plan.get('base_cards')!=choice_plan.get('base_cards'):
                raise ValueError(('Source-specific prepared cards need confirmation under the changed common card bank',sorted(missing_menus)))
            if missing_rules or missing_menus:
                choice_plan['sources']=prior_plan.get('sources',{})|choice_plan.get('sources',{})
                choice_plan['replacement_menus']=prior_plan.get('replacement_menus',{})|choice_plan.get('replacement_menus',{})
                token=hashlib.sha256(json.dumps(choice_plan,ensure_ascii=False,sort_keys=True).encode()).hexdigest()
                plan_file=folder/'choice-plans'/(token+'.json')
                write_json(plan_file,choice_plan)
        with closing(read_only(folder/'editorial.sqlite3')) as registry:
            for key,item in choice_plan['sources'].items():
                row=registry.execute('SELECT path FROM rule_source WHERE subject=?',(key,)).fetchone()
                if row is None or checksum(private_path(home/row['path']))!=item['sha256']:
                    raise ValueError(('Current manuscript changed during recalculation',key))
    manifest=public/'release.json'
    if manifest.is_file():
        publication=json.loads(manifest.read_text('utf8'))
    else:
        publication=json.loads((public/'core-ready.json').read_text('utf8'))
        if (publication.get('kind')!='verified-parent-slice' or publication.get('complete') is not True or
            set(publication.get('subjects',[]))!=set(CORE) or publication.get('matrix_sha256')!=checksum(public/'score-basis.sqlite3') or
            publication.get('roster_sha256')!=checksum(public/'baseline.sqlite3')):
            raise ValueError('A verified official parent slice is required')
    if publication.get('verification',{}).get('kind')=='historical-migration':
        raise ValueError('The current parent bank is required to update a private edition')
    matrix=Scores(public)
    parent_sha=checksum(matrix.path)
    from tools.ranking_scale import SCORE_VERSION
    from .percentiles import REFERENCE_ID,REFERENCE_FILE
    inputs=SCORE_VERSION+'\0'+REFERENCE_ID+'\0'+parent_sha+witness['sha256']+checksum(folder/'private-basis.sqlite3')
    if choice_plan is not None:inputs+=checksum(plan_file)
    fingerprint=hashlib.sha256(inputs.encode()).hexdigest()[:20]
    edition='private-'+fingerprint
    if predecessor.get('edition')==edition:
        for key in ('basis','limits','choices'):
            if key in predecessor and checksum(private_path(folder/predecessor[key]))!=predecessor[key+'_sha256']:
                raise ValueError(('Restore the signed private shard before reusing this edition',key))
        return predecessor
    output=folder/(edition+'-basis.sqlite3')
    limits=folder/(edition+'-limits.sqlite3')
    parents={s.zh:s for s in matrix.subjects.values() if s.key in CORE}
    projected=matrix.evaluate()
    basis_count=0
    changed_count=0
    max_prior_error=0.
    with closing(read_only(measured)) as data, closing(read_only(folder/'private.sqlite3')) as raw, closing(read_only(folder/'private-basis.sqlite3')) as old:
        classes={r['key']:r['class_name'] for r in raw.execute('SELECT key,class_name FROM subject')}
        for r in raw.execute('SELECT * FROM calibration'):
            curve=Calibration(r['net_center'],r['index_center'],r['slope'])
            if curve!=matrix.curves[r['tier']]:
                raise ValueError(('Different score calibration between editions',r['tier']))
        coverage={(r['subject'],r['level'],r['domain']) for r in data.execute('SELECT * FROM coverage') if r['evidence']}
        with new_database(output,private_terms.SCHEMA,page_size=16384) as db:
            terms=defaultdict(list)
            for r in old.execute('SELECT * FROM coordinate ORDER BY tier,slot'):
                terms[r['tier']].append(r['term'])
                db.execute('INSERT INTO coordinate VALUES(?,?,?,?,?,?,?)',tuple(r))
            for r in old.execute('SELECT * FROM points ORDER BY subject,level,team'):
                key,lv,j=r['subject'],r['level'],r['team']
                for domain in ('days','field','control','damage'):
                    if (key,lv,domain) not in coverage:raise ValueError(('Unverified private task family',key,lv,domain))
                p=parents[classes[key]]
                common={t.term_id:t.raw_seat_pp for t in matrix.level_terms(p.key,lv,'standard',TEAMS[j])}
                names=terms[tier(lv)]
                if set(common)!=set(names):raise ValueError(('Different public/private task definitions',key,lv))
                before=unpack(r['values_f64le'])
                anchor=unpack(r['parent_f64le'])
                paired={n:v-b for n,v,b in zip(names,before,anchor,strict=True)}
                for delta in data.execute('SELECT * FROM contrast WHERE subject=? AND level=? AND team=?',(key,lv,j)):
                    term=delta['term']
                    if not delta['evidence'] or term not in paired or not math.isfinite(delta['current_delta']):
                        raise ValueError(('Missing paired contrast or evidence',key,lv,j,term))
                    err=abs(paired[term]-delta['prior_delta'])
                    max_prior_error=max(max_prior_error,err)
                    if err>1e-7:raise ValueError(('Prior contrast does not identify this private task',key,lv,j,term,err))
                    paired[term]=delta['current_delta'];changed_count+=1
                db.execute('INSERT INTO points VALUES(?,?,?,?,?)',
                           (key,lv,j,pack([common[n]+paired[n] for n in names]),pack([common[n] for n in names])))
                basis_count+=1
        qualified={(r['subject'],r['tier']):r for r in data.execute('SELECT * FROM qualification')}
        needed={(r['subject'],r['tier']) for r in raw.execute('SELECT subject,tier FROM stage')}
        if set(qualified)!=needed:raise ValueError('Private qualification coverage differs from the measured stage roster')
        with new_database(limits,LIMITS) as db:
            for (k,t),g in qualified.items():
                if not g['evidence'] or not 0<=g['cap_start_score']<70:raise ValueError(('Private qualification',k,t))
                db.execute('INSERT INTO stage VALUES(?,?,?,?)',(k,t,g['cap_start_score'],g['evidence']))
            for cls in set(classes.values()):
                for t in range(1,5):
                    result=projected[parents[cls].key,t]
                    endpoint=result.primary if result.primary.environment=='standard' else result.alternate
                    db.execute('INSERT INTO parent_stage VALUES(?,?,?,?)',(cls,t,endpoint.cap_start,endpoint.displayed_score))
    receipt={'edition':edition,'score_format':SCORE_VERSION,'percentile_reference':REFERENCE_ID,
             'percentile_reference_sha256':checksum(REFERENCE_FILE),
             'public_parent_edition':publication['version'],'parent_basis_sha256':parent_sha,
             'paired_changes_sha256':witness['sha256'],'contrast_file':measured.relative_to(home).as_posix(),
             'basis':output.name,'basis_sha256':checksum(output),
             'limits':limits.name,'limits_sha256':checksum(limits),'private_level_teams':basis_count,
             'updated_contrasts':changed_count,'largest_prior_contrast_error_pp':max_prior_error}
    if choice_plan is not None:
        from .private_choices import build as index_choices
        chosen=folder/(edition+'-choices.sqlite3')
        receipt['choice_counts']=index_choices(folder,plan=choice_plan,target=chosen)
        receipt.update(choices=chosen.name,choices_sha256=checksum(chosen),choice_plan=plan_file.relative_to(home).as_posix(),
                       choice_plan_sha256=checksum(plan_file),
                       source_revisions={k:v['sha256'] for k,v in choice_plan['sources'].items()})
    write_json(folder/'private-current.json',receipt)
    return receipt
