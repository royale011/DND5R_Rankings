"""Resolve each physical seat to its highest complete joint replay with the same paid fourth Bard."""
from pathlib import Path
from functools import lru_cache
import json,time
from barbs_inputs import WORK,packed
from library import TMP
from barbs_named_jobs import LROOT
from barbs_named_engine import sha
from barbs_fixed_service import FIXROOT

@lru_cache(10)
def data(where):
    return packed(where)

def scopes(group,region,lv):
    source=['common']
    if group.startswith('final-') and group!='final-selective' and region=='standard' and lv<=5:source.append('ambuscade')
    f=TMP/'specialist-actions/affected.json'
    if group=='final-production' and any(t['kind']=='day0' and (t['env'],t['lv'])==(region,lv) for t in json.loads(f.read_text('utf8'))['tasks']):source.append('specialist')
    labels=json.loads((LROOT/'source-layers/expected.json').read_text('utf8'))['sources']
    for label in labels:
        meta=LROOT/'source-layers'/label/'registration.json'
        if not meta.exists():return None
        if [group,region,lv] in json.loads(meta.read_text('utf8'))['jobs']:
            setting=LROOT/'source-layers'/f'{label}-input.json'
            if any((g,r,l)==(group,region,lv) and kind in ('day','both') for g,r,l,_,kind in json.loads(setting.read_text('utf8'))['rows']):source.append(label)
    return source

def wait_until(p,wait):
    if wait:
        while not p.is_file():time.sleep(30)
    return p.is_file()

def apply_early(group,region,lv,result,wait=True):
    if group=='official' or lv not in (1,2):return True
    archive=WORK/'early-inheritance';index=archive/'mapping.json'
    if not wait_until(index,wait):return False
    mapping=json.loads(index.read_text('utf8'));items=[(alias,base) for g,r,l,alias,base in mapping['rows'] if (g,r,l)==(group,region,lv)]
    audit=[]
    for alias,cls in items:
        w=mapping['worlds'][f'{group}|{region}|{lv}'];f=archive/'final'/w/region/f'L{lv}'/(cls+'.json.gz')
        if not wait_until(f,wait):return False
        ref=data(f);stamp=sha(f)
        if (ref['source'],ref['lv'],ref['world'])!=(cls,lv,w):raise ValueError(('低等级共用职业不符',alias,cls,lv))
        for j,visits in enumerate(ref['days']):
            for suffix,v in visits.items():
                coord=alias+'|'+suffix;prior=result['days'][j].get(coord,{}).get('on',{})
                # Before-on can be read directly from the old, unified-reference case.
                previous=prior.get('means',[None])[0];seen=v['on']['means'][0]
                if previous is not None:audit.append([group,region,lv,alias,cls,'day',j,suffix,previous,seen,100*(seen-previous),stamp])
                result['days'][j][coord]=v
        for suffix,v in ref['fields'].items():result['fields'][alias+'|'+suffix]=v
        result['files'][str(f.relative_to(WORK))]=stamp
    result['early_aliases']=audit
    return True

def attach(group,region,lv,result,wait=True):
    by=scopes(group,region,lv)
    while by is None and wait:time.sleep(30);by=scopes(group,region,lv)
    if by is None:return False
    phases=result['days'];fields=result['fields'];files=result['files'];origin=[];summaries=[]
    for j in (0,1):
        # Capture source labels before assigning the common fixed rear.
        origin.append({k:v.get('on',{}).get('kind','') for k,v in phases[j].items()})
    for name in by:
        folder=FIXROOT/'resolved-reactions'/name/group/region/f'L{lv}'
        for j in (0,1):
            p=folder/f'confirmation{j}.json.gz';proof=folder/f'confirmation{j}.receipt.json'
            if not wait_until(proof,wait):return False
            rec=json.loads(proof.read_text('utf8'))
            from barbs_guard_engine import guarded
            physical=WORK/'named-engines'/rec['original']
            if not rec.get('guard') or rec['guard']!=guarded(physical).name:
                if not wait:return False
                raise ValueError(('日程未使用最终反应法则',group,region,lv,name,rec.get('guard')))
            manifest=LROOT/'source-layers'/name/'registration.json'
            if manifest.is_file():
                ext=json.loads(manifest.read_text('utf8'));desc=json.loads((LROOT/'source-layers'/f'{name}-input.json').read_text('utf8'))
                target=Path(desc['inputs'][group])/f'level-{lv}.json.gz'
                if rec['original']!=ext['engine'] or rec['input']!=sha(target):
                    if not wait:return False
                    from barbs_fixed_service import perform
                    if not perform(group,region,lv,name):return False
                    rec=json.loads(proof.read_text('utf8'))
                    if (rec['original'],rec['input'])!=(ext['engine'],sha(target)):raise ValueError(('联合第四席没有使用当前来源',name,group,lv))
            digest=sha(p)
            if digest!=rec['sha256']:raise ValueError(('统一后援原始值签名不符',p))
            lane=data(p);baseline=data(folder/f'unfunded{j}.json.gz')['days'];files[str(p.relative_to(WORK))]=digest;files[str(proof.relative_to(WORK))]=sha(proof)
            for row in lane['rows']:
                who,di,s=row['key'],row['day'],row['shell'];k=f'{who}|{di}|{s}'
                if name!='common' and who in ('Ref','Bard','Bard@fixed'):continue
                former=origin[j].get(k,'')
                expected=former.removeprefix('joint-') if former.startswith('joint-') else 'common'
                if who not in ('Ref','Bard','Bard@fixed') and name!=expected:continue
                prior=phases[j].get(k,{})
                new={a:row[a] for a in ('policy','means','se','gain','blocks','observedSCC','exposed','changed','reused','draws','replacements','strictDelta','strictActual','windowFlags','removedFlags') if a in row}
                new.update(kind=(former+'+' if former else '')+'fixed-fourth',engine=rec['engine'],guard=rec['guard'],source=digest,nova='original',basis=rec['base'])
                phases[j][k]={'on':new}
                for m in ('off','legacy'):
                    phases[j][k][m]={'means':row[m],'policy':row['policy'],'kind':new['kind'],'source':digest,'nova':'original'}
                if row['changed']+row['reused']!=512 or row['oldPolicy']!=row['policy'] and row['changed']!=512:
                    raise ValueError(('换卡/改策样本数不一致',group,region,lv,j,who,di,s))
                old=baseline[str(di)][str(s)][who]
                summaries.append((group,region,lv,j,who,di,s,name,row['oldPolicy'],row['policy'],row['oldRefPolicy'],row['refPolicy'],row['changed'],row['reused'],row['exposed'],
                                  old['means'][0],row['means'][0],old['gain'],row['gain'],100*(row['means'][0]-old['means'][0]),100*(row['gain']-old['gain']),digest))
    if group=='final-selective':
        proof=FIXROOT/'selective-control-proof.json'
        if not wait_until(proof,wait):return False
        shared=set(json.loads(proof.read_text('utf8'))[str(lv)])
        source=WORK/'named-resolved/final-production'/region/f'L{lv}.json.gz'
        if not wait_until(source,wait):return False
        values=data(source)
        for j in (0,1):
            for key,rec in values['days'][j].items():
                if key.rsplit('|',2)[0] in shared:phases[j][key]=rec
        for key,rec in values['fields'].items():
            if key.rsplit('|',3)[0] in shared:fields[key]=rec
        files[str(source.relative_to(WORK))]=sha(source);files[str(proof.relative_to(WORK))]=sha(proof)
    for j in (0,1):
        p=TMP/'parity'/group.removeprefix('final-')/'batches/complete'/region/f'day{j}'/f'level-{lv}.json.gz'
        expected={f"{r['key']}|{r['day']}|{r['shell']}" for r in data(p)['rows'] if r['shell']==1 and r['day']<20}
        if group=='final-selective':expected={code for code in expected if code.rsplit('|',2)[0] in ('Ref','Bard','Gunslinger/Spellslinger/ValdaGunslinger [关联出版物·仅换燃烧之手]')}
        before={s for s,x in phases[j].items() if 'fixed-fourth' in x.get('on',{}).get('kind','')}
        missing=expected-before
        if missing:raise ValueError(('统一第四席漏了坐标',group,region,lv,j,sorted(missing)[:10]))
    fieldplan=FIXROOT/'field-plan.json'
    if not wait_until(fieldplan,wait):return False
    h=json.loads(fieldplan.read_text('utf8'))['worlds'][group];ff=FIXROOT/'fields'/h/region/f'L{lv}.json.gz'
    if not wait_until(ff,wait):return False
    complete=data(ff);fields.update(complete['fields']);files[str(ff.relative_to(WORK))]=sha(ff)
    result['fixed_reuse']=summaries
    return True
