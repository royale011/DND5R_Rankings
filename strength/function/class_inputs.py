"""Certify the class-only source before using it for any damage-dependent qualification."""
from collections import defaultdict
from contextlib import closing
import hashlib,json
from pathlib import Path
from statistics import fmean

from strength.damage import published_edition
from strength.damage.handoff import COLUMNS
from strength.damage.seal import scope_cells
from strength.damage.store import connection,digest,unpack
from .core import sha,tier


def verify(root,edition):
    root=Path(root)
    if published_edition(root,'classes')!=edition:raise ValueError(('The certified class-only damage edition is not ready',edition))
    note=root/'damage-class-ready.json';bundle=json.loads(note.read_bytes());views=bundle['tier_views'];tiers=root/views['file']
    if (not bundle.get('class_complete') or not bundle.get('full_numeric_grid') or views.get('includes_independent_manuscripts') is not False or
            views['source_basis']!=digest((bundle['ordered_unrounded_sha256'],bundle['source_manifest']))):
        raise ValueError('The complete class and comparator source must match its signed tier view')
    series=defaultdict(list);ordered=hashlib.sha256();count=0
    with closing(connection(root/'damage.sqlite3')) as d:
        d.execute('BEGIN');expected,public=scope_cells(root,d)
        stmt='''SELECT c.id,i.identity,i.shelf,c.level,c.lane,v.* FROM identity i JOIN cell c ON c.who=i.id
                JOIN current_cell v ON v.cell=c.id WHERE v.edition=? ORDER BY i.identity,i.shelf,c.level,c.lane'''
        for row in d.execute(stmt,(edition,)):
            if row['id'] not in expected:continue
            name,book,lv,lane=(row[k] for k in ('identity','shelf','level','lane'))
            ordered.update((digest((name,book,lv,lane,row['proof'],*(row[k] for k in COLUMNS)))+'\n').encode())
            series[name,book,tier(lv),lane].append((lv,row['proof'],row['n'],row['own']));count+=1
        if count!=len(expected) or count!=bundle['signed_cells'] or count!=bundle['expected_cells'] or len(public)!=bundle['ranked_identities']:
            raise ValueError(('Missing qualified class or comparator source cells',count,len(expected)))
        if ordered.hexdigest()!=bundle['ordered_unrounded_sha256']:
            raise ValueError('The unrounded class cells or their funding proofs changed after certification')
    verified=set()
    with closing(connection(tiers)) as d:
        for q in d.execute('SELECT * FROM tier'):
            k=q['identity'],q['shelf'],q['tier'],q['lane'];cells=series.get(k,[])
            if q['named'] or q['variant']!='default' or not cells or k in verified:raise ValueError(('Unexpected class tier coordinate',k))
            levels=[(v[0],v[1]) for v in cells];details=unpack(q['details'])
            proof=digest((k[0],k[1],'default',k[2],k[3],edition,levels))
            if (q['n']!=fmean(v[2] for v in cells) or q['own']!=fmean(v[3] for v in cells) or
                    q['first_level']!=cells[0][0] or q['last_level']!=cells[-1][0] or proof!=q['numeric_proof'] or
                    details['source_levels']!=list(map(list,levels)) or details['policy_edition']!=edition):
                raise ValueError(('The class tier does not reproduce its source N and own values',k))
            verified.add(k)
    if len(verified)!=len(series) or len(verified)!=views['rows']:raise ValueError('Incomplete class-only tier view')
    return {'damage_edition':edition,'class_unrounded_sha256':ordered.hexdigest(),'class_tiers_sha256':views['sha256'],
            'class_source_basis':views['source_basis'],'class_fixed_terms':bundle['fixed_terms'],'class_source_cells':count,
            'class_tier_lanes':len(verified),'class_identities':len(public),'scope_sha256':sha(root/'public-scope.csv')}
