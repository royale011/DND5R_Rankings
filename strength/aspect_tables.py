"""Export the existing six damage grades and eleven controlled functional measurements for the eligible roster."""
from __future__ import annotations

from contextlib import closing
from pathlib import Path
import json
import math

from dpr.resource_matrix.rank_bands import DPR_SCALE_VERSION,grade
from .function import FunctionStore
from .function.core import AXES
from .report import LANES
from .review_facets import controlled_stages,controlled_label
from .scope import public_keys
from .score_tables import csv_bytes
from .storage import atomic_bytes,checksum,new_database,read_only,write_json


FUNCTION_VIEW='function-class-facets.sqlite3'
FUNCTION_PROOF='function-class-facets.json'


def functional_view(folder):
    """Precompute unrounded controlled outcomes, independently of damage and its grade thresholds."""
    folder=Path(folder)
    sources={'scope_sha256':checksum(folder/'public-scope.csv'),
             'function_manifest_sha256':checksum(folder/'function-manifest.json'),
             'current_function_sha256':checksum(folder/'function-current.sqlite3')}
    ready=json.loads((folder/'function-current-verification.json').read_text('utf8'))
    if ready.get('complete') is not True or ready.get('sha256')!=sources['current_function_sha256']:
        raise ValueError('The current functional confirmation must be signed before publishing stage rates')
    view=folder/FUNCTION_VIEW;note=folder/FUNCTION_PROOF
    if view.is_file() and note.is_file():
        old=json.loads(note.read_text('utf8'))
        if old.get('sources')==sources and old.get('sha256')==checksum(view):return old
    accepted=public_keys(folder)
    schema='''CREATE TABLE stage(identity TEXT,tier INTEGER,axis TEXT,first_level INTEGER,last_level INTEGER,
              candidate REAL NOT NULL,ordinary REAL NOT NULL,fixed_bard REAL NOT NULL,gap REAL,
              PRIMARY KEY(identity,tier,axis)) WITHOUT ROWID;'''
    with closing(read_only(folder/'baseline.sqlite3')) as base:
        roster={r['identity_key']:r['level_limit'] for r in base.execute("SELECT * FROM subject WHERE shelf='same'") if r['identity_key'] in accepted}
    if set(roster)!=accepted:raise ValueError('Incomplete functional stage roster')
    tuples=0;tiers=0
    with FunctionStore(folder) as store,new_database(view,schema) as db:
        for k,cap in sorted(roster.items()):
            rates=controlled_stages(store,k,cap)
            for t,begin in enumerate((1,5,11,17),1):
                if begin>cap:continue
                end=min((4,10,16,20)[t-1],cap)
                for axis in AXES:
                    actor,ref,bard,filled=rates[t,axis]
                    if not 0<=bard<=1:raise ValueError(('Invalid fixed Bard completion frequency',k,t,axis,bard))
                    db.execute('INSERT INTO stage VALUES(?,?,?,?,?,?,?,?,?)',(k,t,axis,begin,end,actor,ref,bard,filled))
                    tuples+=1
                tiers+=1
    result={'complete':True,'sources':sources,'subjects':len(roster),'tiers':tiers,'rows':tuples,'sha256':checksum(view)}
    write_json(note,result);return result


def export(folder,output):
    folder,output=Path(folder),Path(output)
    accepted=public_keys(folder)
    view=folder/'damage-class-tiers.sqlite3'
    provenance=json.loads((folder/'damage-class-ready.json').read_text('utf8'))
    view_sha=checksum(view)
    if not provenance.get('complete') or provenance['tier_views']['sha256']!=view_sha:
        raise ValueError('The printable damage table needs the certified class tier view')
    with closing(read_only(folder/'baseline.sqlite3')) as db:
        roster={r['identity_key']:r for r in db.execute("SELECT * FROM subject WHERE shelf='same'") if r['identity_key'] in accepted}
    if set(roster)!=accepted:raise ValueError('Incomplete facet roster')
    tiers={k:[i for i,first in enumerate((1,5,11,17),1) if first<=s['level_limit']] for k,s in roster.items()}
    damage=[]
    with closing(read_only(view)) as db:
        for r in db.execute("SELECT * FROM tier WHERE named=0 AND shelf='same' AND variant='default' ORDER BY identity,tier,lane"):
            if r['identity'] not in roster:continue
            k=r['identity'];s=roster[k];t=r['tier'];lane=r['lane']
            ordinary=grade(lane,r['central'],t)
            if (r['ordinary_grade']!=ordinary or r['grade']!=('EX' if r['stage_ex'] else ordinary) or
                    not math.isclose(r['central'],r['self']+r['deployment'],abs_tol=1e-8)):
                raise ValueError(('Damage presentation differs from the numeric source',k,t,lane))
            damage.append((s['class_name'],s['zh'],s['en'],k,s['source'],t,LANES[lane],r['first_level'],r['last_level'],
                           r['grade'],ordinary,*(repr(r[c]) for c in ('central','n','own','self','deployment','scarce','rich')),
                           r['conditional_ex'],r['stage_ex'],r['numeric_proof']))
    functions=[]
    if not (folder/FUNCTION_PROOF).is_file():
        functional_view(folder)
    current=json.loads((folder/FUNCTION_PROOF).read_text('utf8'))
    if not current.get('complete') or current['sources']['scope_sha256']!=checksum(folder/'public-scope.csv') or current['sha256']!=checksum(folder/FUNCTION_VIEW):
        raise ValueError('Functional stage view does not match its publication')
    with closing(read_only(folder/FUNCTION_VIEW)) as db:
        for row in db.execute('SELECT * FROM stage ORDER BY identity,tier,axis'):
            k,t,axis=row['identity'],row['tier'],row['axis'];s=roster[k]
            actor,ordinary,bard,filled=(row[n] for n in ('candidate','ordinary','fixed_bard','gap'))
            functions.append((s['class_name'],s['zh'],s['en'],k,s['source'],t,axis,controlled_label(actor,filled),
                              '' if filled is None else repr(filled),repr(100*actor),repr(100*ordinary),repr(100*bard)))
    stages=sum(len(q) for q in tiers.values())
    if len(damage)!=6*stages or len(functions)!=11*stages:raise ValueError('Missing level-capped facet measurements')
    prefix=['本职','中文名','英文名','身份','来源','Tier','分项']
    files={
        '六项DPR.csv': csv_bytes([*prefix,'首级','末级','当阶档位','普通档','全资源加权有效削血%','日常有效削血%','自身追加有效削血%',
                                  '全资源中本人贡献%','全资源中部署贡献%','资源稀少时加权%','资源丰富时加权%','条件EX见证数','全阶EX见证数','数值签名'],damage),
        '十一项受控能力.csv': csv_bytes([*prefix,'现行缺口补足试读档','缺口补足分','本人完成率%','普通替补完成率%','固定诗人完成率%'],functions),
    }
    for name,body in files.items():atomic_bytes(output/name,body)
    receipt={'subjects':len(roster),'stages':stages,'damage_rows':len(damage),'controlled_rows':len(functions),
             'damage_scale':DPR_SCALE_VERSION,'damage_tier_view_sha256':view_sha,
             'functional_edition_sha256':current['sources']['current_function_sha256'],'functional_view_sha256':current['sha256'],
             'grade_policy':'沿用现行伤害档线及功能试读档线。替补已满、本组零增量和净拖累单列。',
             'files':{name:checksum(output/name) for name in files}}
    write_json(output/'facets-manifest.json',receipt)
    return receipt
