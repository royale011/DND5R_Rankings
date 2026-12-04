"""Reproduce all fourteen untouched controlled seats with the joint source in fresh workers."""
import argparse,json
from concurrent.futures import ProcessPoolExecutor
from library import HERE,TMP,CORE,write
from prepare import readzip,writezip
from run_trial import digest
from parity_residual_run import WORK

def one(lv):
    import legacy_checks as lc
    from parity_controls import enable_surge_relay
    from parity_probe_cards import install
    from book_parents import register
    install();enable_surge_relay();register();dst=WORK/'frozen-control-replay'
    lc.LEG=dst/'ward-engine';lc.SHARES={}
    args=(lv,['@only-unchanged-controls'],dst);lc.runlevel(args);lc.guardlevel(args)
    f=dst/'legacy'/f'level-{lv}.json.gz';raw=readzip(f)
    assert set(raw)=={'Ref',*CORE}
    proof={'result':digest(f),'nativeInput':digest(dst/'legacy-in'/f.name),'ward':digest(lc.LEG/'ward_rolls.mjs'),'clock':'same four preps, stock weights and per-dose controls'}
    f.with_name(f'level-{lv}.receipt.json').write_text(json.dumps(proof,sort_keys=True),'utf8')
    return lv
if __name__=='__main__':
    from parity_controls import ward_engine
    p=argparse.ArgumentParser();p.add_argument('--jobs',type=int,default=3);p.add_argument('--levels',type=int,nargs='+',default=list(range(2,21)))
    x=p.parse_args();ward_engine(WORK/'frozen-control-replay')
    with ProcessPoolExecutor(x.jobs,max_tasks_per_child=1) as pool:
        for i,v in enumerate(pool.map(one,x.levels),1):
            if i==len(x.levels) or i%4==0:print(i,'unmodified core controls',flush=True)
