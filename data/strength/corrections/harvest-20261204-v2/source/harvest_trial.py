"""One printed-domain and one paid preparation. Never use a maximum-choice sensitivity as its adoption rate."""
from __future__ import annotations
from collections import Counter
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
import gzip,hashlib,json,math,os,time
from copy import deepcopy
from .cold_cards import options as fresh_options
from ..function.core import packed,tier
from ..function.store import FunctionStore
from ..function.replay import envelope,options,packet,execute
from ..storage import atomic_bytes

KEY='Wizard/Theurgy/Harvest Domain/CrookedMoon24'
WIND='Summer Winds'
GROUP='source-printed-summer-winds'
def sha(p):
    with Path(p).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
def hash_block(a):return hashlib.sha256(packed(a).encode()).hexdigest()
def canon(a):return json.dumps(a,sort_keys=True,separators=(',',':'),ensure_ascii=False)

class Changed:
    def __init__(self,f):
        self.base=f;self.audit={}
    def __getattr__(self,k):return getattr(self.base,k)
    def prepared(self,k,l,win,stock,*,cohort=None):
        rows=list(self.base.prepared(k,l,win,stock,cohort=cohort))
        if k!=KEY:return rows
        fixed=fresh_options(k,l,win,stock)
        if len(rows)!=len(fixed):raise ValueError(('independent menu size',l,win,stock,len(rows),len(fixed)))
        output=[];held=0.;acquired=0.;drops=Counter()
        for stored,(mass,group) in zip(rows,fixed,strict=True):
            if abs(stored['weight']-mass)>1e-12:raise ValueError('unmatched investment')
            after=[]
            for old,p in zip(stored['profiles'],group,strict=True):
                if not all(canon(old[v])==canon(p[v]) for v in ('stat','slots','ac','gear','evocation','hp','level','mode','short','trained')):raise ValueError('another selection changed')
                previous,new=set(old['releasable']),set(p['releasable'])
                if WIND in previous:raise ValueError('source edition already includes the paid selection')
                if WIND in old['shortBook'] or WIND in old['longBook']:acquired+=mass/len(group)
                if WIND not in new:
                    if new!=previous:raise ValueError(('unrelated exchange',l,win,stock,new^previous))
                    after.append(old);continue
                if l<5 or WIND not in old['shortBook'] or WIND not in old['longBook'] or new-previous!={WIND} or len(previous-new)!=1:raise ValueError('missing authorized domain purchase')
                drop,=previous-new
                if not any(drop==n for n in old['known']):raise ValueError('the previously prepared spell was not held')
                rec=dict(old);pub=dict(old['publication']);assert pub.get('source')=='UAWizardRevisited'
                for field in ('known','releasable'):
                    delta=(set(p[field])-set(old[field]),set(old[field])-set(p[field]))
                    if delta[0]!={WIND} or delta[1] not in ({drop},set()):raise ValueError(('other spell delta',l,field,delta))
                    rec[field]=list(dict.fromkeys([WIND if n==drop else n for n in rec[field]]+([drop] if drop in p[field] else [])))
                    if set(rec[field])!=set(p[field]):raise ValueError(('spell set mismatch',l,field))
                for field in ('innateKnown',):
                    pub[field]=list(p['publication'][field])
                pub['namedGrants']=sorted(set(pub.get('namedGrants',()))|{WIND})
                # The replay first restores the pre-SCC selection when it
                # enters either world. Keep the freshly paid spell in THAT
                # same snapshot, including the actual donor of the SCC slot.
                # A new surface list with the previous source silently refunds
                # the exchange in the scout branch.
                for mark in ('barbsSource','barbsPayment'):
                    if mark in p:rec[mark]=deepcopy(p[mark])
                    else:rec.pop(mark,None)
                rec['publication']=pub;after.append(rec);drops[drop]+=mass/len(group);held+=mass/len(group)
            output.append({**stored,'profiles':after})
        target=1/6 if l>=5 else 0.
        if abs(held-target)>1e-10 or abs(acquired-2*target)>1e-10:raise ValueError(('wrong ownership share',l,win,stock,held,acquired))
        self.audit[win,stock]=dict(prepared=held,book=acquired,paid=dict(drops))
        return output

def verified_release(directory):
    from ..storage import PUBLIC
    root=Path(directory);release=json.loads((PUBLIC/'current.json').read_bytes())
    actual=root/'release.json'
    if not actual.is_file():raise ValueError('A hydrated signed release is required.')
    document=json.loads(actual.read_bytes());v=document.get('version','')
    if not v or Path(v).name!=v:raise ValueError('invalid release label')
    canonical=PUBLIC/'releases'/v/'release.json'
    if not canonical.is_file() or sha(canonical)!=sha(actual) or (v==release['release'] and sha(actual)!=release['manifest_sha256']):
        raise ValueError('Input does not match the published manifest of the selected edition.')
    return document

def trial(directory,out,lv,*,quick=False):
    from ..function.kernel import materialize
    directory=Path(directory);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    rel=verified_release(directory);n=64 if quick else 512;screen=16 if quick else 48
    for file in ('function.sqlite3',f'function-l{lv:02}.sqlite3','function-current.sqlite3'):
        if sha(directory/file)!=rel['files'][file]['sha256']:raise ValueError(('unverified active participant sources',file))
    output=out/f'L{lv:02}{"-smoke" if quick else ""}.json.gz'
    start=time.monotonic()
    with FunctionStore(directory) as f:
        view=Changed(f);opt=options(envelope({'resources':[]}));first=(tier(lv)-1)*5
        co=f._cohort(KEY,lv);env,share=f._region(KEY,lv);assert co==1 and share==0
        history=f.observations(KEY,lv,'standard',cohort=co)
        prev_day={(r['di'],r['team'],r['rep']):r for r in history['days']};prev_field={(r['job'],r['branch'],r['locked']):r for r in history['fields']}
        jobs=[];names=[]
        if not quick:
            for d in range(first,first+5):
                for sh,team in enumerate(('mixed','bard')):
                    for r,seed in enumerate((870251,431887)):
                        jobs.append(dict(kind='day',task=d,days=[d],team=team,seed=seed,train=(290117,913991)[r],policies=[0,1,2,3]))
                        names.append(('day',d,sh,r))
        for i,b,h in sorted(prev_field):
            if quick and (i,b,h)!=(11,0,0):continue
            for r,seed in enumerate((1512201,8804107)):
                jobs.append(dict(kind='field',task=i,branch=b,locked=bool(h),seed=seed,train=492713,policies=[2,0,1] if i<3 else [0]))
                names.append(('field',i,b,h,r))
        sides={};requests={}
        for label,store in (('before',f),('after',view)):
            rule,q=packet(store,KEY,lv,'standard','mixed',opt,task=f'day.{first}',variant='after',samples=n,screen=screen,trace_samples=0)
            sp=q['world']['spells'].get(WIND)
            if not sp or sp['level']!=2:raise ValueError('missing actual second-level spell')
            if label=='after':
                # The old publication table only listed the Sowing branch. Its
                # binder derives each actor's namedGrants from that table and
                # the actor's actual learned/prepared spells. Do not grant a
                # Crooked Moon shelf, a Wish copy or a spell to the other branches.
                table=q['world']['publishedTables'][KEY]
                if table['books']!=['UAWizardRevisited'] or WIND in table['named']:raise ValueError(('unexpected previous shelf',table))
                table['named']=[*table['named'],WIND]
            q.update(jobs=jobs,seats=['candidate'])
            if label=='after':
                from .harvest_entry import validate_both
                final_entry=validate_both(f,view,lv,q)
            requests[label]=hash_block(q)
            sides[label]=execute(f,(rule,q))
        ds=[];fs=[];mismatch=[]
        for ix,tag in enumerate(names):
            b=sides['before'][ix]['seats']['candidate'];a=sides['after'][ix]['seats']['candidate']
            if tag[0]=='day':
                old=prev_day[tag[1:]];baseline=[old[v] for v in ('success','combat','civil','primary_rate','secondary_rate','both_rate')]
                if not quick and any(abs(x-y)>2e-9 for x,y in zip(b['mean'][:6],baseline,strict=True)):mismatch.append((tag,'day',baseline,b['mean'][:6]))
                ds.append([*tag[1:],b['policy'],a['policy'],b['mean'],a['mean'],old['source']])
            else:
                old=prev_field[tag[1:-1]];expected=old[('a','b')[tag[-1]]]
                if not quick and abs(b['mean'][0]-expected)>2e-9:mismatch.append((tag,'field',expected,b['mean'][0]))
                fs.append([*tag[1:],b['policy'],a['policy'],b['mean'][0],a['mean'][0],old['source']])
        result=dict(identity=KEY,level=lv,release=rel['version'],samples=n,screen=screen,field_screen=screen,
                    before_after_inputs=requests,physical_sources={'existing_engine':materialize(f,'standard').name,'print':'CrookedMoon24 p.133','rule_program':sha(Path(__file__))},
                    spending=[dict(window=i,stock=j,**r)for (i,j),r in sorted(view.audit.items())],actual_scc_entry=final_entry,days=ds,fields=fs,mismatches=mismatch,
                    changed=sum(v[-2]!=v[-3] for v in fs)+sum(v[-2]!=v[-3] for v in ds),seconds=time.monotonic()-start)
        if not quick and mismatch:output=output.with_name(output.name+'.mismatch.gz')
        atomic_bytes(output,gzip.compress(packed(result).encode(),compresslevel=5,mtime=0))
        if mismatch:raise ValueError(('Not source-equivalent; no results accepted',lv,len(mismatch),mismatch[:2]))
        print(lv,'changed coordinates',result['changed'],'of',len(ds)+len(fs),f'{result["seconds"]:.1f}s',flush=True)
        return output
if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('directory',type=Path);p.add_argument('output',type=Path);p.add_argument('levels',nargs='+',type=int);p.add_argument('--quick',action='store_true')
    a=p.parse_args()
    for lv in a.levels:trial(a.directory,a.output,lv,quick=a.quick)
