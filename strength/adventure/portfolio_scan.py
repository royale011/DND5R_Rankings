"""Compare the opening choices exposed by the source generator. No encounter or hidden goal input."""
from __future__ import annotations

import argparse
from collections import defaultdict
import csv
from hashlib import sha256
import json
from math import fsum, isclose, isfinite
from pathlib import Path
import sys

from . import inputs
from ..function.core import packed
from ..physical_workers import Job, run_jobs
from ..storage import PUBLIC, ROOT, current_release

# Each branch varies just one external condition. "stock" is supplied by the
# old environment model, not a personal purchase or an independent career.
WINDOWS = ((0,0),(1,0),(2,0),(3,0),(0,1),(0,2),(0,3))
SPELL = ('known','releasable','free','arcanum','ritual','mastery','shortBook','longBook')
LOAD = ('gear','stored')


def roster():
    edition = current_release(PUBLIC).name
    root = PUBLIC / 'score-tables' / edition
    scope = (root / '收录范围.csv').read_bytes()
    if sha256(scope).hexdigest() != json.loads((root/'scores-manifest.json').read_bytes())['files']['收录范围.csv']:
        raise ValueError('unauthenticated scope')
    rows = [r for r in csv.DictReader(scope.decode('utf-8-sig').splitlines()) if r['status']=='included']
    result = {r['identity']:(r['role'],int(r['level_limit'])) for r in rows}
    if not result or len(result)!=len(rows):
        raise ValueError('invalid publication roster')
    return result


def axis(p, fields):
    result = []
    for name in fields:
        value = p.get(name)
        if isinstance(value,(list,set,tuple)):
            value = sorted(value,key=packed)
        result.append(packed(value))
    return tuple(result)


def measure(options):
    # All the alternatives of a given family are a single choice set.
    # Splitting one identical row into copies with the same total mass
    # cannot manufacture another branch or dilute a different family.
    by = {k:defaultdict(list) for k in ('spells','loadout','joint','prepared','free','ordinary')}
    rows = multi = 0
    for mass, profiles in options:
        if not profiles or not isfinite(mass) or mass<=0:
            raise ValueError('invalid opening weight or empty family')
        rows += 1
        multi += len(profiles)>1
        for k,attrs in [('spells',SPELL),('loadout',LOAD),('joint',SPELL+LOAD),
                        ('prepared',('known',)),('free',('free',)),('ordinary',('releasable',))]:
            key = frozenset(axis(p,attrs) for p in profiles)
            by[k][key].append(mass)
    if not isclose(fsum(v for group in by['joint'].values() for v in group),1,abs_tol=1e-8):
        raise ValueError('unfunded opening')
    return rows,multi,{k:{q:fsum(v) for q,v in hist.items()} for k,hist in by.items()}


def delta(a,b):
    return fsum(abs(a.get(k,0)-b.get(k,0)) for k in a.keys() | b.keys())/2


def observe(options,identity,level):
    rows,multi,base = measure(options(identity,level,0,0))
    item = dict(identity=identity,level=level,rows=rows,multi=multi,
                **{k:len(hist) for k,hist in base.items()})
    for window,stock in WINDOWS[1:]:
        _,_,after=measure(options(identity,level,window,stock))
        label=('stock'+str(stock)) if stock else ('window'+str(window))
        for field in ('prepared','ordinary','free','loadout'):
            item[label+'_'+field] = round(delta(base[field],after[field]),10)
    return item


def part(job, target):
    from ..resources.cold_cards import options
    subjects = roster()
    rows = []
    with inputs.full_vocabulary():
        for key,(role,cap) in sorted(subjects.items()):
            if cap>=job:
                rows.append(dict(role=role,**observe(options,key,job)))
    (target/f'{job}.json').write_text(packed(rows),encoding='utf8')


def scan(target,workers):
    if target.is_relative_to(ROOT):
        raise ValueError('run outside the project')
    target.mkdir(parents=True,exist_ok=False)
    all_subjects = roster()
    levels = range(1,max(cap for role,cap in all_subjects.values())+1)
    jobs=[Job(str(l),(sys.executable,'-B','-m','strength.adventure.portfolio_scan',
                      str(target),'--part',str(l)),timeout=2700) for l in reversed(levels)]
    for r in run_jobs(jobs,workers):
        if r.exitcode or r.timed_out or r.error:
            raise ValueError((r.key,r.error,r.stderr.decode(errors='replace')[-700:]))
        print('completed level',r.key,flush=True)
    rows=[r for l in levels for r in json.loads((target/f'{l}.json').read_bytes())]
    expected={(k,l) for k,(_,cap) in all_subjects.items() for l in range(1,cap+1)}
    if len(rows)!=len(expected) or {(r['identity'],r['level'])for r in rows}!=expected:
        raise ValueError('partial or duplicate scan')
    with (target/'openings.csv').open('w',newline='',encoding='utf-8-sig') as out:
        w=csv.DictWriter(out,fieldnames=rows[0].keys(),lineterminator='\n')
        w.writeheader()
        w.writerows(rows)
    print('profiles',len(rows),'titles',len(all_subjects))


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('folder',type=Path)
    ap.add_argument('--part',type=int,choices=range(1,21))
    ap.add_argument('--workers',type=int,default=1)
    o=ap.parse_args()
    target=o.folder.resolve()
    if o.part is None:
        scan(target,o.workers)
    else:
        if target.is_relative_to(ROOT) or (target/f'{o.part}.json').exists():
            raise ValueError('need a fresh non-project destination')
        part(o.part,target)
