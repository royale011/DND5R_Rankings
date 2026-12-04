"""Validate an edition's actual publication decisions, independent of its population size."""
from pathlib import Path
import csv,hashlib
from collections import Counter

# A regression case for a particular signed input, never a cap on later editions.
HISTORICAL_IDENTITIES_SHA='42dfd7be73381ad6f64581f5abdfde91f1f70c7e1ad69caabe6049c2857f185f'
HISTORICAL_COUNTS={'included':559,'historical':33,'unverified':3}
AUTHORITY={
    'wotc_official','wotc_official_digital','wotc_ua','wotc_ua_named_mapping',
    'partnered_publication','partnered_digital','licensed_publication','independent_publication_outside_raw',
    'independent_nonraw_publication','authorized_standalone_third_party',
}
def read(path):
    with Path(path).open(encoding='utf-8-sig',newline='') as fp:return list(csv.DictReader(fp))
def selection_for(raw,proposed,approved_file=None,identity_digest=None):
    """Retain this source version's locators and stage limits; replace only reviewed decisions."""
    approved=read(approved_file) if approved_file is not None else None
    counts,decisions=verified_decisions(raw,proposed,approved,identity_digest=identity_digest)
    fields=('status','authority','evidence','reason')
    return [{**row,**{k:decisions[row['identity']][k] for k in fields}} for row in proposed],counts
def verified_decisions(raw,proposed,approved=None,*,identity_digest=None):
    from tools.rebuild_official_review_checklist import REVIEW_SUCCESSIONS
    by={}
    for row in raw:
        key=row['身份']
        if key in by or not key:raise ValueError(('duplicate or empty printed identity',key))
        by[key]=row
    decisions=proposed if approved is None else approved
    registry={}
    for row in decisions:
        k=row['identity']
        if k in registry or k not in by:raise ValueError(('unknown or repeated publication decision',k))
        if row['status'] not in ('included','historical','unverified') or not row['reason'].strip() or not row['evidence'].strip():
            raise ValueError(('missing publication reason, evidence or status',k))
        matching=by[k]
        if row['source']!=matching['来源'] or row['licensed_book']!=matching['许可册']:
            raise ValueError(('publication decision refers to another source edition',k))
        if row['status']=='included' and row['authority'] not in AUTHORITY:raise ValueError(('unrecognised inclusion authority',k,row['authority']))
        if row['status']=='included' and k in REVIEW_SUCCESSIONS:
            raise ValueError(('superseded printing cannot enter a new public score pool',k,REVIEW_SUCCESSIONS[k][0]))
        registry[k]=row
    if set(registry)!=set(by):raise ValueError(('no publication decision for these actual source identities',sorted(set(by)-set(registry))))
    counts=Counter(row['status'] for row in registry.values())
    if approved is None and identity_digest==HISTORICAL_IDENTITIES_SHA and dict(counts)!=HISTORICAL_COUNTS:
        raise ValueError(('historical signed public roster no longer reproduces',dict(counts)))
    return counts,registry
