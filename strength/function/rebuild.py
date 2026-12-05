"""Prepare, run and validate independent functional jobs without importing prior observations."""
from __future__ import annotations
import argparse,csv,gzip,hashlib,json,os,sqlite3,subprocess,sys,tempfile
from collections import Counter
from pathlib import Path
from .core import CONTROL_TASKS,ROOT,PUB,NOTES,CORE,REF,FIXED,LINKED,PAID,packed,sha,tier
from .cold_context import Cold,SELECT
from .source_programs import MODEL,CHAIN
from strength.storage import atomic_bytes,write_json

def keyid(x):return hashlib.sha256(packed(x).encode()).hexdigest()

def model_sources():
    from strength.resources.sources import revisions
    areas=(ROOT/'strength/function',ROOT/'dpr',
           *(NOTES/n for n in ('base-class-trial','official-subclass-trial','overall-score-trial','tier-adventure-days','published-coverage','setting-adventure-pilot')))
    files={p.relative_to(ROOT).as_posix():sha(p) for a in areas for p in a.rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix in ('.mjs','.py')}
    # Manuscript-only audit/provenance helpers can be added while ordinary class
    # measurements are in flight. Their mere presence does not change a class
    # character. Bind to the shared source contracts the class runner uses.
    for pkg,names in {'resources':('cold_cards','sources','scope_inputs','registry_source','public_scope','schema','harvest_trial'),
                      'damage':('printed_choices','rebuild_inputs','rebuild','store','seal','core')}.items():
        for n in names:
            f=ROOT/'strength'/pkg/(n+'.py')
            if f.is_file():files[f.relative_to(ROOT).as_posix()]=sha(f)
    for p in (MODEL,NOTES/'tier-adventure-days/cards.json',NOTES/'tier-adventure-days/field-trial/field-settings.json',CONTROL_TASKS,
              PUB/'warlord-banners.json',PUB/'warlord-pack-assets.json',ROOT/'strength/damage/rebuild-labels.json',ROOT/'strength/damage/rebuild-seed.json'):
        files[p.relative_to(ROOT).as_posix()]=sha(p)
    repos=revisions();dirty={}
    for project in repos:
        location=ROOT/project
        # Include live uncommitted source trees as well as their HEAD. Each local
        # pathname is read only after it resolves within its own rule repository.
        raw=subprocess.check_output(['git','-C',str(location),'ls-files','-z','-m','-o','--exclude-standard'])
        for b in raw.split(b'\0'):
            if not b:continue
            rel=os.fsdecode(b);p=(location/rel).resolve()
            if not p.is_relative_to(location.resolve()):raise ValueError(('changed raw source leaves its submodule',project,rel))
            dirty[project+'/'+rel]=sha(p) if p.is_file() else 'removed'
    return {'authored':dict(sorted(files.items())),'submodule_heads':repos,'changed_printed_files':dict(sorted(dirty.items()))}

def validate_plan(work):
    root=Path(work);plan=json.loads((root/'function-rebuild-plan.json').read_bytes())
    checkout=model_sources()
    if plan['model_basis']!=keyid(checkout):
        from strength.reproduction.compat import legacy_model
        checkout=legacy_model(checkout)
    if plan['model_basis']!=keyid(checkout) or sha(root/'function-source-basis.json')!=plan['model_manifest_sha256']:
        raise ValueError('the current source or scoring policy changed; generate the new plan in a separate directory and compare the affected original inputs')
    return plan

def regional_comparators(pools, full):
    """Derive the former matched-books and setting-shares inputs without their CSV exports."""
    from book_parents import register
    from library import catalogue
    from settings import families, fraction
    parents,_=register()
    extra=set()
    for key,shelf,lv,cls,kind,zone,share in pools:
        if not share:continue
        name=key+(LINKED if shelf=='related' else '')
        if name in parents:extra.add((lv,zone,parents[name]))
    if full:
        # Original regional controls also include books subsequently superseded
        # in the main roster. Replaying their windows does not grant admission.
        for key,subject in list(catalogue()[0].items()):
            if key.startswith('base:@shelf/'):continue
            zone,_=families(key)
            for lv in range(1,subject.limit+1):
                if not fraction(key,lv):continue
                for name in ((key,key+LINKED) if key+LINKED in parents else (key,)):
                    extra.add((lv,zone,name))
                    if name in parents:extra.add((lv,zone,parents[name]))
    return sorted(extra)

def prepare(shared,output,*,identity=None,levels=None):
    from strength.damage.rebuild import roster
    out=Path(output).resolve();shared=Path(shared)
    if out.is_relative_to(ROOT/'data/strength'):raise ValueError('choose a new working directory outside published numeric editions')
    out.mkdir(parents=True,exist_ok=True);rows=roster(shared);units=set();pools=set();origins={};requested=set(identity or ())
    with Cold(out) as src:
        for who,book,cls,cap,kind in rows:
            if kind!='public' or requested and who not in requested:continue
            name=who+({'same':'','related':LINKED,'selective':SELECT}[book]);attrs=src.names[name]
            if cap!=attrs['cap']:raise ValueError(('actual printed level cap differs',name))
            for lv in levels or range(1,cap+1):
                if lv>cap:continue
                zone,share=src._region(name,lv);envs=['standard']+([zone] if share and zone!='standard' else [])
                for env in envs:units.add((name,lv,env,'all'))
                units.add((name,lv,'standard','controls'));pools.add((who,book,lv,cls,kind,zone,share))
                # Include actual numerical anchors and matched shelf dependencies in the plan.
                # The ordinary rear is physically rolled with every candidate.
                if not attrs['official'] and cls in CORE:
                    comparison=cls+PAID if cls in src.paid.SHARES else cls
                    origins[name]=[comparison,cls]
                    # The published correction is the expanded character minus
                    # its matched parent plus the large-sample official parent.
                    # These are two distinct lotteries even for an identical key.
                    for parent,prefix in ((comparison,'publisher-'),(cls,'')):
                        for job_kind in ('all','controls'):
                            units.add((parent,lv,'standard',prefix+job_kind))
        if requested-{s[0] for s in pools}:raise ValueError(('unknown/out-of-scope or no requested levels',sorted(requested-{s[0] for s in pools})))
        regional=regional_comparators(pools,not requested and not levels)
    shsrc=[shared/'public-scope.csv',shared/'resource-index.sqlite3']
    model=model_sources();mf=out/'function-source-basis.json'
    if mf.is_file() and json.loads(mf.read_bytes())!=model:raise ValueError('the rule fingerprints changed; preserve the earlier run and open a new directory')
    write_json(mf,model)
    plans={'schema':2,'units':sorted(units),'shelves':sorted(pools),'regional_comparators':regional,'calibration_sources':origins,'scope_inputs':{s.name:sha(s) for s in shsrc},
           'program_recipe':sha(MODEL),'source_revisions':model['submodule_heads'],'model_manifest_sha256':sha(mf),'model_basis':keyid(model),
           'expectation':'All rows are required for the selected measured physical scope only. Additional official/local peer qualification and same-book deltas require their named comparator worlds.'}
    plans['plan_id']=keyid(plans);file=out/'function-rebuild-plan.json'
    if file.is_file() and json.loads(file.read_bytes())!=json.loads(json.dumps(plans)):raise ValueError('different plan in the requested directory; use another run directory')
    write_json(file,plans);return plans

def source_plan(changed,*,level=None):
    """Conservative routing by actual dependency. Transitive teammates and newly legal choices are never presumed equal."""
    paths=[str(x).replace('\\','/') for x in changed];done=[];missing=[]
    for p in paths:
        if p.endswith('field-settings.json'):scope=['17 contested posts','all physical parties and qualification peers']
        elif p.endswith('/cards.json') or '/trial/scenes.mjs' in p or '/trial/high.mjs' in p:scope=['affected printed adventure days','both teams and their replacements','individual qualification witnesses from those days']
        elif '/bestiary/' in p or 'setting_threats' in p:scope=['all days using that original statblock or setting replacement','ranged eligibility, monster reactions and field probes that reference its physical state']
        elif 'warlord-banners' in p:scope=['attuned source-316 Warlord only at permitted gear tiers','same-book and linked career','both SCC modes, independent controls']
        elif '/spells/' in p or '/class/' in p or '/subclass/' in p or '/collection/' in p:scope=['recompute printed source graph and fixed choices','every eligible new or old holder including comparator and fourth seat','retrain affected policy in each tier','replay consumed actions and compare thirteen reference seats']
        elif 'function/' in p or p.endswith(('.mjs','.py')):scope=['compile the affected authored programs and all consuming actor/party cases']
        else:missing.append(p);continue
        done.append({'changed':p,'requires':scope,'level_filter':level})
    return {'decisions':done,'unclassified':missing,'ready':not missing,'preserve':'one confirmed physical world may be reused only after its rule, exact bought choices, order, timing and seed signatures agree'}

def run(work,*,part=0,parts=1,limit=None,regime='on'):
    if parts<1 or part not in range(parts):raise ValueError('invalid immutable work partition')
    area=Path(work).resolve();plan=validate_plan(area)
    for i,unit in enumerate(plan['units']):
        if i%parts!=part:continue
        who,lv,env,kind=unit;uid=keyid([plan['plan_id'],unit,regime]);directory=area/'jobs'/uid
        final=directory/'receipt.json'
        if final.is_file():
            old=json.loads(final.read_bytes())
            if not old['complete'] or old['job']!=unit or sha(directory/old['file'])!=old['sha256']:raise ValueError(('conflicting completed source job',unit))
            continue
        directory.mkdir(parents=True,exist_ok=True)
        # A unique transient workspace permits interrupted attempts to be retained.
        # Each independent host writes into its own directory. Receipt conflicts fail closed.
        temp=Path(tempfile.mkdtemp(dir=directory,prefix='attempt-'))
        cmd=[sys.executable,'-B','-X','utf8','-m','strength.function.source_check','measure',str(temp),who,str(lv),kind.removeprefix('publisher-'),'--mode',regime,'--environment',env]
        if kind.startswith('publisher-'):cmd.append('--publisher-seat')
        subprocess.run(cmd,check=True,cwd=ROOT)
        rel=(temp/'observed.json.gz').relative_to(directory);note={'complete':True,'job':unit,'plan':plan['plan_id'],'regime':regime,
                   'file':rel.as_posix(),'sha256':sha(temp/'observed.json.gz'),'inputs_file':(temp/'reads.json').relative_to(directory).as_posix(),'source_receipt':sha(temp/'reads.json')}
        if final.is_file() and json.loads(final.read_bytes())['sha256']!=note['sha256']:raise ValueError(('independent runs disagree',unit))
        write_json(final,note)
        if limit is not None:
            limit-=1
            if limit<=0:break
    return verify(area,regime=regime)

def verify(work,*,regime='on'):
    area=Path(work).resolve();p=validate_plan(area);actual=[];missing=[];h=hashlib.sha256()
    for u in p['units']:
        path=area/'jobs'/keyid([p['plan_id'],u,regime])/'receipt.json'
        if not path.is_file():missing.append(u);continue
        x=json.loads(path.read_bytes());f=path.parent/x['file'];inp=path.parent/x['inputs_file']
        if not x['complete'] or x['job']!=u or x['regime']!=regime or x['plan']!=p['plan_id'] or sha(inp)!=x['source_receipt'] or sha(f)!=x['sha256']:raise ValueError(('unmatched immutable wire',u))
        obs=json.loads(inp.read_bytes())
        if (obs['forbidden_reads'] or obs['observations_sha256']!=x['sha256'] or
            (obs['identity'],obs['level'],obs['environment'],obs['selection'],obs.get('publisher_seat',False),obs['mode'])
                !=(*u[:3],u[3].removeprefix('publisher-'),u[3].startswith('publisher-'),regime)):
            raise ValueError(('raw source proof failed',u))
        actual.append(x);h.update((packed((u,x['sha256']))+'\n').encode())
    res={'complete':not missing,'plan':p['plan_id'],'regime':regime,'expected':len(p['units']),'verified':len(actual),'evidence_sha256':h.hexdigest(),'missing':missing}
    write_json(area/f'function-{regime}-progress.json',res);return res

def terms(work,identity,level,environment='standard',team='mixed',regime='on',*,publisher=False):
    """Raw subject/reference terms in the specifically replayed trial. No grade or baseline substitution."""
    from .cold_terms import raw_terms
    area=Path(work).resolve();p=json.loads((area/'function-rebuild-plan.json').read_bytes());inputs=[]
    for env,kind in ((environment,'all'),('standard','controls')):
        if publisher:kind='publisher-'+kind
        u=[identity,level,env,kind];dir=area/'jobs'/keyid([p['plan_id'],u,regime])
        d=json.loads((dir/'receipt.json').read_bytes())
        if d['job']!=u or d['regime']!=regime or sha(dir/d['file'])!=d['sha256']:raise ValueError(('incomplete matched score input',u))
        inputs.append(dir/d['file'])
    return raw_terms(*inputs,team)

def published_terms(work,identity,level,environment='standard',team='mixed',regime='on',*,plan=None):
    """Assemble the same 109 task deltas as FunctionStore, including shelf and regional references."""
    from .cold_terms import project
    plan=plan or validate_plan(work)
    if plan['schema']!=2:raise ValueError('Regenerate the plan with calibration jobs')
    choices=[x for x in plan['shelves'] if x[2]==level and
             x[0]+{'same':'','related':LINKED,'selective':SELECT}[x[1]]==identity]
    if len(choices)!=1:raise ValueError(('not in this task plan',identity,level))
    zone,share=choices[0][-2:]
    if environment not in ('standard','setting'):raise ValueError(environment)
    def get(name,env='standard',publisher=False):
        return terms(work,name,level,env,team,regime,publisher=publisher)
    fraction=share if environment=='setting' else 0.
    matched=plan['calibration_sources'].get(identity)
    result=project(get(identity),setting=get(identity,zone) if fraction else None,local_fraction=fraction,
                   paid_chassis=get(matched[0],publisher=True) if matched else None,
                   official_anchor=get(matched[1]) if matched else None)
    for k,v in result.items():
        if k.startswith('field.'):v['term_id']=k+f'.t{tier(level)}'
        v['contribution_pp']=v['raw_seat_pp']*v['default_weight']
    return {q['term_id']:q for q in result.values()}

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='op',required=True)
    a=s.add_parser('prepare');a.add_argument('--shared',type=Path,required=True);a.add_argument('--output',type=Path,required=True);a.add_argument('--identity',nargs='+');a.add_argument('--levels',nargs='+',type=int)
    for op in ('run','verify','terms'):
        a=s.add_parser(op);a.add_argument('output',type=Path);a.add_argument('--regime',choices=('on','off'),default='on')
        if op=='run':a.add_argument('--part',default=0,type=int);a.add_argument('--parts',default=1,type=int);a.add_argument('--limit',type=int)
        if op=='terms':a.add_argument('identity');a.add_argument('level',type=int);a.add_argument('--environment',default='standard');a.add_argument('--team',default='mixed',choices=('mixed','bard'))
        if op=='terms':a.add_argument('--published',action='store_true')
    a=s.add_parser('change');a.add_argument('paths',nargs='+')
    a=p.parse_args()
    if a.op=='change':r=source_plan(a.paths)
    elif a.op=='prepare':
        v=prepare(a.shared,a.output,identity=a.identity,levels=a.levels);r={'plan':v['plan_id'],'physical_units':len(v['units']),'physical_shelf_levels':len(v['shelves'])}
    elif a.op=='terms':r=(published_terms if a.published else terms)(a.output,a.identity,a.level,a.environment,a.team,a.regime)
    elif a.op=='run':r=run(a.output,part=a.part,parts=a.parts,limit=a.limit,regime=a.regime)
    else:r=verify(a.output,regime=a.regime)
    print(json.dumps({k:v for k,v in r.items() if k!='missing'},ensure_ascii=False,indent=2))
if __name__=='__main__':main()
