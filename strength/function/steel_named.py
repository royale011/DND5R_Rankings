"""Replay the manuscript within its actual class progression and validate the former numerical input."""
import argparse
import gzip
import hashlib
import json
from collections import defaultdict
from contextlib import closing
from itertools import product
from pathlib import Path
import sqlite3,sys,tempfile
from .core import PUB,packed,sha
from .named_profiles import inputs
from .named_scenes import addr
from .steel import MANUSCRIPT
from .steel_control import strike_chances,updated_cases
from strength.damage.named_cards import card
from strength.storage import atomic_bytes


def signature(base):
    return hashlib.sha256(packed([base,sha(Path(__file__)),sha(Path(__file__).with_name('steel_control.py'))]).encode()).hexdigest()


def numeric(doc):return {k:doc[k] for k in ('panel','ward','alarm','civil','joint')}


def level(stage,lv):
    from . import named_control as original
    from .store import connection
    source=card(stage,MANUSCRIPT,lv,'default')
    if source['subclasses'].get('Artificer')!='Battle Smith':return
    orig=addr(MANUSCRIPT,'default',lv).with_suffix('.controlled.gz')
    if orig.is_file():payload=orig.read_bytes()
    else:
        with closing(connection(Path(stage)/'function-builds.sqlite3')) as previous:
            row=previous.execute('SELECT controlled FROM build WHERE identity=? AND variant=? AND level=?',(MANUSCRIPT,'default',lv)).fetchone()
        if not row:raise ValueError(('No signed former manuscript level exists',lv))
        payload=row[0]
    prior=json.loads(gzip.decompress(payload))
    if prior.get('steel_signature')==signature(prior['inputs']):return
    sys.path.insert(0,str(PUB)) if str(PUB) not in sys.path else None
    import legacy_checks as deck,trial
    from alarm import signature as signal
    from joint_trials import finish
    from recon_cards import WINDOWS
    original_adjust=trial.adjust;normal_addr=original.addr
    versions=[];captured=defaultdict(dict)
    with tempfile.TemporaryDirectory() as local:
        try:
            for mode in ('before','after'):
                def adjust(c,axis,values):
                    captured[c.window][c.cls]=c
                    result=original_adjust(c,axis,values)
                    return updated_cases(c,axis,result,result) if mode=='after' else result
                trial.adjust=adjust
                original.addr=lambda *args:Path(local)/(mode+'.gz')
                original.measure(stage,MANUSCRIPT,'default',lv)
                versions.append(json.loads(gzip.decompress((Path(local)/(mode+'.controlled.gz')).read_bytes())))
        finally:trial.adjust=original_adjust;original.addr=normal_addr
    old,new=versions
    if numeric(old)!=numeric(prior) and prior.get('before_numeric_sha256')!=hashlib.sha256(packed(numeric(old)).encode()).hexdigest():
        raise ValueError(('old printed character did not reproduce',MANUSCRIPT,lv))
    q=inputs(source);levels=source['levels'];hp=(6,12,20,25)[(1 if lv<=4 else 2 if lv<=10 else 3 if lv<=16 else 4)-1]
    joint=[[[0.]*3 for c in range(12)] for _ in range(2)]
    for win in WINDOWS:
        views=[captured[win][name] for name in levels]
        signal_scores=[]
        for c in views:
            si=list(signal(c));si[8]=any(x['name']=='Alert' for x in source['features']);signal_scores.append(deck.sig_scores(tuple(si)))
        for position,near in enumerate((True,False)):
            hits=[[],[]]
            for c in views:
                skill=finish(*c.ordinary_strike(near)[:2],hp);hits[0].append(skill)
                hits[1].append(strike_chances(c,near,skill,hp,q['weapons'],source['locked_equipment']) if c.cls=='Artificer' else skill)
            for spread,job in product((False,True),range(3)):
                idx=(2*position+int(spread))*3+job
                passive=max(s[(job*2+int(spread))*4+3] for s in signal_scores)
                for mode in (0,1):
                    own=max(hits[mode]);values=(own,passive,own*passive)
                    for j,v in enumerate(values):joint[mode][idx][j]+=v/len(WINDOWS)
    if any(abs(x-y)>1e-10 for row,other in zip(old['joint'],joint[0],strict=True) for x,y in zip(row,other,strict=True)):
        raise ValueError(('the named joint comparator changed before the intervention',lv))
    new.update(joint=joint[1],steel_signature=signature(new['inputs']),before_numeric_sha256=hashlib.sha256(packed(numeric(old)).encode()).hexdigest(),
               steel_case_origin={'class_levels':levels,'paid_weapons':q['weapons'],'equipment':source['locked_equipment'],'unchanged_initial_cases':['ward','alarm','civil']})
    orig.parent.mkdir(parents=True,exist_ok=True);atomic_bytes(orig,gzip.compress(packed(new).encode(),mtime=0))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('stage',type=Path);p.add_argument('--levels',nargs='+',type=int,required=True);a=p.parse_args()
    for lv in a.levels:level(a.stage,lv);print('controlled manuscript EFA',lv,flush=True)
