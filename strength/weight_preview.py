"""Build the offline preference preview from unchanged signed measurements."""
from __future__ import annotations

import argparse
import base64
from contextlib import closing
import csv
import gzip
import json
from pathlib import Path

from . import build_careers
from .contracts import GROUP_WEIGHTS
from .weight_items import Subitems
from .bands import POLICY
from tools.ranking_scale import SCORE_VERSION
from .formal_measures import minimum_folder
from .percentiles import REFERENCE_ID, approved, class_weights
from .scope import public_keys
from .scoring import Scores
from .storage import PUBLIC, ROOT, atomic_bytes, read_only
from .reader_guides import FAMILIES, capability_texts

ASSETS=Path(__file__).with_name('weight-preview')
PAGE=ROOT/'docs'/'weight-preview'/'index.html'


def dataset(folder):
    release=json.loads((folder/'release.json').read_bytes())
    if not release['verification']['complete']:raise ValueError('Unverified public score release')
    classes=Scores(folder); builds,_=build_careers.load(folder)
    from .repeatability import ranges,pairs,paired_references
    from .batch_review import POLICY as review_policy
    references=paired_references(folder)
    paired = ranges(folder)
    observations=pairs(folder)
    roster,refs=approved(); eligible=public_keys(folder)
    with (folder/'public-scope.csv').open(encoding='utf-8-sig',newline='') as f:
        sources={r['identity']:r for r in csv.DictReader(f) if r['status']=='included'}
    with closing(read_only(folder/'review-index.sqlite3')) as d:
        documents={r['identity']:dict(r) for r in d.execute('SELECT identity,title,path FROM document')}
    from .formal_assessments import notes
    annotations=notes();subjects=[];guides=[]
    metadata=None
    for bank in (classes,builds):
        items=Subitems(bank)
        if metadata is not None and metadata!=items.metadata:raise ValueError("Different named subitems")
        metadata=items.metadata
        if tuple(bank.groups)!=tuple(GROUP_WEIGHTS) or bank.curves!=classes.curves:
            raise ValueError('Incompatible scoring inputs')
        for s in sorted(bank.subjects.values(),key=lambda s:s.key):
            if s.shelf!='same' or (s.kind!='build' and s.key not in eligible):continue
            stages=[]; fine=[]
            for t in range(1,5):
                if (s.id,t) not in bank.coverage:continue
                n=bank.coverage[s.id,t]
                if n<=0 or t!=len(stages)+1:raise ValueError(('Incorrect tier coverage',s.key,t))
                fine.append([[items.values(s.id,t,e,j) for j in (0,1)] for e in (0,1)])
                stages.append([n,*[[bank.base_points[s.id,t,e,j] for j in (0,1)]
                                   for e in (0,1)]])
            name=annotations[s.identity_key].get('title') or documents[s.identity_key]['title'] or s.zh
            family=FAMILIES[sources[s.key]['authority']] if s.kind!='build' else '具名构筑'
            subjects.append([s.key,name,s.class_name,s.kind,family,s.source,stages,
                             [paired.get((s.key,t), '未测') for t in range(1,len(stages)+1)],
                             [observations.get((s.key,t)) for t in range(1,len(stages)+1)],fine])
            note=annotations[s.identity_key]
            guides.append(dict(path=note.get('path') or documents[s.identity_key]['path'],
                               capabilities=capability_texts(note,list(range(1,len(stages)+1)))))
    if {s[0] for s in subjects if s[3]!='build'}!=eligible:raise ValueError('Explorer omits eligible identities')
    members={row["identity"]:row["class"] for row in roster["official_subclasses"]}
    weights=class_weights(members)
    cohort=[[i,weights[s[0]]] for i,s in enumerate(subjects) if s[0] in members]
    if len(cohort)!=143 or len(set(members.values()))!=13 or any(
            subjects[i][3]!='subclass' or subjects[i][4]!='官方' or len(subjects[i][6])!=4 for i,_ in cohort):
        raise ValueError("Incomplete dynamic reference roster")
    from .reader_dimensions import metadata as reader_metadata
    return dict(dimensions=reader_metadata([metadata[t] for t in range(1,5)], list(GROUP_WEIGHTS.values())),
                guides=guides,cohort=cohort,batchPolicy=review_policy,batchReferences=[[[r.scores,r.cumulative] for r in references[t]] for t in range(1,5)],
                release=release['version'],reference=REFERENCE_ID,scoreFormat=SCORE_VERSION,bands=POLICY,items=[metadata[t]for t in range(1,5)],defaults=list(GROUP_WEIGHTS.values()),
                scales=[[c.net_center,c.index_center,c.slope,c.step,c.maximum] for _,c in sorted(classes.curves.items())],
                official=[[refs[t].official.scores,refs[t].official.cumulative] for t in range(1,5)],subjects=subjects)


def position_score(value, *, standard=False):
    """Custom percentiles use replay precision, never the three-digit score display."""
    return value if standard else float(f"{value:.9f}")


def projected_reference(results, tier, *, standard=False):
    """Return the same-mix public reference and the EX threshold before any UI filter."""
    import math
    from .bands import EX
    from .percentiles import Reference
    document, scales = approved()
    if standard:
        return scales[tier].official, EX[tier - 1]
    roster = {row["identity"]: row["class"] for row in document["official_subclasses"]}
    by_key = {k:position_score(r.primary.continuous) for (k,t),r in results.items()
              if t == tier and r.subject.shelf == "same" and r.subject.kind == "subclass" and k in roster}
    scale = Reference.make(by_key, class_weights(roster), highest_is_100=True)
    # Pass the complete visible public roster as results. Official members alone
    # define P. All published same-book subclasses participate in the EX rule.
    scores = sorted((position_score(r.primary.continuous) for (_,t),r in results.items()
                     if t == tier and r.subject.kind == "subclass" and r.subject.shelf == "same"),reverse=True)
    edge = scores[1] if scores[0] - scores[1] >= 1 else scores[0]
    return scale, math.ceil(2 * (edge + 1)) / 2


def compact(data):
    return json.dumps(data,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode('utf8')


def page(data):
    from .career_view import dataset as career_observations
    from .choice_view import dataset as path_observations
    from .recovery_view import dataset as recovery_observations
    from .rally_view import dataset as rally_observations
    from .egress_view import dataset as egress_observations
    from .table_preview import dataset as table_observations
    from .signs_preview import dataset as sign_observations
    raw=compact(data)
    packed=gzip.compress(raw,compresslevel=9,mtime=0)
    # The gzip OS byte differs between Python/zlib platforms but does not describe the data.
    packed=packed[:9]+b'\xff'+packed[10:]
    out=(ASSETS/'page.html').read_text('utf8')
    for token,value in (
        ('@@COVEJSON@@',compact(table_observations()).decode('utf-8').replace('<',r'\u003c')),
        ('@@SIGNDATA@@',compact(sign_observations()).decode('utf-8').replace('<',r'\u003c')),
        ('@@SIGNUI@@',(ASSETS/'signs.js').read_text('utf8')),
        ('@@CHOICEDATA@@',compact(path_observations()).decode('utf-8').replace('<',r'\u003c')),
        ('@@CHOICEUI@@',(ASSETS/'choices.js').read_text('utf8')),
        ('@@RECOVERYDATA@@',compact(recovery_observations()).decode('utf-8').replace('<',r'\u003c')),
        ('@@RALLYDATA@@',compact(rally_observations()).decode('utf-8').replace('<',r'\u003c')),
        ('@@EGRESSDATA@@',compact(egress_observations()).decode('utf-8').replace('<',r'\u003c')),
        ('@@RECOVERYUI@@',(ASSETS/'recovery.js').read_text('utf8')),
        ('@@RALLYUI@@',(ASSETS/'rally.js').read_text('utf8')),
        ('@@EGRESSUI@@',(ASSETS/'egress.js').read_text('utf8')),
        ('@@CAREERS@@',compact(career_observations()).decode('utf-8').replace('<',r'\u003c')),
        ('@@CAREERUI@@',(ASSETS/'career.js').read_text('utf8')),
        ('@@COVEUI@@',(ASSETS/'tabletop.js').read_text('utf8')),
        ('@@ENGINE@@',(ASSETS/'engine.js').read_text('utf8')),
        ('@@UI@@',(ASSETS/'ui.js').read_text('utf8')),
        ('@@DATA@@',base64.b64encode(packed).decode('ascii'))):
        if out.count(token)!=1:raise ValueError(('Invalid static page template',token))
        out=out.replace(token,value)
    return out.encode('utf8')


def sync(*,check=False):
    import re
    data=dataset(minimum_folder())
    # zlib releases need not produce identical compressed streams. Compare every
    # decoded coefficient and the whole page. Preserve a valid encoding across hosts.
    text=PAGE.read_text('utf8') if PAGE.is_file() else ''
    slot=r'<script id="model" type="application/octet-stream">([A-Za-z0-9+/=]+)</script>'
    hit=re.search(slot,text); expected=page(data)
    same=bool(hit and gzip.decompress(base64.b64decode(hit[1],validate=True))==compact(data)
              and re.sub(slot,'[model]',text)==re.sub(slot,'[model]',expected.decode('utf8')))
    if check and not same:raise ValueError('The offline preview differs from its signed coefficients or tested interface')
    if not same:atomic_bytes(PAGE,expected)
    return {'identities':len(data['subjects']),'stages':sum(len(s[6]) for s in data['subjects']),'file_bytes':PAGE.stat().st_size}


if __name__=='__main__':
    arg=argparse.ArgumentParser(description=__doc__);arg.add_argument('--check',action='store_true')
    print(json.dumps(sync(check=arg.parse_args().check),ensure_ascii=False))
