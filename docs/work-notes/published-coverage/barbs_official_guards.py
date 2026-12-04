"""Detect the first real changed outcome or paid reaction, then replay only affected official cells normally."""
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor,wait,FIRST_COMPLETED
import argparse,hashlib,json,os,shutil,subprocess,time,traceback
from barbs_named_engine import BASIC,build,finish_snapshot,sha
from barbs_guard_engine import guarded
from barbs_named_jobs import LROOT,execute,jdump
from barbs_inputs import WORK,packed,save
from barbs_base_priority import original,corrected
from barbs_results import _load
from library import HERE

ROOT=WORK/'official-reaction-guard'
def build_probe():
    source=(HERE/'barbs_runner.mjs').read_text('utf8')
    anchor='for(let di=(tier-1)*5;di<tier*5;di++)for(let rep=0;rep<2;rep++)for(let shell=0;shell<2;shell++){'
    assert source.count(anchor)==1
    q=source[:source.index(anchor)]
    a="const plans=read(path.join(work,args.anchored==='on'?'policies-on':'policies',group,scene,'level-'+lv+'.json.gz'));"
    assert a in q;q=q.replace(a,"const plans=read(args.plan);")
    a="sccBarbsMode:group==='purchases'?'on':mode,barbsTrace:trace,"
    assert a in q;q=q.replace(a,"sccBarbsMode:mode.replace('-base',''),sccStrict:!mode.endsWith('-base'),sccStrictAudit:k=>{if(diff)diff[k]=(diff[k]||0)+1;},barbsTrace:trace,")
    q=q.replace('let counts=null;','let counts=null,diff=null;')
    q=q.replace('const out=[mass*h+(1-mass)*c,h,c,j1,j2,both];',
        'const out=[mass*h+(1-mass)*c,h,c,j1,j2,both,d.rests,d.party[0].spent,d.party[0].surgesUsed,d.jobs||0,d.gates||0,Number(d.damaged||0),Number(d.ring||0)];')
    q+=(HERE/'barbs_official_guard_body.mjs').read_text('utf8')
    engine=guarded(build(BASIC));h=hashlib.sha256(q.encode()).hexdigest()[:16]
    dst=ROOT/'engines'/(engine.name+'-'+h);script=dst/'published-coverage/official_guard_probe.mjs'
    if not (dst/'ready.json').is_file():
        import tempfile
        dst.parent.mkdir(exist_ok=True,parents=True);temp=Path(tempfile.mkdtemp(dir=dst.parent));shutil.copytree(engine,temp,dirs_exist_ok=True)
        (temp/'published-coverage/official_guard_probe.mjs').write_text(q,encoding='utf8');jdump(temp/'ready.json',{'engine':engine.name,'code':h});finish_snapshot(temp,dst,'ready.json')
    return script,engine

def phase(lv,part):
    if part=='base':
        plans,o=original(lv,'base');extra=corrected(lv,plans)
    else:
        plans,o=_load('official','standard',lv,'official-confirmation');extra=[{},{}]
    choices=[{},{}];common=build(BASIC)
    for row in o['days']:
        k,di,s,j=row[:4];code=f'{k}|{di}|{s}';record=plans['days'][j][code];pol=list(row[11]);tally=sum(row[9][:2])
        for idx,m in enumerate(('legacy','on','off')):
            if m in extra[j].get(code,{}):pol[idx]=extra[j][code][m][0];tally=None
        choices[j][code]=[pol,record[1],tally]
    if lv>=11:
        stage=LROOT/'common'/common.name/'official/standard'/f'L{lv}'
        for j in (0,1):
            for ix,m in enumerate(('legacy','on','off')):
                if m!='on' and lv<17:continue
                sf=stage/f'{m}-{j}'/'complete.json'
                if not sf.is_file():
                    if part=='base':continue
                    return None
                meta=json.loads(sf.read_text('utf8'));keys={f"{r['key']}|{r['day']}|{r['shell']}":r['nova'] for r in meta['index']}
                for nova in meta['files']:
                    for r in packed(sf.parent/nova/f'level-{lv}.json.gz')['rows']:
                        code=f"{r['key']}|{r['day']}|{r['shell']}"
                        if code in choices[j] and keys.get(code)==nova:
                            choices[j][code][0][ix]=r['policy']
                            if m=='on':choices[j][code][2]=sum(r['observedSCC'][:2])
    return choices,plans

def validate(lv,part,script,engine):
    im=phase(lv,part)
    if im is None:return False
    choices,plans=im;stage=ROOT/part/f'L{lv}';stage.mkdir(parents=True,exist_ok=True)
    dest=stage/'guard.json.gz'
    if dest.is_file() and (stage/'receipt.json').exists():return True
    plan=stage/'plans.json.gz';save(plan,{'subjects':plans['subjects'],'days':choices,'fields':{},'daySeeds':[870251,1208749]})
    probe=stage/'probe.json.gz'
    if part!='base':
        earlier=ROOT/'base'/f'L{lv}'/'probe.json.gz'
        # Remove already certified base rows only when their complete raw, identical-input probe is present.
        if earlier.is_file():
            existing={r[0] for r in packed(earlier)['rows']};subset=[k for k in plans['subjects'] if k not in existing]
            save(plan,{'subjects':subset,'days':choices,'fields':{},'daySeeds':[870251,1208749]})
    if not probe.is_file():
        cmd=['node',str(script),'group=official','region=standard','work='+str(WORK),'root='+str(WORK.parent),'input='+str(WORK/'inputs-annotated/official'),
             'plan='+str(plan),'out='+str(probe),f'lv={lv}','n=2048','screen=160','absolute=1']
        proc=subprocess.run(cmd,capture_output=True,encoding='utf8',errors='replace')
        if proc.returncode:raise ValueError((cmd,proc.stderr[:1500]))
    tests=packed(probe)['rows']
    if part!='base':
        earlier=ROOT/'base'/f'L{lv}'/'probe.json.gz'
        if earlier.is_file():
            covered={(r[0],r[1],r[2],r[3],r[4]) for r in tests}
            tests=tests+[r for r in packed(earlier)['rows'] if tuple(r[:5]) not in covered]
    bymode={};outputs=[{},{}];reports=[]
    for k,di,s,j,m,actual,screened,checked,candidates,turnFlags,targetFlags in tests:
        if actual:bymode.setdefault((m,j),set()).add((k,di,s))
        if actual or turnFlags or targetFlags:reports.append([k,di,s,j,m,actual,screened,checked,candidates,turnFlags,targetFlags])
    for (mode,j),needed in bymode.items():
        for key,di,s in list(needed):
            if key=='Ref':needed.update((k,di,s) for k in plans['subjects'])
        scoped={(j,k,di,s):(plans['days'][j][f'{k}|{di}|{s}'][1],True,'strict-reactions') for k,di,s in needed}
        named='strict-official-'+part;execute('official','standard',lv,named,engine,j,mode,scoped,input_root=WORK/'inputs-annotated/official')
        base=LROOT/named/engine.name/'official/standard'/f'L{lv}'/f'{mode}-{j}';meta=json.loads((base/'complete.json').read_text('utf8'))
        for n,h in meta['files'].items():
            f=base/n/f'level-{lv}.json.gz';assert sha(f)==h
            for row in packed(f)['rows']:
                k,di,s=row['key'],row['day'],row['shell'];code=f'{k}|{di}|{s}'
                if (k,di,s) in needed and choices[j][code][1]==n:
                    out={t:row[t] for t in ('policy','means','se','gain','blocks','draws','observedSCC')}
                    out.update(nova=n,kind='strict-reactions',engine=engine.name,source=h);outputs[j].setdefault(code,{})[mode]=out
    count=sum(len(d)*3 for d in choices)
    if len(tests)!=count:raise ValueError(('资格探针缺行',part,lv,len(tests),count))
    save(dest,{'engine':engine.name,'days':outputs,'reports':reports,'count':len(tests),'probe':sha(probe),'source':sha(script)})
    jdump(stage/'receipt.json',{'engine':engine.name,'sha256':sha(dest),'checked':len(tests),'affected':sum(map(len,bymode.values()))})
    print(part,lv,len(tests),sum(map(len,bymode.values())),flush=True);return True

def run(part,workers):
    script,engine=build_probe();queue=([17,20,18,19,1,2,3,4,5,6,7,8,9,10,11,12,13,14,15,16] if part=='base' else list(range(1,21)));busy={};done=0
    with ThreadPoolExecutor(workers) as pool:
        while queue or busy:
            for l in list(queue):
                if len(busy)>=workers:break
                if part=='all':
                    full=WORK/'batches/0f398e61e870c16b335b/official/standard'/f'level-{l}-0-2048.json.receipt.json'
                    if not full.exists():continue
                elif not (WORK/'priority-13/results'/f'level-{l}.json.receipt.json').is_file():continue
                queue.remove(l);busy[pool.submit(validate,l,part,script,engine)]=l
            if busy:
                ends,_=wait(busy,timeout=30,return_when=FIRST_COMPLETED)
                for future in ends:
                    l=busy.pop(future)
                    try:ok=future.result()
                    except Exception:
                        jdump(ROOT/part/f'error-{l}.json',{'trace':traceback.format_exc()});raise
                    if not ok:queue.append(l);time.sleep(5)
                    else:done+=1
            else:time.sleep(30)
    jdump(ROOT/part/'complete.json',{'complete':done,'engine':engine.name})
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('part',choices=['base','all']);p.add_argument('--workers',type=int,default=1);a=p.parse_args();run(a.part,a.workers)
