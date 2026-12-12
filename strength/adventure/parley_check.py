"""A separately specified structural check on the already frozen 4B policy."""
import argparse
from collections import Counter
from itertools import product
import json
from pathlib import Path
import subprocess

from . import parley_edition
from .live_pilot import ROOT,sha
from .validation import verify_bundle, encode, digest


FROZEN='b89b7c52da55161024069992afd32597ba2a780e07f3584a69ee83bb1c683fea'
NODE=Path(__file__).with_suffix('.mjs')
# First possible observation is deliberately a conservative lower bound.
AXES=dict(visitor=('Wizard','Rogue'),brief=('lock','exchange'),office=('principal','revoked'),
          release=('honor','renege'),hostageTruce=('keep','withdraw'),border=('outside','incursion'))


def conditions():
    return [dict(zip(AXES,case,strict=True),night='alarm',attitude='hostile',seed=417879,tradeTruce='keep')
            for case in product(*AXES.values())]


def verify(plan,rows):
    if plan['cases']!=conditions() or len(rows)!=len(plan['cases']):
        raise ValueError('changed or missing structural cases')
    paired={}
    received=Counter()
    for setting,r in zip(plan['cases'],rows,strict=True):
        if {**r['settings'],'visitor':r['visitor']}!=setting:
            raise ValueError('wrong world')
        if len(set(r['events']))<1 or not all(r['events']):
            raise ValueError('missing committed evidence')
        by=('warden' if setting['release']=='honor' else
            setting['visitor'] if setting['visitor']=='Rogue' or setting['brief']=='lock' else None)
        if (r['releasedBy']!=by or r['partyAtSafety']!=(by is not None) or
            (by and not 0<=r['at']<r['deadline']) or (not by and r['at'] is not None)):
            raise ValueError('wrong rescue attribution')
        expected=dict(trade=setting['office']=='principal',hostage=by is not None,
                      truce=setting['hostageTruce']=='keep' and setting['border']=='outside')
        if r['parts']!=expected:
            raise ValueError('unexpected obligations')
        received[by or 'none']+=1
        paired[tuple(setting[k] for k in AXES)]=r
    checks=Counter()
    for key,r in paired.items():
        # A preassigned visitor is known at the outset. Compare all other
        # axes pairwise, holding that assignment and the dice stream fixed.
        for i,(k,opts) in enumerate(AXES.items()):
            if k=='visitor' or key[i]!=opts[0]:
                continue
            other=paired[(*key[:i],opts[1],*key[i+1:])]
            end={'brief':6,'office':r['firstMeeting'],'release':r['secondMeeting'],
                 'hostageTruce':r['secondMeeting'],'border':r['firstMeeting']+86400}[k]
            if [a for a in r['actions'] if a[0]<end]!=[a for a in other['actions'] if a[0]<end]:
                raise ValueError('early response to '+k)
            checks[k]+=1
    return dict(worlds=len(rows),prefixPairs=dict(checks),releasedBy=dict(received),
                achieved={k:sum(r['parts'][k] for r in rows) for k in ('trade','hostage','truce')})


def execute(work):
    if work.exists() or work.is_relative_to(ROOT):
        raise ValueError('use a new external directory')
    work.mkdir(parents=True)
    folder=parley_edition.build(work)
    verify_bundle(folder,FROZEN)
    plan=dict(edition=FROZEN,cases=conditions(),program={p.name:sha(p.read_bytes()) for p in (NODE,Path(__file__))})
    raw=encode(plan)
    (work/'plan.json').write_bytes(raw)
    result=subprocess.check_output(['node','--v8-pool-size=1',str(NODE),str(folder)],input=raw,timeout=300)
    (work/'observations.jsonl').write_bytes(result)
    verify_bundle(folder,FROZEN)
    if (work/'plan.json').read_bytes()!=raw or any(sha(p.read_bytes())!=plan['program'][p.name] for p in (NODE,Path(__file__))):
        raise ValueError('changed plan or validation program')
    report=verify(plan,[json.loads(line) for line in result.splitlines()])
    return dict(**report,edition=FROZEN,plan=digest(plan),program=plan['program'],observations=sha(result),
                rankingEligible=False,scope='new combinations in one existing local scenario; no population weights')


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',required=True,type=Path)
    print(json.dumps(execute(parser.parse_args().work.resolve()),indent=2,ensure_ascii=False))
