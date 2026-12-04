"""Paired real-stream controls for sharing finite-stock damage dice without changing scores."""
import hashlib
import inspect
import random

from official_damage_barbs_inputs import OUT,key_digest,save
from official_damage_barbs_alias import normalize
from official_damage_barbs_kernel import program,Stream
from dpr.resource_matrix.model import targets,attack,save as saving,auto,dice
from dpr.resource_matrix.engine import SEED


def checks(test_fast=False):
    from official_damage_barbs_extension import combined
    t=targets()[10,'ranged_aoe'];rng=random.Random(461196)
    prepared=[]
    for trial in range(160):
        length=1 if trial<64 else 3;tracks=[];active=[i for i in range(4) if (trial%15+1)&(1<<i)]
        for n in range(length):
            turn=[]
            if trial%3==0:turn.append(auto([],min(192,t['hp']),target=0))
            for j in range(3):
                actors=sum(1<<i for i in active if rng.random()<.8);stock=[rng.choice([0,1,2,3,6]) for _ in range(4)]
                p={'mask':actors,'stock':stock}
                kind=(trial+j)%6
                if kind in (0,1,2):
                    e=saving(dice(3,6),16,'dex',half=kind!=0,targets=1+trial%3,scc=p)
                elif kind==3:
                    e=attack(dice(1,8),4,8,stun=16,scc=p)
                elif kind==4:
                    e=saving(dice(1,6),17,'con',half=True,scc=p,teamAutoFailMask=2)
                else:
                    e=attack(dice(1,8),4,8,burnDC=15,burn=1,sccBurn=p)
                if j==1 and trial%4==0:e=dict(e,newOwnerTurn=True,simulacrumActor=trial%8==0)
                turn.append(e)
            turn.append(attack(dice(1,8),3,7));tracks.append(turn)
        prepared.append(dict(target=t,turns=tracks,salt=trial,actorReport=bool(trial%2),
                             sccNamedLR=trial%5==0,lr=2 if trial%5==0 else 0))
    controls=[];fast_controls=[]
    for name,make in (('官方',program),('扩展',combined)):
        script,sha=make();stream=Stream(script);fast=None
        if test_fast:
            from official_damage_barbs_kernel_fast import variant
            path=variant(script,sha);candidate_sha=hashlib.sha256(path.read_text('utf8').encode()).hexdigest();fast=Stream(path)
        try:
            for n,salt in ((256,SEED),(8192,SEED^142173)):
                new=[normalize(j) for j in prepared];out=stream([*prepared,*new],n,salt)
                for j,old,h in zip(prepared,out[:len(new)],out[len(new):]):
                    if old!=h:raise ValueError((name,'同种子真实投骰不同',n,j,old,h))
                controls.append((name,sha,n,len(new),sum(j!=k for j,k in zip(prepared,new)),key_digest(out[:len(new)]),key_digest(out[len(new):]),
                                 hashlib.sha256(inspect.getsource(normalize).encode()).hexdigest()))
                if fast is not None:
                    replay=fast([*prepared,*new],n,salt)
                    if replay!=out:raise ValueError(('快速概率与原内核不同',name,n))
                    fast_controls.append((name,sha,candidate_sha,n,len(out),key_digest(out),key_digest(replay)))
        finally:
            stream.close()
            if fast is not None:fast.close()
    save(OUT/'official-barbs-dpr-dice-alias-controls.csv',('内核','骰核SHA256','每例独立样本','计划数','至少一个条件发生规范化','原完整物理结果SHA256','规范化完整物理结果SHA256','归并规则SHA256'),controls)
    if fast_controls:save(OUT/'official-barbs-dpr-save-cache-controls.csv',('版本','原内核SHA256','缓存内核SHA256','样本','物理用例','原完整结果SHA256','缓存完整结果SHA256'),fast_controls)
    print(controls,flush=True)

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--test-fast',action='store_true');checks(p.parse_args().test_fast)
