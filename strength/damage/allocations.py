"""Content-addressed amendments to the original two-host assignment. Empty until a real handoff."""
from pathlib import Path
import json
import os
import time
from .store import ROOT,digest

STAGE=ROOT/'tmp/strength-vectors/stage'
NEXT_READ=0.
CURRENT={}
TOKEN=None


def host():return 'NERO-PC' if os.name=='nt' else 'NERO-FLOW'


def key(who,shelf,level):return digest((who,shelf,int(level)))


def active(*,fresh=False):
    global NEXT_READ,CURRENT,TOKEN
    now=time.monotonic()
    if not fresh and now<NEXT_READ:return CURRENT
    from .resumed import plan_file
    p=plan_file(STAGE)
    stamp=None
    if p.is_file():
        info=p.stat();stamp=(info.st_size,info.st_mtime_ns)
    if stamp!=TOKEN:
        if stamp is None:CURRENT={}
        else:
            record=json.loads(p.read_bytes());body={k:v for k,v in record.items() if k!='sha256'}
            if digest(body)!=record.get('sha256'):raise ValueError('supplemental host assignment digest')
            from .assignment import policy
            if body.get('initial_policy')!=policy()['sha256'] or body.get('edition')!=policy()['edition']:
                raise ValueError('supplement does not belong to this physical edition')
            proposal=digest({k:body[k] for k in ('schema','initial_policy','edition','previous','grants')})
            expected={machine:digest((machine,proposal,'physically verified source and donor unclaimed release')) for machine in ('NERO-PC','NERO-FLOW')}
            if body.get('proposal')!=proposal or body.get('acknowledgments')!=expected:raise ValueError('two-source supplemental confirmation failed')
            observed={}
            for grant in body['grants']:
                proof=grant['proof'];signed={k:v for k,v in grant.items() if k!='proof'}
                if digest(signed)!=proof:raise ValueError(('supplemental source release digest',proof))
                if {grant['receiver'],grant['origin']}!={'NERO-PC','NERO-FLOW'} or (grant['receiver']=='NERO-PC' and grant['pc_slot'] not in range(4)):
                    raise ValueError(('unverified computing host or slot',grant['case']))
                code=key(*grant['case'])
                if code in observed:raise ValueError(('two new owners of the same case',grant['case']))
                observed[code]=grant
            CURRENT=observed
        TOKEN=stamp
    NEXT_READ=now+.5
    return CURRENT


def grant(who,shelf,level,*,fresh=False):return active(fresh=fresh).get(key(who,shelf,level))


def reserved(who,shelf,level):
    # Only the donor has this first-phase barrier. The receiver is not admitted
    # until it sees the same release digest in both hosts' accepted manifest.
    directory=STAGE/'damage-work/cross-host/reserved'
    return directory.is_dir() and (directory/(key(who,shelf,level)+'.json')).is_file()
