"""Independently execute the 44 controlled cases and the 98 daily-duty observations on purchased characters."""
from __future__ import annotations
from contextlib import ExitStack,redirect_stdout
from dataclasses import replace,fields
from functools import cache
import argparse,gzip,hashlib,io,json,pathlib,subprocess,sys
from unittest.mock import patch
from pathlib import Path
from .core import NOTES,PUB,ROOT,REF,FIXED,LINKED,packed
from .cold_context import Cold,split,FLAGS,SELECT
from strength.storage import atomic_bytes

def official(ctx,key,lv,mode,folder):
    import assess,civil_trials as cv,joint_trials as jt
    from parity_official_probes import measure as physical
    from official_func_controls import ward
    from official_paid_controls import BASE_CAREERS,panel
    from official_paid_choices import paid_card,SHARES
    from .steel import KEY as SMITH
    from .steel_control import updated_cases,official_joint
    from shared import HERE
    from legacy_checks import signal
    original=assess.more;roster={k:ctx.names[k]['class_name'] for k in (key,REF,FIXED)}
    selected=list(roster);t=lv
    with ExitStack() as st:
        if key==SMITH and lv>=3:
            st.enter_context(patch.object(assess,'more',lambda c,axis,base:updated_cases(c,axis,base,original(c,axis,base))));assess.fixed_panel.cache_clear();panel.cache_clear()
        physical('current',lv,selected,folder,legal_roster=roster)
    panels=json.loads(gzip.decompress((folder/f'current-{lv}.json.gz').read_bytes()))
    def deck(who,level):
        actual='Bard' if who==FIXED else who
        share=SHARES.get(ctx.names[who]['class_name'],0.) if who not in (REF,FIXED) else 0.
        for w,choices in BASE_CAREERS(actual,level):
            yield w*(1-share),choices
            if share:yield w*share,tuple(paid_card(c) for c in choices)
    roster=ward.inputs(selected,[lv],deck);file=folder/'ward-inputs.json';file.write_text(packed(roster),'utf8')
    with patch.object(ward,'CACHE',folder):
        v=ward.physics((file,lv and __import__('common').tier(lv)-1,831127,128,2048))
    out={}
    for who,level,options in roster['families']:
        wards=[];alarms=[0.]*24
        for n in range(16):
            q=[0.,0.]
            for ps,aa,w in options:
                choices=[v[i][n] for i in ps]
                q[0]+=w*max(choices,key=lambda b:b['screen'])['values'][7];q[1]+=w*max(choices,key=lambda b:b['defenseScreen'])['defense'][0]
                if n==0:
                    sigs=[signal(roster['alarms'][a]) for a in aa]
                    for i in range(24):alarms[i]+=w*max(a[i] for a in sigs)
            wards.append(q)
        civic=[v[-1] for v in cv.one(who,[lv],deck)]
        joint=[r[-3:] for r in jt.one(who,[lv],deck)]
        if who==SMITH and lv>=3:joint=official_joint(lv)[1]
        out[who]={'panel':[panels[who][str(i)] for i in range(11)],'ward':wards,'alarm':alarms,'civil':civic,'joint':joint}
    return out

def publisher(ctx,key,lv,mode,folder,flags):
    import legacy_checks as deck
    from parity_controls import ward_engine,enable_surge_relay
    from .control_worker import _published
    from .harvest_patch import HARVEST,WIND
    from .arcana import THEURGY
    from .heliana import TARGETS as HEL
    from .missiles import TARGETS as MM
    import characters as chars
    owner,var=split(key);related=var=='related';kind=ctx.executable(key,lv)
    if var=='paid':owner=key
    original=deck.counterfactual
    def actual(k,l,rel):
        if k!=owner or kind!='warlord316':yield from original(k,l,rel);return
        from warlord_pack_cards import choices
        yield from choices(k,l,rel)
    with ExitStack() as st:
        def set_(obj,name,fn):st.enter_context(patch.object(obj,name,fn))
        set_(deck,'counterfactual',actual)
        base=ward_engine(folder);enable_surge_relay(emit_source=False)
        if kind in ('residual','mobility','incoming'):
            import parity_residual_legacy as resid
            from parity_residual_probes import install as secondary
            secondary();resid.add_deal_solver(deck)
            with patch.object(resid,'WORK',folder):base=resid.prepare_guard().parent
            normal=deck.fieldpack
            @cache
            def real_field(c):
                routes,g,sig=normal(c);rows=list(routes);k=getattr(c,'key','')
                if c.lv>=11 and k in resid.PATHS:
                    what,name,reach=resid.PATHS[k];rows.append((name,what,'residual/'+what,'bonus' if what=='saintAura' else 'passive',0,0,1,4,reach,0,1,0,0))
                if c.cls=='Gunslinger' and c.lv>=18:rows.append(('Bite the Bullet／额外机动','dedicatedGrit','residual/deft','maneuver',c.lv,1,12,1,0,0,1,0,0))
                return tuple(sorted(set(rows))),g,sig
            set_(deck,'fieldpack',real_field)
        set_(deck,'LEG',base)
        if owner==HARVEST:
            previous=deck.fieldpack
            @cache
            def allowed(c):
                actions,g,s=previous(c)
                return tuple(v for v in actions if getattr(c,'key','')!=HARVEST or v[0]!=WIND+'／祈愿复制'),g,s
            set_(deck,'fieldpack',allowed)
        if var=='selective':
            from valda_selective import DROP,NEW
            descriptor=chars.PublishedCard.sheet_data;getter=getattr(descriptor,'fget',None) or descriptor.func
            @cache
            def selective(card):
                choice,*tail=getter(card)
                if getattr(card,'key','')==owner and card.lv>=3:choice=tuple(NEW if n==DROP else n for n in choice)
                return (choice,*tail)
            set_(chars.PublishedCard,'sheet_data',property(selective))
        source_case=ctx.names[key]
        if lv<3 and source_case['class_name'] in __import__('library').CORE and not source_case['base']:
            # Subclass features cannot be used before actual access. Keep a real
            # same-class comparison present for the preclass inheritance in runlevel.
            refclass=source_case['class_name'];baseline=__import__('characters').paid_baseline(refclass)
            set_(deck,'CORE',tuple(dict.fromkeys(('Bard',refclass))))
            set_(deck,'SHARES',{refclass:ctx.paid.SHARES[refclass]} if refclass in ctx.paid.SHARES else {})
        else:
            # counterfactual() uses CORE to distinguish a native class card
            # from an expanded subclass. Do not turn the control into the latter.
            native=(owner,) if owner in __import__('library').CORE else ()
            set_(deck,'CORE',tuple(dict.fromkeys(('Bard',*native))))
            set_(deck,'SHARES',{})
        keep_shelves=deck.paired_shelves
        set_(deck,'paired_shelves',lambda s: (related,) if getattr(s,'key','')==owner else (False,))
        set_(deck,'targets_for',lambda l,want: [owner])
        deck.runlevel((lv,[owner],folder));deck.guardlevel((lv,[owner],folder))
        allrows=json.loads(gzip.decompress((folder/'legacy'/f'level-{lv}.json.gz').read_bytes()))
        rawname=owner+LINKED if related else owner
        out={k:allrows[k if k!=key else rawname] for k in (key,REF,'Bard')}
        # The counterfactual 11-axis runner also applies the funded SCC parents.
        for k,row in out.items():
            if lv<3 and k==key and source_case['class_name'] in __import__('library').CORE and not source_case['base']:continue
            here,linked=(owner,related) if k==key else (k,False)
            row['panel'],transport=_published(here,lv,linked,flags if kind=='warlord316' and k==key else ())
            row['civil']=[*row['civil'][:2],*transport]
        if key in (*HEL,*MM) and lv>=3:
            from .heliana_control import evaluate
            special=evaluate(folder,key,lv,mode,only=True);w=special['special']
            out[key].update(panel=special['panel'],ward=w['ward'],joint=w['joint'],alarm=w['alarm'],civil=[*w['seal'],*special['transport']])
        if key==THEURGY and lv>=3:
            from .arcana_control import verify_level
            p,ts=verify_level(folder,lv,scc=mode,panel_only=True);out[key].update(panel=p,civil=[*out[key]['civil'][:2],*ts])
        return out

def measure(work,key,lv,*,scc='on',flags=FLAGS,publisher_seat=False):
    """One process per (rules,identity,level) isolates source-era Python Card hooks."""
    work=Path(work).resolve();work.mkdir(parents=True,exist_ok=True)
    with Cold(work,publisher=publisher_seat) as ctx:
        co=ctx._cohort(key,lv)
        from parity_probe_cards import install
        install(scc)
        if co==0:raw=official(ctx,key,lv,scc,work)
        else:raw=publisher(ctx,key,lv,scc,work,flags)
    counts={'panel':44,'ward':32,'alarm':24,'civil':6,'joint':36}
    def count(xs):return sum(count(x) for x in xs) if isinstance(xs,(tuple,list)) else 1
    for who,values in raw.items():
        for x,n in counts.items():
            if count(values[x])!=n:raise ValueError(('incomplete raw controls',who,x))
    return {'complete':True,'identity':key,'level':lv,'regime':scc,'authority':'printed fixed-card choices, independent task rules and guard simulator','counts_per_seat':counts,'outcomes':raw}

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('work',type=Path);a.add_argument('identity');a.add_argument('level',type=int);a.add_argument('--scc',default='on',choices=('on','off'))
    q=a.parse_args();out=measure(q.work,q.identity,q.level,scc=q.scc)
    path=q.work/'controlled.json.gz';atomic_bytes(path,gzip.compress(packed(out).encode(),mtime=0));print(json.dumps({'file':str(path),'seats':sorted(out['outcomes']),'sha256':hashlib.sha256(path.read_bytes()).hexdigest()},ensure_ascii=False))
