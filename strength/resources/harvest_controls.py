"""Independent tasks for the single paid Growing-domain preparation, with all other cards unchanged."""
from contextlib import closing
from functools import cache
from pathlib import Path
import hashlib,json,gzip,sys,os
from .harvest_trial import KEY,WIND,Changed,verified_release
from . import sources,cold_cards
from ..function.store import FunctionStore
from ..storage import atomic_bytes
def canon(v):return json.dumps(v,sort_keys=True,ensure_ascii=False,separators=(',',':'))
def career(c):return canon((c.lv,c.variant,c.mode,c.branch,c.invest,getattr(c,'paid','')))
def maps(directory,out):
    verified_release(directory);data={};routes={}
    with FunctionStore(directory) as f:
        for l in range(5,21):
            for w in range(4):
                for g in range(4):
                    tips=Changed(f)
                    before=list(f.prepared(KEY,l,w,g,cohort=1));after=tips.prepared(KEY,l,w,g,cohort=1)
                    for old,new in zip(before,after,strict=True):
                        for b,a in zip(old['profiles'],new['profiles'],strict=True):
                            if WIND not in a['releasable']:continue
                            lost,=set(b['releasable'])-set(a['releasable'])
                            tag=canon((l,sorted(a['releasable'])))
                            assert data.setdefault(tag,lost)==lost
            ss,exp,prep,paid,annotate,normalize,*_=cold_cards.modules()
            for _,c in exp.cards(KEY,l,False):
                r=normalize(annotate(prep.raw_profile(c),0),'on')
                if WIND not in r['releasable']:continue
                tag=canon((l,sorted(r['releasable'])));drop=data[tag]
                assert routes.setdefault(career(c),drop)==drop
    atomic_bytes(out/'exchanges.json',canon({'preparations':data,'careers':routes}).encode());return routes
def run(directory,where,arm,levels,scc_mode='on'):
    import subprocess
    sys.path.insert(0,str(sources.NOTES))
    import legacy_checks as deck
    from parity_probe_cards import install
    from strength.function.control_worker import _published
    from characters import PublishedCard,branches
    from strength.function.core import tier
    from .harvest_trial import sha
    verified_release(directory)
    if scc_mode not in ('on','off'):raise ValueError('unsupported Silver Barbs world')
    book=json.loads((where/'exchanges.json').read_bytes()) if arm in ('before','after') else {}
    old=PublishedCard.sheet_data;getter=getattr(old,'fget',None) or old.func
    # The controlled Barbs adapter also patches Card.known. Build the ordinary
    # career once from the printed spell-learning programme BEFORE that payment,
    # or a nested construction of the parent Wizard can pay the scout slot twice.
    import characters as exp
    deck.sourcespell_to_engine()
    source_sheets=({career(c):getter(c) for l in levels for _,c in exp.cards(KEY,l,False)} if arm in ('before','after') else {})
    @cache
    def chosen_sheet(c):
        if getattr(c,'key','')!=KEY:return getter(c)
        v=source_sheets[career(c)];chosen,*other=v
        if arm=='after' or WIND not in chosen:return v
        drop=book['careers'].get(career(c))
        if not drop or drop in chosen:raise ValueError(('this prior fixed preparation has no certified matching body',c.lv,c.mode,chosen,drop))
        return (tuple(drop if n==WIND else n for n in chosen),*other)
    if arm in ('before','after'):PublishedCard.sheet_data=property(chosen_sheet)
    # Restore the pre-SCC preparation first. The paid SCC operator then makes
    # its own lawful exchange once in each world (its donor can change).
    install(scc_mode)
    # A named reference is not a whole source-book licence. The existing true
    # radial ward can only use it from the prepared domain or from the separate
    # full-book route. This subject has no whole-book access.
    fieldpack=deck.fieldpack
    @cache
    def real_field(c):
        ops,gate,sig=fieldpack(c)
        if getattr(c,'key','')==KEY and arm!='sealed':
            ops=tuple(op for op in ops if op[0]!='Summer Winds／祈愿复制' and (arm=='named' or not op[0].startswith(WIND+'／') or WIND in c.known))
        return ops,gate,sig
    deck.fieldpack=real_field
    out=where/arm if scc_mode=='on' else where/'scc-off'/arm;out.mkdir(parents=True,exist_ok=True)
    from parity_controls import ward_engine,enable_surge_relay
    deck.LEG=ward_engine(out);enable_surge_relay()
    deck.CORE=('Bard',);deck.SHARES={}
    for l in levels:
        job=(l,[KEY],out);dest=out/'legacy'/f'level-{l}.json.gz'
        deck.runlevel(job);deck.guardlevel(job)
        results=deck.readzip(dest)
        if set(results)!={KEY,'Bard','Ref'}:raise ValueError(('comparison seats changed',l,results.keys()))
        print(arm,l,sha(dest),flush=True)
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('directory',type=Path);p.add_argument('out',type=Path);p.add_argument('arm',choices=('maps','before','after','sealed','named'));p.add_argument('levels',type=int,nargs='*');p.add_argument('--scc',choices=('on','off'),default='on');a=p.parse_args()
    if a.arm=='maps':a.out.mkdir(parents=True,exist_ok=True);print(len(maps(a.directory,a.out)),'unique printed prep sets')
    else:run(a.directory,a.out,a.arm,a.levels or list(range(5,21)),scc_mode=a.scc)
