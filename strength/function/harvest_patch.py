"""Publish the paid Growing-domain preparation as an isolated update to a signed release."""
from collections import Counter
from contextlib import closing
import argparse,gzip,hashlib,json,math,os,shutil,sqlite3,tempfile
from pathlib import Path
from .core import MODULES,ROOT,packed,sha,tier
from strength.storage import PUBLIC,atomic_bytes,write_json

HARVEST='Wizard/Theurgy/Harvest Domain/CrookedMoon24'
WIND='Summer Winds'
PROVENANCE=900006
PARENT='v2.41.4-strength-b79e12fca8d74aa8'
RAW=ROOT/'data/strength/corrections/harvest-20261204'
CORE_FILES=('function.sqlite3','function-current.sqlite3','function-current-verification.json','function-damage-gates.sqlite3','function-damage-gates.json',
            'function-13-base-gates.json','function-damage-gates-migration.json','function-counterfactual.json','function-manifest.json','function-class-facets.json')
READ_FILES=('baseline.sqlite3','public-scope.csv','function-class-facets.sqlite3',*[f'function-l{i:02}.sqlite3' for i in range(1,21)])
SCHEMA='''CREATE TABLE harvest_choice(lv INTEGER,window INTEGER,stock INTEGER,ordinal INTEGER,alternative INTEGER,previous TEXT,revised TEXT,
 PRIMARY KEY(lv,window,stock,ordinal,alternative)) WITHOUT ROWID;
 CREATE TABLE harvest_profile(sig TEXT PRIMARY KEY,previous TEXT,profile BLOB) WITHOUT ROWID;
 CREATE TABLE harvest_off(lv INTEGER PRIMARY KEY,source TEXT,observations BLOB) WITHOUT ROWID;'''


def read(path):return json.loads(path.read_bytes())
def unpack(path):return json.loads(gzip.decompress(path.read_bytes()))
def sparse_compare(old,new):
    if isinstance(old,(float,int)) and isinstance(new,(float,int)):return abs(old-new)<=2e-9
    if isinstance(old,dict) and isinstance(new,dict):return old.keys()==new.keys() and all(sparse_compare(old[k],new[k]) for k in old)
    if isinstance(old,(list,tuple)) and isinstance(new,(list,tuple)):return len(old)==len(new) and all(sparse_compare(a,b) for a,b in zip(old,new))
    return old==new


def inputs(public,raw):
    from strength.release import hydrate
    note=read(raw/'harvest-current-ready.json');parent=public/'releases'/note['edition']/'release.json'
    if note['edition']!=PARENT or note['identity']!=HARVEST or not note['complete'] or note['release_sha256']!=sha(parent):
        raise ValueError('Published Harvest comparison or its immutable parent differs')
    for name,signature in note['files'].items():
        if Path(name).name!=name or sha(raw/name)!=signature:raise ValueError(('changed paired Harvest observation',name))
    return hydrate(public,(*CORE_FILES,*READ_FILES),version=PARENT),note


def raw_inputs(base,db,lv,transform=None):
    from strength.resources.harvest_trial import Changed
    from .build import encode
    checker=(transform or Changed)(base);n=0
    for win in range(4):
        for stock in range(4):
            old=list(base.prepared(HARVEST,lv,win,stock,cohort=1));after=checker.prepared(HARVEST,lv,win,stock,cohort=1)
            actor=base.names[HARVEST]['id'];shard=base.shards[tier(lv)]
            order=[v[0] for v in shard.execute('SELECT ordinal FROM selection WHERE actor=? AND lv=? AND window=? AND stock=? AND cohort=1 ORDER BY ordinal',(actor,lv,win,stock))]
            for slot,left,right in zip(order,old,after,strict=True):
                for j,(sig,a,b) in enumerate(zip(left['profile_keys'],left['profiles'],right['profiles'],strict=True)):
                    if a==b:continue
                    if WIND in a['releasable'] or WIND not in b['releasable']:raise ValueError(('unexpected funded spell exchange',lv,win,stock,sig))
                    new=hashlib.sha256(packed(b).encode()).hexdigest();compressed=encode(b)
                    db.execute('INSERT OR IGNORE INTO harvest_profile VALUES(?,?,?)',(new,sig,compressed))
                    if db.execute('SELECT profile FROM harvest_profile WHERE sig=?',(new,)).fetchone()[0]!=compressed:raise ValueError('funded profile identity collision')
                    db.execute('INSERT INTO harvest_choice VALUES(?,?,?,?,?,?,?)',(lv,win,stock,slot,j,sig,new));n+=1
    return n


def insert_actual(base,db,raw,lv):
    from .build import encode
    a=unpack(raw/f'L{lv:02}.json.gz');b=unpack(raw/f'L{lv:02}.control.gz')
    if a['mismatches'] or b['mismatch'] or a['samples']!=512 or a['screen']!=48 or set(a['before_after_inputs'])!={'before','after'}:raise ValueError(('unverified paired scope',lv))
    old_days,old_fields,old_ctl=base._data(1,HARVEST,lv,'standard',0)
    if base._region(HARVEST,lv)[1]!=0 or len(a['days'])!=len(old_days) or len(a['fields'])!=2*len(old_fields):raise ValueError(('incomplete actual environment',lv))
    if not sparse_compare(b['before'],old_ctl['panel']) or not sparse_compare(b['before'],b['after']):raise ValueError(('controlled cells have a different trace',lv))
    for kind in ('ward','civil','joint','alarm'):
        if not sparse_compare(b['before_all'][kind],old_ctl[kind]) or not sparse_compare(b['before_all'][kind],b['after_all'][kind]):raise ValueError(('independent before/after mismatch',lv,kind))
    db.execute('INSERT INTO accepted VALUES(?,?,?,?,?,?,?)',(HARVEST,lv,PROVENANCE,encode(b['after']),encode(b['after_all']['civil']),sha(raw/f'L{lv:02}.json.gz'),sha(raw/f'L{lv:02}.control.gz')))
    db.execute('INSERT INTO additional VALUES(?,?,?,?,?)',(HARVEST,lv,*(encode(b['after_all'][kind]) for kind in ('ward','alarm','joint'))))
    seen=set();changed_day=0;changed_field=0;changed_success=0
    for di,team,rep,old_policy,policy,prior,actual,source in a['days']:
        key=di,team,rep;arch=old_days[key]
        if key in seen or not sparse_compare(prior[:6],[arch[n] for n in ('success','combat','civil','primary_rate','secondary_rate','both_rate')]):raise ValueError(('original day did not reproduce',lv,key))
        seen.add(key);changed_day+=not sparse_compare(actual,prior);changed_success+=abs(actual[0]-prior[0])>1e-11
        db.execute('INSERT INTO day_result VALUES(?,?,?,?,?,?,?)',(HARVEST,lv,di,team,rep,policy,packed(actual)))
    if seen!=set(old_days):raise ValueError(('incomplete days',lv))
    bins={}
    for idx,side,locked,rep,old_policy,policy,prior,actual,source in a['fields']:
        key=idx,side,locked;old=old_fields[key]
        if not sparse_compare(prior,old[('a','b')[rep]]):raise ValueError(('original field did not reproduce',lv,key,rep))
        row=bins.setdefault(key,[policy,None,None]);changed_field+=abs(actual-prior)>1e-11
        if row[0]!=policy or row[1+rep] is not None:raise ValueError(('field policies/confirmations',lv,key))
        row[1+rep]=actual
    if set(bins)!=set(old_fields) or any(None in r for r in bins.values()):raise ValueError(('incomplete fields',lv))
    db.executemany('INSERT INTO field_result VALUES(?,?,?,?,?,?,?,?)',((HARVEST,lv,*k,*v) for k,v in bins.items()))
    return changed_day,changed_field,changed_success


def support(work,key=HARVEST,previous=None,*,compare_migration=False,case='harvest-current-ready.json'):
    from .store import FunctionStore,connection
    from .gates import functional,decide
    from .damage_gates import JOINT,NORMAL
    with FunctionStore(work) as f,FunctionStore(previous or work) as oldstore,closing(connection(work/'function-damage-gates.sqlite3')) as original:
        all_gates={};per_level=[];diffs=[];tier_records=[];formal=[]
        for lv in range(1,21):
            for team in ('mixed','bard'):
                old=oldstore.level_vector(key,lv,'standard',team,rules='current' if previous and not compare_migration else None);now=f.level_vector(key,lv,'standard',team,rules='current')
                ds={g:now['modules_pp'][g]-old['modules_pp'][g] for g in MODULES}
                if any(abs(v)>1e-11 for v in ds.values()):diffs.append({'identity':key,'level':lv,'team':team,'environments':['standard','setting'],'setting_share':0.,
                    'before_pp':old['total_pp'],'current_pp':now['total_pp'],'delta_pp':now['total_pp']-old['total_pp'],'modules':ds})
            h=original.execute('SELECT * FROM level_predicate WHERE who=? AND lv=?',(key,lv)).fetchone()
            if not h:raise ValueError(('missing signed independent damage marginal',lv))
            for mode in (0,2):
                events=functional(f if mode or not previous else oldstore,key,lv,mode=2 if previous and not mode else mode)
                for label,p,amount in ((NORMAL,h['current_N'],h['current_second_gap_pp']),(JOINT,h['current_joint'],h['joint_without_N_pp'])):
                    events.append({'predicate':label,'passed':bool(p),'direct':amount,'threshold':10.,'evidence':['same six N and same independently probed joint geometry',lv]})
                all_gates[lv,mode]=events
                if mode==2:per_level.extend((key,lv,e['predicate'],packed(e)) for e in events)
        for t in range(1,5):
            levels=[lv for lv in range(1,21) if tier(lv)==t]
            arms=[decide([all_gates[lv,mode] for lv in levels]) for mode in (0,2)]
            for env in ('standard','setting'):
                o=original.execute('SELECT * FROM gate_tier WHERE who=? AND tier=? AND environment=?',(key,t,env)).fetchone();prev=json.loads(o['record'])
                if o['cap_start_score']!=arms[0]['cap_start_score'] or set(prev['after'])!=set(arms[0]['witnesses']) or prev['after_inherited_parent'] is not None:
                    raise ValueError(('previous gate does not match the same career evidence',t,env,prev,arms[0]))
                a,b=arms;raw={'before':a,'after':b,'basis':'same candidate, ordinary/FIXED Bard and 13 ordinary class peers; the changed preparation has zero setting weight; six paid personal lanes and original special tests are identical'}
                tier_records.append((key,t,env,b['cap_start_score'],packed(raw)))
                record={**prev,'after':sorted(b['witnesses']),'after_votes':dict(sorted(b['votes'].items())),'paid_preparation_evidence':case}
                formal.append((b['cap_start_score'],packed(record),key,t,env))
        return diffs,per_level,tier_records,formal


def compile_patch(output,public=PUBLIC,raw=RAW):
    from .store import FunctionStore
    from .build import encode
    root=Path(output).resolve();root.mkdir(parents=True,exist_ok=True);public=Path(public).resolve();raw=Path(raw).resolve()
    base,controls=inputs(public,raw);base_manifest=read(public/'releases'/PARENT/'release.json')
    original=read(base/'function-current-verification.json')
    if original['sha256']!=sha(base/'function-current.sqlite3') or HARVEST in original['changes_coverage']:raise ValueError('This patch must apply to its signed predecessor')
    with tempfile.TemporaryDirectory(dir=root,prefix='.harvest-') as tmp:
        work=Path(tmp)
        for n in READ_FILES:
            try:os.link(base/n,work/n)
            except OSError:shutil.copyfile(base/n,work/n)  # OneDrive won't hardlink across protection domains.
        for n in CORE_FILES:shutil.copyfile(base/n,work/n)
        # Reproduce the explicitly superseded first comparison only from its
        # original code. Current corrected funding is published by funded_patch.
        import importlib.util
        src=raw/'source/harvest_trial.py';sp=importlib.util.spec_from_file_location('strength.resources._harvest_model_v1',src);mm=importlib.util.module_from_spec(sp);sp.loader.exec_module(mm)
        with FunctionStore(base) as f,closing(sqlite3.connect(work/'function-current.sqlite3')) as db:
            db.executescript(SCHEMA);count=[0,0,0];purchases=0
            for lv in range(5,21):
                dx=insert_actual(f,db,raw,lv);count=[a+b for a,b in zip(count,dx,strict=True)];purchases+=raw_inputs(f,db,lv,mm.Changed)
            if not purchases or count!=[145,95,82]:raise ValueError(('incomplete matched on-worlds',purchases,count))
            off=raw/'scc-off'/'off-ready.json';signed=read(off)
            if not signed['complete'] or signed['edition']!=PARENT or signed['identity']!=HARVEST or signed['all_generated_cells']!=6816:raise ValueError('incomplete SCC counterfactual for the funded choice')
            for lv in range(5,21):
                n=f'level-{lv}.json.gz';file=off.parent/n;v=unpack(file)
                if sha(file)!=signed['files'][n] or set(v)!={HARVEST,'Ref','Bard'}:raise ValueError(('Harvest SCC alternative',n))
                db.execute('INSERT INTO harvest_off VALUES(?,?,?)',(lv,sha(file),encode(v)))
            db.commit()
        with closing(sqlite3.connect(work/'function.sqlite3')) as db:
            db.execute('INSERT INTO evidence VALUES(?,?,?,?,?)',(PROVENANCE,'Theurgy Harvest: paid Summer Winds in the Growing branch',
                     'data/strength/corrections/harvest-20261204/harvest-current-ready.json',sha(raw/'harvest-current-ready.json'),'two independent 512-sample confirmations; 1/6 exchanged preparation, 1/3 acquired in the spellbook'))
            db.commit()
        diffs,per,tier_rows,formal=support(work)
        with closing(sqlite3.connect(work/'function-current.sqlite3')) as db:
            db.executemany('INSERT INTO gate_level VALUES(?,?,?,?)',per)
            db.executemany('INSERT INTO gate_tier VALUES(?,?,?,?,?)',tier_rows);db.commit()
            if db.execute('PRAGMA quick_check').fetchone()!=('ok',):raise ValueError('Harvest functional transaction did not complete')
        cap_changes=[]
        with closing(sqlite3.connect(work/'function-damage-gates.sqlite3')) as db:
            for cap,note,k,t,e in formal:
                before=db.execute('SELECT cap_start_score FROM gate_tier WHERE who=? AND tier=? AND environment=?',(k,t,e)).fetchone()[0]
                if cap!=before:cap_changes.append([k,t,e,before,cap])
                db.execute('UPDATE gate_tier SET cap_start_score=?,record=? WHERE who=? AND tier=? AND environment=?',(cap,note,k,t,e))
            db.commit()
        case=sha(raw/'harvest-current-ready.json');fhash=sha(work/'function-current.sqlite3');gate_sha=sha(work/'function-damage-gates.sqlite3')
        rec=original.copy();changes=[*rec['changes'],*diffs];m=dict(rec['measurements'])
        for k,n in {'actor_levels':16,'additional_controlled_actor_levels':16,'day_confirmations':320,'field_confirmations':1472,'controlled_cases':704,
                    'changed_day_deliveries':count[2],'changed_field_confirmations':count[1]}.items():m[k]=m.get(k,0)+n
        rec.update(sha256=fhash,measurements=m,changes=changes,changes_coverage={**rec['changes_coverage'],HARVEST:list(range(5,21))},
                   gate_levels=rec['gate_levels']+20,current_numeric_caps=rec['current_numeric_caps']+8,gate_changed=[*rec['gate_changed'],*cap_changes],
                   gate_witnesses=[*rec['gate_witnesses'],*[{'identity':k,'tier':t,'environment':e,**json.loads(r)} for k,t,e,cap,r in tier_rows]],
                   harvest_preparation={'source':case,'acquired':1/3,'actually_prepared':1/6,'start':5,'profiles_exchanged':purchases,
                                        'old_functional_source':original['sha256'],'dpr':'The paid fraction is already included in the edition; no damage cells changed.'},
                   evidence_hashes={**rec['evidence_hashes'],'data/strength/corrections/harvest-20261204/harvest-current-ready.json':case})
        write_json(work/'function-current-verification.json',rec);verify_sha=sha(work/'function-current-verification.json')
        for name in ('function-13-base-gates.json','function-damage-gates.json','function-damage-gates-migration.json'):
            note=read(base/name);note.update(function_current_sha256=fhash,function_verification_sha256=verify_sha)
            note['matched_harvest_update']={'proof':case,'other_rule_inputs':'unchanged','individual_N': 'unchanged','controlled_role_values':'identical for all 16 eligible levels'}
            if name=='function-damage-gates.json':
                note['gate_db_sha256']=gate_sha;note['local_function_gate_changes']=cap_changes
                if cap_changes:note['changed_caps']=[*note['changed_caps'],*cap_changes]
            write_json(work/name,note)
        scc=read(base/'function-counterfactual.json');scc['current_budget_overlay']['actors']=sorted({*scc['current_budget_overlay']['actors'],HARVEST});scc['current_budget_overlay']['root_function_sha256']=fhash
        write_json(work/'function-counterfactual.json',scc)
        manifest=read(base/'function-manifest.json')
        for n in ('function.sqlite3','function-current.sqlite3','function-damage-gates.sqlite3'):manifest['files'][n]=sha(work/n)
        manifest['current_verification']=verify_sha
        for n in ('function-current-verification.json','function-13-base-gates.json','function-damage-gates.json','function-counterfactual.json','function-damage-gates-migration.json'):
            manifest['evidence_files'][n]=sha(work/n)
        write_json(work/'function-manifest.json',manifest)
        facets=read(base/'function-class-facets.json');facets['sources']['function_manifest_sha256']=sha(work/'function-manifest.json');facets['sources']['current_function_sha256']=fhash
        facets['same_physical_facets']={'previous':sha(base/'function-class-facets.json'),'source':case,'controlled_absolute_values_checked':704}
        write_json(work/'function-class-facets.json',facets)
        with FunctionStore(work) as result,FunctionStore(base) as former:
            for lv in range(1,21):
                for w in range(4):
                    for g in range(4):
                        prepared=0.
                        for q in result.prepared(HARVEST,lv,w,g):prepared+=q['weight']*sum(WIND in p['releasable'] for p in q['profiles'])/len(q['profiles'])
                        if abs(prepared-(1/6 if lv>=5 else 0.))>1e-10:raise ValueError(('reader loses actual purchased preparation',lv,w,g,prepared))
                if not sparse_compare(result.controlled_rates(HARVEST,lv)['rows'],former.controlled_rates(HARVEST,lv)['rows']):raise ValueError(('unexpected functional facet drift',lv))
        changed={n:{'before':base_manifest['files'][n]['sha256'],'after':sha(work/n),'bytes':(work/n).stat().st_size} for n in CORE_FILES if sha(work/n)!=base_manifest['files'][n]['sha256']}
        stages=[]
        for t in range(1,5):
            ls=[i for i in range(1,21) if tier(i)==t];stages.append({'tier':t,'published_levels':ls,
                'team_delta_pp':{team:math.fsum(r['delta_pp'] for r in diffs if r['team']==team and r['level'] in ls)/len(ls) for team in ('mixed','bard')},
                'qualification':{env:cap for k,tt,env,cap,v in tier_rows if tt==t}})
        report={'complete':True,'identity':HARVEST,'parent':PARENT,'parent_manifest':controls['release_sha256'],'source_receipt_sha256':case,'replacements':changed,
                'candidate_stages':stages,'qualified_caps_changed':cap_changes,'days_changed':count[0],'day_success_changed':count[2],'field_changed':count[1],
                'affected_score_coordinates':sorted({(HARVEST,tier(row['level']),e) for row in diffs for e in row['environments']}),'raw_inputs_changed':purchases,'functions_sha256':fhash}
        for n in changed:os.replace(work/n,root/n)
        write_json(root/'function-harvest-update.json',report)
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--public',type=Path,default=PUBLIC);p.add_argument('--raw',type=Path,default=RAW);a=p.parse_args()
    print(json.dumps(compile_patch(a.output,a.public,a.raw),ensure_ascii=False,indent=2))
