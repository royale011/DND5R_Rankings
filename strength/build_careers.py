"""Use the same calibrated task matrix for attested multiclass careers and keep each variant distinct."""
from __future__ import annotations

from collections import Counter,defaultdict
from contextlib import closing
import json

from . import baseline, basis, build_scope
from .contracts import LEVELS
from .scoring import Scores
from .storage import checksum, new_database, read_only


ROSTER = 'build-roster.sqlite3'
MATRIX = 'build-score-basis.sqlite3'


def roster(folder):
    source = folder / 'review-index.sqlite3'
    rule = '''CREATE TABLE progression(subject INTEGER, level INTEGER, added_class TEXT NOT NULL,
              class_levels TEXT NOT NULL, source_line INTEGER NOT NULL, evidence TEXT NOT NULL,
              FOREIGN KEY(subject) REFERENCES subject(id), PRIMARY KEY(subject,level)) WITHOUT ROWID;
              CREATE TABLE build_variant(subject INTEGER PRIMARY KEY REFERENCES subject(id),
              identity TEXT NOT NULL,variant TEXT NOT NULL,UNIQUE(identity,variant));'''
    with closing(read_only(source)) as ed, closing(read_only(folder / 'baseline.sqlite3')) as base:
        routes = defaultdict(list)
        for row in ed.execute('SELECT * FROM build_level ORDER BY identity,variant,level'):
            routes[row['identity'], row['variant']].append(row)
        expected = {r[0] for r in ed.execute('SELECT identity FROM build')}
        if not expected or {ident for ident, var in routes if var == 'default'} != expected:
            raise ValueError('Every measured build needs its distinct printed default progression')
        with new_database(folder / ROSTER, baseline.SCHEMA + rule) as db:
            db.execute('INSERT INTO provenance VALUES(?,?,?)', ('career', source.name, checksum(source)))
            db.executemany('INSERT INTO calibration VALUES(?,?,?,?)', base.execute('SELECT * FROM calibration'))
            for number, ((ident, variant), rows) in enumerate(routes.items(), 1):
                limit = len(rows)
                if [r['level'] for r in rows] != list(range(1, limit + 1)):
                    raise ValueError(('Noncontiguous advancement', ident, variant))
                title = ident.removeprefix('build:')
                key = ident if variant == 'default' else json.dumps([ident, variant], ensure_ascii=False, separators=(',', ':'))
                shelf = 'same' if variant == 'default' else variant
                db.execute('INSERT INTO subject VALUES(?,?,?,?,?,?,?,?,?,?,?)',
                           (number, key, ident, '构筑', title, title, '具名构筑', shelf, '独立构筑', 'build', limit))
                db.execute('INSERT INTO build_variant VALUES(?,?,?)', (number, ident, variant))
                for r in rows:
                    counts = json.loads(r['class_levels'])
                    if sum(counts.values()) != r['level'] or counts.get(r['added_class'], 0) < 1:
                        raise ValueError(('Illegal class level allocation', ident, variant, r['level']))
                    db.execute('INSERT INTO progression VALUES(?,?,?,?,?,?)',
                               (number, r['level'], r['added_class'], r['class_levels'], r['source_line'], r['basis']))
                for stage, (low, high) in enumerate(LEVELS, 1):
                    if low <= limit:
                        db.execute('INSERT INTO tier VALUES(?,?,?,?)', (number, stage, min(high, limit) - low + 1, 'unmeasured'))
    return sum(map(len, routes.values()))


def build(folder,*,build_dir=None):
    from .damage import Reader
    from .function import FunctionStore
    from .function.base_gate_inputs import read as verify_bases
    from .damage.assignment import policy as damage_policy
    from .storage import write_json
    edition=damage_policy()['edition']
    _,parent_proof=verify_bases(folder,edition)
    roster(folder)
    with FunctionStore(folder) as func, Reader(folder,edition=edition) as damage:
        def terms(identity, level, env, team, shelf):
            variant = 'default' if shelf == 'same' else shelf
            parts = [*func.build_score_terms(identity, variant, level, env, team),
                     *damage.build_score_terms(identity, variant, level, env, team,build_dir=build_dir)]
            if len(parts) != 129:
                raise ValueError(('Missing measured build tasks', identity, variant, level, env, team))
            return parts

        def gate(identity, tier, env, shelf):
            return func.build_gate(identity, 'default' if shelf == 'same' else shelf, tier, env)

        result=basis.build(folder, providers=terms, gate_provider=gate, roster_name=ROSTER, basis_name=MATRIX)
    bank,stages=load(folder, archive=True)
    sources=build_scope.catalog()
    if (result['level_team_environments']!=sum(len(row.classes) for row in sources.values())*4 or
            len(stages)!=len(sources)*4 or set(bank.by_key)!={r.key for r in sources.values()}):
        raise ValueError('Incomplete measured build careers')
    proof={**result,'complete':True,'kind':'independent-named-builds','scores':len(stages),'careers':len(sources),'manuscripts':len({k for k,v in sources}),'damage_edition':edition,
           'parent_evidence':parent_proof,'roster_sha256':checksum(folder/ROSTER),'matrix_sha256':checksum(folder/MATRIX)}
    from .damage.named_rules import PLANS
    from .damage.named_cards import PERSONAL_ARCHIVE
    from .damage.named_engine import RESULTS
    from .damage.store import unpack
    metadata=[]
    with closing(read_only(folder/PERSONAL_ARCHIVE)) as cards:
        for r in cards.execute('SELECT id,variant,card,proof FROM build WHERE level=1 ORDER BY id,variant'):
            raw=unpack(r['card']);plan=PLANS[r['id'].split('：',1)[-1]]
            metadata.append({'identity':r['id'],'variant':r['variant'],'initial_scores':raw['stats'],
                             'printed_complete_start':plan['source_fixes'],'source_path':raw['source_path'],
                             'assumptions':raw['model_assumptions'],'card_proof':r['proof']})
    if {(r['identity'],r['variant']) for r in metadata}!=set(sources):raise ValueError('Missing printed starting points')
    proof['character_sources']=metadata
    proof['physical_and_functional_inputs']={
        PERSONAL_ARCHIVE:checksum(folder/PERSONAL_ARCHIVE),RESULTS:checksum((build_dir or folder)/RESULTS),
        'function-builds.sqlite3':checksum(folder/'function-builds.sqlite3'),
        'function-build-gates.sqlite3':checksum(folder/'function-build-gates.sqlite3')}
    write_json(folder/'build-score-ready.json',proof)
    return proof


def load(folder,policy=None,*,archive=False):
    """By default expose only fixed multiclass routes. The signed archive is immutable."""
    keys = None if archive else {row.key for row in build_scope.admitted().values()}
    bank = Scores(folder, MATRIX, baseline_name=ROSTER, include_keys=keys)
    return bank, bank.evaluate(policy)


def first_multiclass(folder, *, archive=False):
    """Identify the actual first added class on each attested route, not the order in the title."""
    active=None if archive else build_scope.admitted()
    routes=defaultdict(dict)
    with closing(read_only(folder/ROSTER)) as db:
        for r in db.execute('SELECT v.subject,v.identity,v.variant,s.level_limit FROM build_variant v JOIN subject s ON s.id=v.subject'):
            progression=db.execute('SELECT level,added_class,class_levels FROM progression WHERE subject=? ORDER BY level',(r['subject'],)).fetchall()
            if [p[0] for p in progression]!=list(range(1,r['level_limit']+1)) or not progression:
                raise ValueError(('incomplete build progression',r['identity'],r['variant']))
            start=progression[0][1];switch=None;counts=Counter()
            for level,cl,encoded in progression:
                counts[cl]+=1
                if json.loads(encoded)!=dict(counts):
                    raise ValueError(('build progression disagrees with paid classes',r['identity'],r['variant'],level))
                if switch is None and cl!=start:switch=(level,cl)
            if active is not None and r['identity'].startswith('build:'):
                key = r['identity'],r['variant']
                if key not in active:
                    continue
                if tuple(p[1] for p in progression) != active[key].classes:
                    raise ValueError(('printed and measured routes disagree',key))
            routes[r['identity']][r['variant']]=(start,switch)
    if any('default' not in variants for variants in routes.values()):raise ValueError('missing default build path')
    return dict(routes)


def tables(folder,output,*,policy=None,paired=None):
    from tools.ranking_scale import BAND_VERSION,SCORE_VERSION
    from .bands import band,display
    from .batch_review import EXTRA_FIELDS,columns,VERSION as REVIEW_VERSION
    if paired is None:
        from .repeatability import reviews as pairs
        paired=pairs(folder) if policy is None else {}
    from .percentiles import displayed_position, REFERENCE_ID
    from .score_tables import csv_bytes
    from .storage import atomic_bytes,write_json
    bank,stages=load(folder,policy)
    proof=json.loads((folder/'build-score-ready.json').read_text('utf8'))
    if (not proof['complete'] or proof['matrix_sha256']!=checksum(bank.path) or
            proof['roster_sha256']!=checksum(bank.roster_path)):
        raise ValueError('The printed progression and its measurements need a consistent edition')
    with closing(read_only(bank.roster_path)) as db:
        cards={r['subject']:(r['identity'],r['variant']) for r in db.execute('SELECT * FROM build_variant')}
        progress={r['subject']:json.loads(r['class_levels']) for r in db.execute('SELECT * FROM progression WHERE level=20')}
    origins={(r['identity'],r['variant']):r for r in proof['character_sources']}
    rows=[];detail=[]
    fields=['具名构筑','固定路线','20级组成','初始属性依据','身份']
    for t in range(1,5):fields.extend([f'T{t}综合档位',f'T{t}综合分',f'T{t}官方同阶 P'])
    for s in sorted(bank.by_key.values(),key=lambda s:(s.identity_key,s.shelf!='same',s.key)):
        identity,variant=cards[s.id]
        name='原稿主线' if variant=='default' else '战士2级爆发变体' if variant=='Fighter2_turret' else variant
        line=[s.zh,name,' / '.join(f'{cls} {lv}' for cls,lv in progress[s.id].items()),
              '原稿' if origins[identity,variant]['printed_complete_start'] else '按原稿要求补足27点购点',identity]
        for t in range(1,5):
            r=stages[s.key,t]
            line.extend([display(r,paired),f'{r.primary.displayed_score:.3f}',displayed_position(t,r.primary.continuous)])
            for name,endpoint in (('采用',r.primary),('对照',r.alternate)):
                detail.append([s.zh,identity,variant,t,name,endpoint.environment,display(r,paired) if name=='采用' else band(t,endpoint.continuous),f'{endpoint.displayed_score:.3f}',
                               displayed_position(t,endpoint.continuous),repr(endpoint.continuous),*map(repr,endpoint.party_pp),
                               *(repr(endpoint.contributions[g]) for g in ('days','damage','field','control')),*columns(paired.get((s.key,t)) if name=='采用' else None)])
        rows.append(line)
    output.mkdir(parents=True,exist_ok=True)
    atomic_bytes(output/'具名构筑.csv',csv_bytes(fields,rows))
    atomic_bytes(output/'具名阶段明细.csv',csv_bytes(['具名构筑','身份','固定路线','Tier','主副版本','环境','综合档位','综合分','官方同阶 P','未舍入综合分',
                                                '混合队净增pp','诗人队净增pp','冒险日贡献pp','伤害贡献pp','岗位贡献pp','受控题贡献pp',*EXTRA_FIELDS],detail))
    from dataclasses import asdict
    from .policy import Policy
    result={'source':proof,'admission':build_scope.summary(build_scope.catalog()),'display_scale':SCORE_VERSION,'band_policy':BAND_VERSION,'batch_review':REVIEW_VERSION,'percentile_reference':REFERENCE_ID,'policy':asdict(policy or Policy()),
            'files':{n:checksum(output/n) for n in ('具名构筑.csv','具名阶段明细.csv')}}
    write_json(output/'build-scores-manifest.json',result)
    return result


def publish(folder,storage,*,paired=None):
    from .release import publish as seal
    proof=json.loads((folder/'build-score-ready.json').read_bytes())
    if not proof['complete'] or proof['matrix_sha256']!=checksum(folder/MATRIX) or proof['roster_sha256']!=checksum(folder/ROSTER):
        raise ValueError('Unverified build score bank')
    version='named-builds-'+proof['matrix_sha256'][:16]
    seal(folder,version,root=storage,names=(MATRIX,ROSTER,'build-score-ready.json'),verification=proof,activate=False)
    destination=storage/'score-tables'/version
    tables(folder,destination,paired=paired)
    return version,destination
