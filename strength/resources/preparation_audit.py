"""Find preparations which are actually lost when a paid character passes through the SCC normalizer twice."""
from pathlib import Path
from collections import Counter,defaultdict
from types import ModuleType
import json,gzip,hashlib,zlib
from ..function.store import FunctionStore
from ..function.replay import frozen_profile
from ..storage import atomic_bytes,write_json
from .harvest_trial import sha,verified_release
F=('known','releasable','free','longBook','shortBook','ritual','arcanum','mastery','flex')
def parts(p):
    return {**{k:set(p.get(k,())) for k in F},'innateKnown':set((p.get('publication') or {}).get('innateKnown',()))}
def changes(p,q):
    a,b=parts(p),parts(q)
    return {k:{'lost':sorted(a[k]-b[k]),'gained':sorted(b[k]-a[k])} for k in a if a[k]!=b[k]}
def digest(a):return hashlib.sha256(json.dumps(a,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
def old_chef(out):
    import strength.function.heliana as current
    folder=out/'source';folder.mkdir(exist_ok=True,parents=True)
    path=folder/'heliana-before-snapshot-repair.py'
    if not path.exists():atomic_bytes(path,Path(current.__file__).read_bytes())
    module=ModuleType('strength.function._audited_heliana');module.__package__='strength.function';module.__file__=str(path)
    exec(compile(path.read_text('utf8'),str(path),'exec'),module.__dict__)
    return module,path
def chef(directory,out):
    directory,out=map(Path,(directory,out));v=verified_release(directory);out.mkdir(parents=True,exist_ok=True)
    module,path=old_chef(out);cases={};rows=[];indices={};stat=Counter()
    with FunctionStore(directory)as store:
        for k in module.TARGETS:
            for lv in range(1,21):
                for w in range(4):
                    for g in range(4):
                        group=list(store.prepared(k,lv,w,g,cohort=1))
                        for mode in ('on','off'):
                            total=0.;details=[]
                            for card in group:
                                assert len(card['profiles'])==1 # actual paid programme here has no alternative within an offer
                                src=card['profiles'][0];sig=card['profile_keys'][0]
                                with_scc=frozen_profile(src,mode)
                                for fraction,p in module.portfolio(with_scc,k):
                                    reward=card['weight']*fraction
                                    if not p.get('barbsSource'):continue
                                    stat['paths_with_saved_payment']+=1
                                    final=frozen_profile(p,mode)
                                    c=changes(p,final)
                                    if not c:continue
                                    h=digest([sig,mode,sorted(p.get('known',())),sorted(p.get('releasable',())),c])
                                    cases[h]=dict(original_input=sig,final_input=digest(final),expected_input=digest(p),spells=c)
                                    total+=reward;details.append([h,reward])
                            rows.append([k,lv,w,g,mode,total,details])
        for k in module.TARGETS:indices[k]=[(lv,round(min(r[5] for r in rows if r[0]==k and r[1]==lv and r[4]=='on'),12),round(max(r[5] for r in rows if r[0]==k and r[1]==lv and r[4]=='on'),12),round(min(r[5] for r in rows if r[0]==k and r[1]==lv and r[4]=='off'),12),round(max(r[5] for r in rows if r[0]==k and r[1]==lv and r[4]=='off'),12))for lv in range(1,21)]
    record=dict(complete=True,edition=v['version'],release_sha256=sha(directory/'release.json'),source_sha256=sha(path),counts=dict(stat),family_weight_ranges=indices,rows=rows,case_dictionary=cases)
    dest=out/'chef-entry-scan.json.gz';atomic_bytes(dest,gzip.compress(json.dumps(record,ensure_ascii=False,separators=(',',':')).encode(),mtime=0));print(sha(dest),len(cases),indices,flush=True)
def raw(directory,out):
    directory,out=map(Path,(directory,out));v=verified_release(directory);out.mkdir(parents=True,exist_ok=True)
    seen=Counter();bad=[];allowed=set()
    import csv,sqlite3
    with (directory/'public-scope.csv').open(encoding='utf-8-sig')as f:allowed={r['identity']for r in csv.DictReader(f)if r['status']=='included'}
    with FunctionStore(directory)as st:
        actor={z['id']:k for k,z in st.names.items()}
        for lv in range(1,21):
            path=directory/f'function-l{lv:02}.sqlite3';assert sha(path)==v['files'][path.name]['sha256']
            con=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
            try:
                pools=defaultdict(set)
                for aid,blob in con.execute('select actor,choices from selection'):
                    k=actor[aid];bare=k.split(' [',1)[0].removesuffix('@paid-drops')
                    if bare not in allowed and bare not in ('Ref','Bard@fixed'):continue
                    for i in json.loads(zlib.decompress(blob)):pools[i].add(k)
                facets={}
                def decode(a):
                    flag,i=a
                    if not flag:return i
                    if i not in facets:facets[i]=json.loads(zlib.decompress(con.execute('select value from facet where id=?',(i,)).fetchone()[0]))
                    return facets[i]
                for i,sig,blob in con.execute('select id,sig,profile from choice'):
                    if i not in pools:continue
                    seen['actual_distinct_profile_levels']+=1;d=json.loads(zlib.decompress(blob))
                    if not d.get('barbsSource') or not decode(d['barbsSource']):continue
                    seen['has_source_to_restore']+=1
                    p={k:decode(d[k])for k in ('cls','level','barbsSource','barbsPayment',*F) if k in d}
                    pub=d.get('publication')
                    if isinstance(pub,dict):p['publication']={k:decode(pub[k]) for k in ('innateKnown',) if k in pub}
                    on=frozen_profile(p,'on');off=frozen_profile(p,'off')
                    for name,old,new in [('stored→on',p,on),('on→on',on,frozen_profile(on,'on')),('off→off',off,frozen_profile(off,'off')),('off→on',on,frozen_profile(off,'on'))]:
                        d0=changes(old,new)
                        if d0:bad.append(dict(level=lv,source=sig,roles=sorted(pools[i]),arm=name,differences=d0))
            finally:con.close()
    record=dict(complete=True,edition=v['version'],ambiguous_or_modified=bad,counts=dict(seen),scope=len(allowed),note='Unchanged stored choices, including related and fixed comparison seats. Published conditional treatments are checked separately.')
    dest=out/'raw-source-scan.json.gz';atomic_bytes(dest,gzip.compress(json.dumps(record,ensure_ascii=False,separators=(',',':')).encode(),mtime=0));print(sha(dest),seen,len(bad))
def nova(directory,out):
    from ..function.official_plans import apply,plans,SOURCE
    from ..function.core import tier
    directory,out=map(Path,(directory,out));v=verified_release(directory);out.mkdir(parents=True,exist_ok=True)
    scopes=plans();stats=Counter();bad=[];audited=set();all_roles=set();counter=Counter()
    with FunctionStore(directory)as st:
        for lv in range(1,21):
            selected={k for (k,t),plan in scopes.items() if t==tier(lv) and plan=='off' and k in st.names}
            for key in (selected|{'Bard@fixed','Ref'} if selected else set()):
                for win in range(4):
                    for kit in range(4):
                        rows=list(st.prepared(key,lv,win,kit,cohort=0))
                        if not rows:continue
                        all_roles.add((key,lv))
                        for row in rows:
                            for sig,raw in zip(row['profile_keys'],row['profiles'],strict=True):
                                coordinate=lv,sig
                                if coordinate in audited:continue
                                audited.add(coordinate)
                                for mode in ('on','off'):
                                    p=frozen_profile(raw,mode);q=apply({'world':{'spells':{'Holy Nova':{}},'clericList':['Holy Nova']},'profiles':[p]},'off')
                                    changed=q['profiles'][0]
                                    if not changes(p,changed):continue
                                    stats['actually_removed_or_refunded']+=1
                                    if p.get('barbsSource'):stats['also_has_saved_scc_payment']+=1
                                    final=frozen_profile(changed,mode);diff=changes(changed,final)
                                    if diff:
                                        bad.append(dict(level=lv,actual_identity=key,actor=p['cls'],mode=mode,input=sig,
                                            expected=digest(changed),reentered=digest(final),difference=diff,
                                            nova_available_in_world='Holy Nova' in q['world']['spells'],refund_lost='Banishment' in set(changed['known'])-set(final['known'])))
    result=dict(complete=True,release=v['version'],source=sha(SOURCE),entry_program=sha(Path(__file__)),policy='Only actually selected off-policy days. Reserve changes the world, but never edits the learned spell lists.',real_slots=list(sorted(all_roles)),
                distinct_underlying_profile_levels=len(audited),modes=['on','off'],counts=dict(stats),reentries=bad)
    dest=out/'official-nova-entry-check.json.gz';atomic_bytes(dest,gzip.compress(json.dumps(result,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
    print(sha(dest),len(audited),stats,'changes',len(bad),'lost paid refunds',sum(x['refund_lost']for x in bad))
if __name__=='__main__':
    import sys
    {'raw':raw,'chef':chef,'nova':nova}[sys.argv[1]](*sys.argv[2:])
