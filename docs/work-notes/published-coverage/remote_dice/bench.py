"""One bounded exclusive CPU window, warmed/cold exact output comparisons and dispatch thresholds."""
import argparse,hashlib,json,platform,subprocess,sys,time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from flow_host import HERE,ROOT,WORK,state,sha
from session import Session,config
sys.path.insert(0,str(HERE.parent))
from extension_damage_kernel import Stream
from library import write

def fixtures():
    from dpr.resource_matrix.model import targets,attack,save,dice,auto
    t=targets()[17,'ranged_aoe']
    cases=[]
    for k in range(160):
        s={'mask':5 if k%2 else 3,'stock':[1,1,1,0]};ty=k%8
        body=[attack(dice(1,8),5,11,count=2+(k%3),edge=bool(k%2),weapon=True)]
        if ty in (0,1,3,5,6,7):body.append(save(dice(3,6),17,'dex',half=True,targets=1+(k%3),scc=s))
        if ty in (1,2,6):body.append(dict(attack(dice(2,6),4,9),deployedActor=True))
        if ty==3:body.insert(0,auto([],12,target=0))
        if ty==4:body=[save(dice(4,6),17,'con',half=False)]
        if ty==5:body.append(dict(attack(dice(3,8),0,8),orbDice=3,maxLeaps=2,targets=3))
        if ty==7:body.append(dict(save(dice(2,4),16,'dex',half=False),extPoisonWeb=True,pet=True))
        cases.append(dict(target=dict(t,count=1+k%3,hp=75+4*k),turns=[body]*(1 if k%3==0 else 3),salt=10133+7919*k,
                          actorReport=bool(k%3),trajectory=bool(k%4),report=bool(k%5)))
    return cases

class Local:
    def __init__(self,path):
        self.proc=subprocess.Popen(['node',str(path),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    def raw(self,jobs,n,seed):
        packet=json.dumps(dict(jobs=jobs,trials=n,seed=seed),separators=(',',':')).encode()+b'\n'
        self.proc.stdin.write(packet);self.proc.stdin.flush();r=self.proc.stdout.readline()
        if not r.startswith(b'{"values":') or not r.endswith(b'}\n'):raise RuntimeError(r[:300])
        return r[len(b'{"values":'):-2].decode()
    def close(self):
        self.proc.stdin.close();self.proc.wait(timeout=10)

def sec(fn,*args):
    t=time.perf_counter();v=fn(*args);return time.perf_counter()-t,v

def main(threads):
    cfg=config();jobs=fixtures();levels=[('tiny',1,256),('coarse',16,256),('medium',8,8192),('large',32,8192)]
    original={};local={};rows=[];cold_local={};controls=[]
    # Local full runs happen before the remote lease, leaving the GPU free.
    for label,path in cfg['versions'].items():
        t=time.perf_counter();p=Local(path);local[label]=p
        li,r=sec(p.raw,jobs[:1],256,656321);cold_local[label]=time.perf_counter()-t
        original[label,'warmup']=r
        for tag,count,n in levels:
            cost,got=sec(p.raw,jobs[:count],n,7112347);original[label,tag]=(cost,got)
        if '/original' not in label:
            extra={**jobs[2],'salt':-29,'turns':[[{'kind':'auto','dice':[[7,6,1]],'flat':0,'targets':2,'deployedActor':True}]]}
            group=[jobs[7],extra,jobs[7],jobs[1],jobs[0]];original[label,'order']=p.raw(group,512,2147329947)
    # Only this short section holds the shared CPU/GPU power-mode lock.
    start=time.perf_counter()
    try:
        session=Session(cfg,threads,deadline=120)
    except Exception:
        for p in local.values():p.close()
        raise
    startup=time.perf_counter()-start;opened=time.perf_counter()
    try:
        for label,path in cfg['versions'].items():
            key=cfg['entries'][path]['key'];first,cold=sec(session.submit,key,jobs[:1],256,656321,1)
            if cold!=original[label,'warmup']:raise ValueError(('cold mismatch',label))
            for tag,count,n in levels:
                duration,value=sec(session.submit,key,jobs[:count],n,7112347,threads)
                previous,expected=original[label,tag]
                if value!=expected or len(json.loads(value))!=count:raise ValueError(('byte-for-byte mismatch',label,tag))
                rows.append((label,tag,count,n,7112347,threads,previous,duration,previous/duration,sha(value.encode()),len(value)))
            controls.append((label,'first request',1,256,sha(cold.encode()),cold_local[label],first))
            if '/original' not in label:
                extra={**jobs[2],'salt':-29,'turns':[[{'kind':'auto','dice':[[7,6,1]],'flat':0,'targets':2,'deployedActor':True}]]}
                group=[jobs[7],extra,jobs[7],jobs[1],jobs[0]]
                for width in (1,3,threads):
                    _,actual=sec(session.submit,key,group,512,2147329947,width)
                    if actual!=original[label,'order']:raise ValueError('duplicate/order/seed mismatch')
                    controls.append((label,'duplicate and shuffled order / width '+str(width),len(group),512,sha(actual.encode()),None,None))
    finally:
        session.close()
        for p in local.values():p.close()
    spent=time.perf_counter()-opened
    write(HERE/'remote-dice-benchmark.csv',['骰核','固定批次','独立任务数','每任务投骰数','种子','远端并行上限','本机热线端到端秒','远端热线端到端秒','远端对本机单Stream倍数','完整Node结果SHA256','实际输出字节数'],rows)
    write(HERE/'remote-dice-controls.csv',['骰核','校验','任务数','每任务投骰数','完整Node结果SHA256','本地冷起及首次请求秒','远端连接后首次请求秒'],controls)
    state('benchmark.json',{'node':cfg['node'],'tag':cfg['tag'],'wireSSHStartupSeconds':startup,'exclusiveElapsedSeconds':spent,
          'threads':threads,'cases':rows,'controls':controls,'host':platform.node(),'profile':'Z13 stock balanced with verified 75/93/93 W override'})
    print('SSH ready seconds:',round(startup,3),'exclusive seconds:',round(spent,3),'matched:',len(rows)+len(controls))
    for n in ('official','expanded'):
        print(n,[(r[1],round(r[6],4),round(r[7],4),round(r[8],2)) for r in rows if r[0]==n])
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--threads',type=int,default=8);main(p.parse_args().threads)
