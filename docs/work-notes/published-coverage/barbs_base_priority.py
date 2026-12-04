"""Sign the 13 official base classes first, under the exact same input, tapes, policies and engine as the full run."""
import argparse,hashlib,json,os,subprocess,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from barbs_inputs import WORK,packed,save
from barbs_named_engine import BASIC,build,sha
from barbs_named_jobs import LROOT,execute as named,jdump
from library import TMP,CORE

HERE=WORK/'priority-13'
def packet(level,part):
    full=packed(WORK/'policies/official/standard'/f'level-{level}.json.gz');core=set(CORE)|{'Ref'}
    keys={k for k in full['subjects'] if k.removesuffix('@paid-drops') in core}
    return {**full,'subjects':[k for k in full['subjects'] if (k in keys)==(part=='base')],
        'weights':{k:v for k,v in full['weights'].items() if (k in keys)==(part=='base')},
        'days':[{k:v for k,v in visit.items() if (k.rsplit('|',2)[0] in keys)==(part=='base')} for visit in full['days']],
        'fields':{k:v for k,v in full['fields'].items() if (k.rsplit('|',3)[0] in keys)==(part=='base')}}

def original(lv,part):
    orig=json.loads((WORK/'official-confirmation-plan.json').read_text('utf8'));rev=orig['revision'];root=HERE/part
    plans=packet(lv,part);p=root/'policies/official/standard'/f'level-{lv}.json.gz';save(p,plans)
    sub=root/'batches'/rev/'official/standard'/f'level-{lv}-0-2048.json.gz'
    signed=WORK/'batches'/rev/'official/standard'/sub.name;record=sub.with_suffix('.receipt.json');ref=signed.with_suffix('.receipt.json')
    data=WORK/'inputs-annotated/official';inputfile=data/f'level-{lv}.json.gz'
    meta=dict(revision=rev,level=lv,part=part,source=sha(inputfile),world=sha(data/'world.json.gz'),policies=sha(p),n=2048,screen=160,fieldScreen=128)
    if sub.exists() and record.exists():
        rec=json.loads(record.read_text('utf8'))
        if rec['inputs']==meta and rec['output']==sha(sub):return plans,packed(sub)
    if signed.is_file() and ref.is_file():
        finished=packed(signed);keys=set(plans['subjects'])
        rows={**finished,'days':[r for r in finished['days'] if r[0] in keys],'fields':[r for r in finished['fields'] if r[0] in keys]}
        save(sub,rows);basis='complete official, selected from the exact full rows'
    else:
        cmd=['node',str(WORK/'engines'/rev/'published-coverage/barbs_runner.mjs'),'root='+str(TMP),'work='+str(root),'group=official','region=standard',
              f'lv={lv}','n=2048','start=0','rev='+rev,'absolute=1','input='+str(data),'anchored=legacy','screen=160','fieldScreen=128']
        proc=subprocess.run(cmd,capture_output=True,encoding='utf8',errors='replace')
        if proc.returncode:raise RuntimeError((cmd,proc.stderr[:1300]))
        rows=packed(sub);basis='independently run fixed subject partition'
    assert rows['absolute'] and rows['n']==2048 and {r[0] for r in rows['days']}==set(plans['subjects'])
    jdump(record,{'inputs':meta,'output':sha(sub),'basis':basis});return plans,rows

def corrected(lv,plans):
    if lv<11:return [{},{}]
    engine=build(BASIC);base=LROOT/'common'/engine.name/'official/standard'/f'L{lv}';alt=LROOT/'official-base'/engine.name/'official/standard'/f'L{lv}'
    keys=set(plans['subjects']);dias=(14,) if lv<=16 else (15,18);out=[{},{}]
    delta={(j,k,int(di),int(sh)):(rec[1],int(di)==18,'full-day') for j,part in enumerate(plans['days']) for code,rec in part.items()
           for k,di,sh in [code.rsplit('|',2)] if int(di) in dias}
    for j in (0,1):
        for mode in ('on','off','legacy'):
            if mode!='on' and lv<17:continue
            stage=base
            if not (stage/f'{mode}-{j}'/'complete.json').is_file():
                named('official','standard',lv,'official-base',engine,j,mode,delta,input_root=WORK/'inputs-annotated/official');stage=alt
            f=stage/f'{mode}-{j}'/'complete.json';rec=json.loads(f.read_text('utf8'));cells={f"{r['key']}|{r['day']}|{r['shell']}":r['nova'] for r in rec['index'] if r['key'] in keys}
            expected={f'{k}|{di}|{sh}' for (rep,k,di,sh),(_nova,physical,_) in delta.items() if rep==j and (mode=='on' or physical)}
            if not expected.issubset(cells):raise ValueError(('13本职具名阶段漏格',lv,j,mode,expected-set(cells)))
            for nova,h in rec['files'].items():
                source=f.parent/nova/f'level-{lv}.json.gz'
                if sha(source)!=h:raise ValueError(source)
                for r in packed(source)['rows']:
                    code=f"{r['key']}|{r['day']}|{r['shell']}"
                    if cells.get(code)==nova:out[j].setdefault(code,{})[mode]=[r['policy'],r['means'][:6]]
    return out

def project(lv,plans,observed,patch):
    result={}
    for m,mi in [('legacy',0),('on',1),('off',2)]:
        days=[{},{}];fields={}
        for row in observed['days']:
            k,di,sh,j=row[:4];code=f'{k}|{di}|{sh}';at=plans['days'][j][code]
            b=row[10];changes=row[5] if m=='on' else row[6] if m=='off' else [0.]*6
            model=patch[j].get(code,{}).get(m)
            pol,means=model if model else (row[11][mi],[(x+y)/2048 for x,y in zip(b,changes,strict=True)])
            days[j][code]={'means':means,'policy':pol,'spellPlan':at[1]}
        for row in observed['fields']:
            k,i,c,h,j=row[:5];code=f'{k}|{i}|{c}|{h}';delta=row[6] if m=='on' else row[7] if m=='off' else 0
            fields.setdefault(code,[None,None])[j]=(row[11]+delta)/2048
        for visit in days:
            for code,v in list(visit.items()):
                k,di,sh=code.rsplit('|',2)
                if k=='Bard':visit[f'Bard@fixed|{di}|{sh}']=dict(v)
                if k in plans['weights']:
                    p=plans['weights'][k];other=visit[f'{k}@paid-drops|{di}|{sh}']
                    visit[code]={**v,'means':[(1-p)*a+p*b for a,b in zip(v['means'],other['means'],strict=True)]}
            for code,v in visit.items():
                _,di,sh=code.rsplit('|',2);v['gain']=v['means'][0]-visit[f'Ref|{di}|{sh}']['means'][0]
        for code,v in list(fields.items()):
            k,i,c,h=code.rsplit('|',3)
            if k=='Bard':fields[f'Bard@fixed|{i}|{c}|{h}']=list(v)
            if k in plans['weights']:
                p=plans['weights'][k];fields[code]=[(1-p)*a+p*b for a,b in zip(v,fields[f'{k}@paid-drops|{i}|{c}|{h}'],strict=True)]
        result[m]={'days':days,'fields':fields}
    return result

def do(lv):
    plans,o=original(lv,'base');patch=corrected(lv,plans);v=project(lv,plans,o,patch)
    f=HERE/'results'/f'level-{lv}.json.gz';save(f,v);jdump(f.with_suffix('.receipt.json'),{'level':lv,'n':2048,'source':'0f398e61e870c16b335b','sha256':sha(f),'subjects':plans['subjects']})
    print('signed base seats',lv,flush=True)

def absolute(lv,mode='on',*,final_reactions=False):
    if mode=='archive':
        from barbs_results import absolute as regular
        return regular('official','standard',lv,'archive',resolved=False)
    f=HERE/('verified-reactions' if final_reactions else 'results')/f'level-{lv}.json.gz';receipt=json.loads(f.with_suffix('.receipt.json').read_text('utf8'))
    if receipt['sha256']!=sha(f):raise ValueError(f)
    raw=packed(f)[mode];days=[{},{}];fields={}
    for j in (0,1):
        for k,v in raw['days'][j].items():
            who,di,sh=k.rsplit('|',2);days[j][who,int(di),int(sh)]=v
    for k,v in raw['fields'].items():
        who,i,c,h=k.rsplit('|',3);fields[who,int(i),int(c),int(h)]=tuple(v)
    return days,fields

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--levels',type=int,nargs='+',required=True);p.add_argument('--workers',type=int,default=1);a=p.parse_args()
    with ThreadPoolExecutor(a.workers) as pool:list(pool.map(do,a.levels))
