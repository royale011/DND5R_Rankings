"""Cache a fixed spell's conditional save probability without consuming or reordering any draw."""
from pathlib import Path
from contextlib import contextmanager
import csv
import hashlib
import os
from tempfile import NamedTemporaryFile
from official_damage_atomic import replace
from official_damage_barbs_alias import OFFICIAL,EXPANDED


BLOCK='''        const die=t===0?(rule.savePenaltyDie||0):0;
        let weighted=0,total=0;
        for(let q=1;q<=Math.max(1,die);q++){
          const modifier=rule.sccBonus??saves[rule.stat];
          const base=failProb(rule.dc,modifier-(die?q:0));
          const original=saveProbability({...rule,savePenaltyDie:0},modifier-(die?q:0),t);
          weighted+=(1-original)*base;total+=1-original;
        }
        const changed=sccRandom()<(total?weighted/total:0);'''


def variant(script,physics):
    if physics not in (OFFICIAL,EXPANDED):return script
    src=script.read_text('utf8');martial=(script.parent/'martial.mjs').read_text('utf8');duna=(script.parent/'dunamancy.mjs').read_text('utf8')
    if hashlib.sha256((src+'\0'+martial+'\0'+duna).encode()).hexdigest()!=physics:raise ValueError('物理闭包签名不符')
    loc='  const plan=turns.flat();';sense='        const changed=sccRandom()<(total?weighted/total:0);'
    if src.count(BLOCK)!=1 or src.count(loc)!=1:raise ValueError('旧概率完整表达式或准备计划改变')
    # Only prepared events already present in `plan` can have cache entries.
    # New riders carrying a dynamic DC/modifier still execute the entire
    # original expression. The frozen code never mutates the save parameters
    # of one of its pre-existing prepared event objects.
    helpers='''
  for(const event of plan){if(event.scc)Object.defineProperty(event,sccCacheKey,{value:[]});}
  function sccConditionalChance(rule,t) {
    const cell=rule[sccCacheKey];
    if(cell && cell[t]!==undefined)return cell[t];
'''+BLOCK.replace('        let weighted=0,total=0;', '''        if(!die){
          const modifier=rule.sccBonus??saves[rule.stat];
          const base=failProb(rule.dc,modifier);
          const original=saveProbability(rule,modifier,t);
          const total=1-original;
          const chance=total ? (total*base)/total : 0;
          if(cell)cell[t]=chance;
          return chance;
        }
        const zeroPenalty={...rule,savePenaltyDie:0};
        let weighted=0,total=0;''').replace('saveProbability({...rule,savePenaltyDie:0},modifier-(die?q:0),t)','saveProbability(zeroPenalty,modifier-(die?q:0),t)').replace(sense,'''        const chance=total?weighted/total:0;
        if(cell)cell[t]=chance;
        return chance;''')+'\n  }'
    if src.count('let input,trials;')!=1:raise ValueError('投骰作用域改变')
    new=src.replace('let input,trials;','const sccCacheKey=Symbol("fixed save");\nlet input,trials;').replace(BLOCK,'        const changed=sccRandom()<sccConditionalChance(rule,t);').replace(loc,loc+helpers)
    digest=hashlib.sha256(new.encode()).hexdigest();out=script.with_name('simulate-save-cache-'+digest[:16]+'.mjs')
    if out.is_file():
        if hashlib.sha256(out.read_text('utf8').encode()).hexdigest()!=digest:raise ValueError('快速重放器实物校验失败')
        return out
    with NamedTemporaryFile(dir=out.parent,mode='w',encoding='utf8',delete=False) as fp:
        tmp=Path(fp.name);fp.write(new)
    replace(tmp,out);return out


def cpu(stream):
    import ctypes, os, time
    if os.name!='nt':return time.perf_counter()
    from ctypes import wintypes
    ticks=[wintypes.FILETIME() for _ in range(4)]
    kernel=ctypes.WinDLL('kernel32',use_last_error=True)
    kernel.GetProcessTimes.argtypes=(wintypes.HANDLE,*([ctypes.POINTER(wintypes.FILETIME)]*4))
    if not kernel.GetProcessTimes(int(stream.proc._handle),*(ctypes.byref(v) for v in ticks)):raise ctypes.WinError(ctypes.get_last_error())
    return sum(v.dwLowDateTime+(v.dwHighDateTime<<32) for v in ticks[2:])/1.e7


def selected(script,physics):
    from official_damage_barbs_inputs import OUT,HERE
    if physics not in (OFFICIAL,EXPANDED):return script
    proof=next((d/'official-barbs-dpr-save-cache-controls.csv' for d in (OUT,HERE) if (d/'official-barbs-dpr-save-cache-controls.csv').is_file()),None)
    if proof is None:return script
    fast=variant(script,physics);candidate=hashlib.sha256(fast.read_text('utf8').encode()).hexdigest()
    with proof.open(encoding='utf-8-sig',newline='') as f:
        samples={int(r['样本']) for r in csv.DictReader(f) if r['原内核SHA256']==physics and r['缓存内核SHA256']==candidate
                 and r['原完整结果SHA256']==r['缓存完整结果SHA256'] and int(r['物理用例'])>=320}
    if samples!={256,8192}:return script
    cost={'原':0.,'快':0.};tested=set()
    for file in proof.parent.glob('official-barbs-dpr-dice-save-cache-*.csv'):
        if file==proof:continue
        with file.open(encoding='utf-8-sig',newline='') as f:
            groups={}
            for r in csv.DictReader(f):
                if r.get('骰核SHA256')!=physics or r.get('缓存内核SHA256')!=candidate:continue
                k=r['身份'],r['样本'];groups.setdefault(k,{}).setdefault(r['版本'],[]).append((r['完整结果SHA256'],float(r['Node CPU秒'])))
            for (who,sample),both in groups.items():
                if set(both)!={'原','快'} or len({d for group in both.values() for d,_ in group})!=1:return script
                if sample!='8192':continue
                for version,group in both.items():cost[version]+=sum(v for _,v in group)/len(group)
                tested.add(who)
    return fast if len(tested)>=2 and cost['快']<.96*cost['原'] else script


def numeric_stream(script,physics,local_factory):
    """Route only cache misses for one of the two verified numeric programs."""
    if physics not in (OFFICIAL,EXPANDED):
        return local_factory(script)
    from official_damage_barbs_inputs import ROOT
    endpoint=os.environ.get('DND5R_REMOTE_DICE_ENDPOINT')
    if not endpoint:
        active=ROOT/'tmp/published-coverage/remote-dice/production-broker.json'
        endpoint=active if active.is_file() else None
    if endpoint:
        from remote_dice import RemoteStream
        stream=RemoteStream(script,local_factory=local_factory,endpoint=endpoint)
    else:
        stream=local_factory(script)
    from local_dice import wrap
    return wrap(stream,physics)


@contextmanager
def worker(module,make,cls=None):
    from official_dpr_party_policies import live
    from official_dpr_paladin_effects import certified
    from native_jobs.encoding import for_jobs
    from remote_cohorts.stable_choices import verified
    script,physics=make();choice=selected(script,physics);original=module.Stream
    module.Stream=lambda path:numeric_stream(choice,physics,original) if path==script else original(path)
    try:
        with for_jobs(),certified(cls),verified(cls),live(module):yield
    finally:module.Stream=original
