"""Reprice actual preparations in both SCC worlds against *one* immutable numerical predecessor."""
from __future__ import annotations
from collections import Counter
from contextlib import closing
from pathlib import Path
import argparse,gzip,hashlib,json,math,os,shutil,sqlite3,tempfile
from .harvest_patch import CORE_FILES,READ_FILES,HARVEST,RAW as FIRST,PARENT,SCHEMA,inputs,raw_inputs,insert_actual,support,read,unpack,sparse_compare
from .cuisine_trial import DEST as CUISINE_RAW,KEY as CUISINE
from .core import ROOT,sha,packed,tier,MODULES
from .store import FunctionStore
from .build import encode
from strength.storage import PUBLIC,write_json

SECOND=ROOT/'data/strength/corrections/harvest-20261204-v2'
NAMES={HARVEST:'harvest-current-ready.json',CUISINE:'cuisine-current-ready.json'}

def locator(path):return Path(path).resolve().relative_to(ROOT.resolve()).as_posix()

def cuisine_rows(base,db,folder,lv):
    target=folder/f'L{lv:02}.json.gz';doc=unpack(target)
    if doc['identity']!=CUISINE or doc['level']!=lv or doc['mismatches'] or len(doc['days'])!=20 or len(doc['fields'])!=92 or doc['samples']!=512:raise ValueError(('incomplete priced specialisation',lv))
    prevd,prevf,ctl=base._data(1,CUISINE,lv,'standard',2);control=db.execute('SELECT controlled_file_sha FROM accepted WHERE who=? AND lv=?',(CUISINE,lv)).fetchone()
    if not control or not db.execute('SELECT 1 FROM additional WHERE who=? AND lv=?',(CUISINE,lv)).fetchone():raise ValueError(('missing prior actual Python cases',lv))
    source=sha(target);db.execute('UPDATE accepted SET source=?,day_file_sha=? WHERE who=? AND lv=?',(900007,source,CUISINE,lv))
    seen=set()
    for d,h,j,old_pol,pol,old,val,_ in doc['days']:
        prior=prevd[d,h,j];k=d,h,j
        if k in seen or not sparse_compare(old[:6],[prior[x] for x in ('success','combat','civil','primary_rate','secondary_rate','both_rate')]):raise ValueError(('earlier funded day',lv,k))
        if db.execute('UPDATE day_result SET policy=?,metrics=? WHERE who=? AND lv=? AND di=? AND team=? AND rep=?',(pol,packed(val),CUISINE,lv,d,h,j)).rowcount!=1:raise ValueError('earlier central day missing')
        seen.add(k)
    if seen!=set(prevd):raise ValueError('missing physical day')
    bins={}
    for i,b,h,j,old_pol,pol,old,val,_ in doc['fields']:
        k=i,b,h;r=bins.setdefault(k,[pol,None,None])
        if r[0]!=pol or r[j+1] is not None or not sparse_compare(prevf[k][('a','b')[j]],old):raise ValueError(('earlier funded field',lv,k,j))
        r[j+1]=val
    for k,v in bins.items():
        if None in v or db.execute('UPDATE field_result SET policy=?,a=?,b=? WHERE who=? AND lv=? AND job=? AND branch=? AND locked=?',(*v,CUISINE,lv,*k)).rowcount!=1:raise ValueError(('incomplete original post',lv,k))
    if set(bins)!=set(prevf):raise ValueError('missing physical field')
    return dict(proof=source,unchanged_controls=control[0],**doc['changed'])

def compile_patch(output,public=PUBLIC,harvest=SECOND,cuisine=CUISINE_RAW):
    root=Path(output).resolve();root.mkdir(exist_ok=True,parents=True);public=Path(public);harvest=Path(harvest);cuisine=Path(cuisine)
    parent,hproof=inputs(public,harvest);source={HARVEST:harvest,CUISINE:cuisine};proof={k:sha(p/NAMES[k]) for k,p in source.items()}
    s=read(cuisine/NAMES[CUISINE])
    if not(s['complete'] and s['identity']==CUISINE and s['parent_functions']==sha(parent/'function-current.sqlite3') and s['levels']==list(range(6,21))):raise ValueError('unverified pātissier grants')
    if any(Path(n).name!=n or sha(cuisine/n)!=h for n,h in s['files'].items()):raise ValueError('changed pātissier level')
    rec=read(parent/'function-current-verification.json');release=read(public/'releases'/PARENT/'release.json')
    cases={};affected={};votes=[];caps=[];caps_delta=[];stages={};old_to_new={};level_changes={};increment={}
    with tempfile.TemporaryDirectory(dir=root,prefix='.funded-') as td:
        tmp=Path(td)
        for n in READ_FILES:
            try:os.link(parent/n,tmp/n)
            except OSError:shutil.copyfile(parent/n,tmp/n)
        for n in CORE_FILES:shutil.copyfile(parent/n,tmp/n)
        with FunctionStore(parent) as base,closing(sqlite3.connect(tmp/'function-current.sqlite3')) as db:
            db.executescript(SCHEMA+'CREATE TABLE grant_revision(who TEXT PRIMARY KEY,scope TEXT,proof TEXT) WITHOUT ROWID;')
            hcount=[0,0,0];choices=0
            for lv in range(5,21):
                dx=insert_actual(base,db,harvest,lv);hcount=[a+b for a,b in zip(hcount,dx,strict=True)];choices+=raw_inputs(base,db,lv)
            if hcount[:2]!=[hproof['changed']['day'],hproof['changed']['field']] or not choices or hproof['actual_entry_checks']!=512:raise ValueError(('missing Harvest actor controls',hcount,choices))
            cases[HARVEST]={'on':hcount,'paid_profile_rows':choices,'entry_windows_and_regimes':512,'controlled_count':704}
            of=FIRST/'scc-off';offproof=read(of/'off-ready.json')
            if not offproof['complete'] or offproof['all_generated_cells']!=6816:raise ValueError('the prior independently verified branch is absent')
            for lv in range(5,21):
                ofile=of/f'level-{lv}.json.gz';d=unpack(ofile)
                if sha(ofile)!=offproof['files'][ofile.name] or set(d)!={HARVEST,'Bard','Ref'}:raise ValueError('independent SCC arm')
                db.execute('INSERT INTO harvest_off VALUES(?,?,?)',(lv,sha(ofile),encode(d)))
            details=[cuisine_rows(base,db,cuisine,l) for l in range(6,21)]
            cases[CUISINE]={'changed':s['changed'],'entry_windows_and_regimes':480,'independent_control_file_sha256':{str(l):v['unchanged_controls'] for l,v in zip(range(6,21),details,strict=True)}}
            for k in source:db.execute('INSERT INTO grant_revision VALUES(?,?,?)',(k,locator(source[k]/NAMES[k]),proof[k]))
            db.commit()
        with closing(sqlite3.connect(tmp/'function.sqlite3')) as meta:
            for k,n in ((HARVEST,900006),(CUISINE,900007)):
                meta.execute('INSERT INTO evidence VALUES(?,?,?,?,?)',(n,k+': funded spell grants at actual node entry',locator(source[k]/NAMES[k]),proof[k],'Both SCC worlds bind permissions and apply payment before simulation. Fixed teammates retain their own choices.'))
            meta.commit()
        for k in source:
            inc,levels,trows,full=support(tmp,k,parent,case=locator(source[k]/NAMES[k]));increment[k]=inc;votes.extend(levels);caps.extend(trows)
            old_to_new[k]=full
            # Publication's original migration delta remains one total observation per key.
            standard=[]
            with FunctionStore(parent) as historic,FunctionStore(tmp) as actual:
                for lv in range(1,21):
                    for team in ('mixed','bard'):
                        a=historic.level_vector(k,lv,'standard',team);b=actual.level_vector(k,lv,'standard',team,rules='current')
                        ds={n:b['modules_pp'][n]-a['modules_pp'][n] for n in MODULES}
                        if any(abs(n)>1e-11 for n in ds.values()):standard.append({'identity':k,'level':lv,'team':team,'environments':['standard','setting'],'setting_share':0.,
                            'before_pp':a['total_pp'],'current_pp':b['total_pp'],'delta_pp':b['total_pp']-a['total_pp'],'modules':ds})
                    if not sparse_compare(actual.controlled_rates(k,lv)['rows'],historic.controlled_rates(k,lv)['rows']):raise ValueError(('independent facet changed',k,lv))
            level_changes[k]=standard
            stages[k]=[{'tier':t,'delta_pp':{team:math.fsum(x['delta_pp'] for x in inc if tier(x['level'])==t and x['team']==team)/sum(tier(l)==t for l in range(1,21)) for team in ('mixed','bard')},
                        'cap_by_environment':{e:cap for _,tt,e,cap,r in trows if tt==t}} for t in range(1,5)]
        with closing(sqlite3.connect(tmp/'function-current.sqlite3')) as db:
            db.executemany('INSERT OR REPLACE INTO gate_level VALUES(?,?,?,?)',votes);db.executemany('INSERT OR REPLACE INTO gate_tier VALUES(?,?,?,?,?)',caps)
            db.commit()
            if db.execute('PRAGMA quick_check').fetchone()!=('ok',):raise ValueError('functional database')
            pred_counts=dict(db.execute('SELECT predicate,count(*) FROM gate_level GROUP BY predicate'));num=db.execute('SELECT count(*) FROM gate_tier').fetchone()[0]
        with closing(sqlite3.connect(tmp/'function-damage-gates.sqlite3')) as db:
            for k in source:
                for cap,record,_,t,e in old_to_new[k]:
                    orig=db.execute('SELECT cap_start_score FROM gate_tier WHERE who=? AND tier=? AND environment=?',(k,t,e)).fetchone()[0]
                    if orig!=cap:caps_delta.append([k,t,e,orig,cap])
                    db.execute('UPDATE gate_tier SET cap_start_score=?,record=? WHERE who=? AND tier=? AND environment=?',(cap,record,k,t,e))
            db.commit()
        m=rec['measurements'];m['actor_levels']+=16;m['controlled_cases']+=704;m['additional_controlled_actor_levels']+=16;m['day_confirmations']+=320;m['field_confirmations']+=1472
        # Replace the 15 existing Cuisine before-to-migration count using actual observation tables, without counting a second subject.
        with FunctionStore(parent) as b,FunctionStore(tmp) as f:
            for k in source:
                for lv in range(5 if k==HARVEST else 6,21):
                    a,z,_=b._data(1,k,lv,'standard',0);pre,pref,_=b._data(1,k,lv,'standard',2);now,nf,_=f._data(1,k,lv,'standard',2)
                    m['changed_day_deliveries']+=sum(int(not sparse_compare(r['success'],a[c]['success']))-int(not sparse_compare(pre[c]['success'],a[c]['success'])) for c,r in now.items())
                    m['changed_field_confirmations']+=sum(int(not sparse_compare(nf[c][j],z[c][j]))-int(not sparse_compare(pref[c][j],z[c][j])) for c in nf for j in ('a','b'))
        pref=sha(tmp/'function-current.sqlite3');gate_sha=sha(tmp/'function-damage-gates.sqlite3');rec['sha256']=pref
        rec['gate_levels']=next(iter(pred_counts.values()));rec['gate_predicates']=pred_counts;rec['current_numeric_caps']=num
        rec['gate_changed']=[*[a for a in rec['gate_changed'] if a[0] not in source],*caps_delta]
        rec['gate_witnesses']=[*[x for x in rec['gate_witnesses'] if x['identity'] not in source],*[{'identity':k,'tier':t,'environment':e,**json.loads(r)} for k,t,e,cap,r in caps]]
        rec['changes']=[*[x for x in rec['changes'] if x['identity'] not in source],*(x for k in source for x in level_changes[k])]
        rec['changes_coverage'][HARVEST]=list(range(5,21));rec['paid_grants']={'physical_before':PARENT,'source_controls':cases,'sources':proof,'independent_off':sha(FIRST/'scc-off/off-ready.json')}
        for k,p in source.items():rec['evidence_hashes'][locator(p/NAMES[k])]=proof[k]
        write_json(tmp/'function-current-verification.json',rec);fproof=sha(tmp/'function-current-verification.json')
        for n in ('function-damage-gates.json','function-13-base-gates.json','function-damage-gates-migration.json'):
            g=read(parent/n);g.update(function_current_sha256=pref,function_verification_sha256=fproof,paid_grant_replay=proof)
            if n=='function-damage-gates.json':
                g['gate_db_sha256']=gate_sha;g['local_function_gate_changes']=caps_delta
                if caps_delta:g['changed_caps']=[*g['changed_caps'],*caps_delta]
            write_json(tmp/n,g)
        cf=read(parent/'function-counterfactual.json');cf['current_budget_overlay']={'actors':sorted({*cf['current_budget_overlay']['actors'],*source}),'root_function_sha256':pref}
        write_json(tmp/'function-counterfactual.json',cf)
        manifest=read(parent/'function-manifest.json')
        for n in CORE_FILES:
            if n in manifest['files']:manifest['files'][n]=sha(tmp/n)
            if n in manifest['evidence_files']:manifest['evidence_files'][n]=sha(tmp/n)
        manifest['current_verification']=fproof;write_json(tmp/'function-manifest.json',manifest)
        facets=read(parent/'function-class-facets.json');facets['sources'].update(function_manifest_sha256=sha(tmp/'function-manifest.json'),current_function_sha256=pref)
        facets['directly_reverified']=dict(identities=sorted(source),unchanged_axis_rate_values='all 20 levels x 11 axes x 3 seats per identity',controls=proof)
        write_json(tmp/'function-class-facets.json',facets)
        replaced={n:{'before':release['files'][n]['sha256'],'after':sha(tmp/n),'bytes':(tmp/n).stat().st_size} for n in CORE_FILES if release['files'][n]['sha256']!=sha(tmp/n)}
        result={'complete':True,'parent':PARENT,'parent_manifest':hproof['release_sha256'],'identities':sorted(source),'proofs':proof,'parameters_and_physical_seats':cases,
                'candidate_stages':stages,'increments_from_parent':increment,'qualified_caps_changed':caps_delta,'functions_sha256':pref,'replacements':replaced,
                'affected_score_coordinates':sorted({(k,tier(row['level']),e) for k,ls in increment.items() for row in ls for e in row['environments']})}
        for n in replaced:os.replace(tmp/n,root/n)
        write_json(root/'function-funded-update.json',result)
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('output',type=Path);p.add_argument('--harvest',type=Path,default=SECOND);p.add_argument('--cuisine',type=Path,default=CUISINE_RAW);a=p.parse_args()
    r=compile_patch(a.output,harvest=a.harvest,cuisine=a.cuisine);print(json.dumps({k:r[k] for k in ('complete','candidate_stages','qualified_caps_changed','functions_sha256','affected_score_coordinates')},ensure_ascii=False))
