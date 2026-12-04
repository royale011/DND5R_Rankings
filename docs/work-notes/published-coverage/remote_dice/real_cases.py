"""Read recorded native dice tickets, preserving their original salt, trial count and seed."""
import gzip,hashlib,importlib.util,json,sys
from pathlib import Path
from flow_host import HERE,ROOT,WORK,sha,state
sys.path.insert(0,str(HERE.parent))
REC=ROOT/'tmp/native-dpr-roll-pilot'

def capture_splicer():
    # All missing results in this independent capture are either measured by an
    # isolated local Node or read from original SQLite stores in read-only mode.
    spec=importlib.util.spec_from_file_location('remote_fixture_source',REC/'fixtures.py')
    src=importlib.util.module_from_spec(spec);spec.loader.exec_module(src);src.HERE=WORK;src.low_priority()
    from extension_damage_kernel import Stream
    from official_damage_barbs_extension import combined
    from extension_damage_sources import cohort
    from dpr.resource_matrix.subclasses.measure import dice_event
    original=src.ReadOnly;node=Stream(combined()[0])
    class Capture(original):
        def numeric(self,jobs,n,seed):
            try:return super().numeric(jobs,n,seed)
            except src.Missing:
                if n==8192 and any(spec[0]==8192 and contains(j,'pet') for spec,j in self.payload.items()):raise src.StopCoarse()
                actual=[{**j,'turns':[[dice_event(e) for e in t] for t in j['turns']]} for j in jobs]
                # At most one unpublished personal sample for this lab fixture;
                # never persist an outcome to the production DB.
                return node(actual,n,seed)
    src.ReadOnly=Capture;k='Tamer/Splicer/HelianasGuidetoMonsterHunting'
    sheet=next(s for _,s in cohort(k,15,0) if s.person.mode=='作战')
    try:meta=src.capture(('splicer15',k,15,sheet.label,False,'close_aoe',True,False))
    finally:node.close()
    meta['status']='canonical coarse requests and first 8192 confirmation; uncached coarse rolls computed on a private local Node; no production writes'
    state('source-splicer.json',dict(capture=meta,source=sha((REC/'fixtures.py').read_bytes())))

def contains(j,kind):
    return any(e.get(kind) for t in j['turns'] for e in t)

def deck():
    cases=[]
    def add(label,source,kernel,number,check,cap):
        path=(WORK if source=='splicer15' else REC)/(source+'.jsonl.gz')
        eligible=[];seed=None
        with gzip.open(path,'rt',encoding='utf8') as f:
            for raw in f:
                n,s,digest,j=json.loads(raw)
                if n!=number or not check(j):continue
                if seed is not None and s!=seed:continue
                seed=s;eligible.append((digest,j))
        if not eligible:raise ValueError((source,number,label,'missing requested physical class'))
        ids=list(range(len(eligible))) if len(eligible)<=cap else [round(i*(len(eligible)-1)/(cap-1)) for i in range(cap)]
        selected=[eligible[i] for i in ids]
        cases.append(dict(case=label,source=source,kernel=kernel,trials=number,seed=seed,count=len(selected),
         candidates=len(eligible),sourceFileSHA256=sha(path.read_bytes()),tickets=[h for h,j in selected],jobs=[j for h,j in selected]))
    event=lambda j:{e.get('kind') for tr in j['turns'] for e in tr}
    add('手上武器与自动附伤','pal9','official',8192,lambda j:event(j)=={'attack','auto'},18)
    add('攻击与法术豁免','sorc6','official',8192,lambda j:event(j)=={'attack','save'},16)
    add('多段实体武器','echo6','official',8192,lambda j:event(j)=={'attack'},18)
    add('扩展主职范围豁免','psion5','expanded',8192,lambda j:event(j)=={'save'},18)
    add('高阶部署粗筛','pal20','official',256,lambda j:any(contains(j,k) for k in ('classCompanion','pet','deployedActor','simulacrumActor')),48)
    add('重武器混合粗筛','pal20','official',256,lambda j:event(j)=={'attack','auto'},96)
    add('拼接师同伴范围','splicer15','expanded',8192,lambda j:any(contains(j,k) for k in ('classCompanion','pet','deployedActor','simulacrumActor')),24)
    return cases

if __name__=='__main__':
    capture_splicer();cases=deck();f=WORK/'recorded-batches.json.gz';f.write_bytes(gzip.compress(json.dumps(cases,ensure_ascii=False,separators=(',',':')).encode(),mtime=0))
    print([(x['case'],x['count'],x['trials']) for x in cases])
