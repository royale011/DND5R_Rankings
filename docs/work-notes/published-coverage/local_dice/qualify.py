"""Replay recorded inputs, measure the complete mixed Stream, and issue a local Windows qualification."""
import argparse
import csv
import ctypes
import gzip
import hashlib
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time
from tempfile import NamedTemporaryFile

HERE=Path(__file__).resolve().parent;PUB=HERE.parent
sys.path.insert(0,str(PUB));from local_dice.adapter import MixedStream,PHYSICS,allowed
from local_dice.gpu import Session
from local_dice.plan import emit,results
from official_damage_barbs_kernel import program
from official_damage_barbs_extension import combined
from official_damage_barbs_kernel_fast import selected

SOURCES=('__init__.py','adapter.py','plan.py','gpu.py','opencl.py','roll_shared.h','roll.cl','fixtures.json.gz')


class JS:
    def __init__(self,path):
        self.proc=subprocess.Popen(['node',str(path),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.last_jobs=[];self.last_bytes=b''
    def __call__(self,jobs,n,seed):
        self.last_jobs=jobs
        if not jobs:return []
        wire=json.dumps({'jobs':jobs,'trials':n,'seed':seed},separators=(',',':')).encode()+b'\n'
        self.proc.stdin.write(wire);self.proc.stdin.flush();self.last_bytes=self.proc.stdout.readline().rstrip(b'\r\n');doc=json.loads(self.last_bytes)
        if 'error' in doc:raise RuntimeError(doc['error'])
        return doc['values']
    def close(self):
        if self.proc is not None:
            self.proc.stdin.close();self.proc.wait(timeout=10);self.proc=None


def serial(value):return json.dumps(value,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
def verify(a,b):
    if serial(a)!=serial(b):raise ValueError('Full unrounded JSON types or values differ')
def main(quick=False):
    if os.name!='nt':raise SystemExit('This production profile selects the local Windows RTX only.')
    k=ctypes.WinDLL('kernel32');k.GetCurrentProcess.restype=ctypes.c_void_p
    k.SetPriorityClass.argtypes=(ctypes.c_void_p,ctypes.c_ulong);k.SetPriorityClass(k.GetCurrentProcess(),0x4000)
    with gzip.open(HERE/'fixtures.json.gz','rt',encoding='utf8') as f:corpus=json.load(f)
    refs=corpus['reference'];g=refs['boundaries'];canary={'jobs':g['jobs'][0:3],'values':g['values'][0:3],'trials':g['trials'],'seed':g['seed']}
    proof={'device':'NVIDIA GeForce RTX 5080','buffer_limit_bytes':64*1024**2,'canary':canary,
           'min_jobs':{'256':1,'2048':1,'8192':1},'minimum_share':0.0}
    timings=[];checks=[];memory=Session(proof['device']);actual_device=memory.properties;memory.close()
    for physical,make in (('official',program),('expanded',combined)):
        route,sha=make();route=selected(route,sha);root=JS(route);hybrid=MixedStream(root,proof);start=time.perf_counter();hybrid._initialize();cold=time.perf_counter()-start
        try:
            for name,r in refs.items():
                jobs,n,seed=r['jobs'],r['trials'],r['seed'];w=emit(jobs,n,seed);v=results(hybrid.session.execute(w),jobs,n)
                baseline=root(jobs,n,seed);verify(v,baseline);verify(v,r['values'])
                checks.append((physical,name,len(jobs),n,hashlib.sha256(serial(v)).hexdigest(),len(serial(v)),cold))
            patterns={256:(4,16,48,96),2048:(2,8,24,64),8192:(1,4,16,48)}
            for n,counts in patterns.items():
                good=corpus['pools']['eligible'][str(n)];others=corpus['pools']['fallback'][str(n)];seed=7313621 if n==256 else 7189384
                for count in counts:
                    if len(good)<count:continue
                    for share in ('all','half'):
                        chosen=good[:count]
                        if share=='half':
                            if len(others)<count:continue
                            jobs=[j for pair in zip(others[:count],chosen) for j in pair]
                        else:jobs=list(chosen)
                        baseline=root(jobs,n,seed);verify(hybrid(jobs,n,seed),baseline)
                        if share=='half' and root.last_jobs!=others[:count]:raise ValueError('Unsupported jobs did not preserve their own order')
                        sample={'node':[],'hybrid':[]};as_bytes=serial(baseline)
                        for who in (('node','hybrid','hybrid','node') if quick else ('node','hybrid','hybrid','node','hybrid','node','node','hybrid')):
                            replay=root if who=='node' else hybrid;begin=time.perf_counter();actual=replay(jobs,n,seed);elapsed=time.perf_counter()-begin
                            if serial(actual)!=as_bytes:raise ValueError((physical,n,count,share,who))
                            sample[who].append(elapsed)
                        old=statistics.median(sample['node']);new=statistics.median(sample['hybrid'])
                        timings.append((physical,n,count,len(jobs),share,old,new,old/new,hashlib.sha256(as_bytes).hexdigest(),json.dumps(sample,separators=(',',':'))))
            class NotAvailable:
                def __init__(self,*a):raise RuntimeError('controlled CPU-only host')
            class OutOfMemory:
                def __init__(self,*a):raise MemoryError('controlled unavailable device memory')
            class LateFailure:
                def __init__(self,*a):self.i=0
                def execute(self,raw):
                    self.i+=1
                    if self.i==1:return hybrid.session.execute(raw)
                    raise RuntimeError('controlled late dispatch failure')
                def close(self):pass
            class Truncated(LateFailure):
                def execute(self,raw):
                    self.i+=1
                    return hybrid.session.execute(raw) if self.i==1 else b'\0'*8
            class BadCanary(LateFailure):
                def execute(self,raw):return bytes(len(hybrid.session.execute(raw)))
            test=corpus['pools']['eligible']['8192'][:4]+corpus['pools']['fallback']['8192'][:3];expected=root(test,8192,7189384)
            for factory in (NotAvailable,OutOfMemory,LateFailure,Truncated,BadCanary):
                chk=MixedStream(root,proof,factory);verify(chk(test,8192,7189384),expected)
                if chk.disabled is None or root.last_jobs is not test:raise ValueError('Failure did not return original batch')
                verify(chk(test,8192,7189384),expected)
                checks.append((physical,factory.__name__,len(test),8192,hashlib.sha256(serial(expected)).hexdigest(),len(serial(expected)),None))
            too_small=MixedStream(root,{**proof,'buffer_limit_bytes':1024});verify(too_small(test,8192,7189384),expected)
            if too_small.disabled is None:raise ValueError('Hard byte cap not enforced')
            invalid={**test[0],'turns':[[dict(test[0]['turns'][0][0],ifAnyHit=True)]]};assert not allowed(invalid,8192)
            checks.append((physical,'buffer-limit and unclassified conditional event',1,8192,hashlib.sha256(serial(expected)).hexdigest(),len(serial(expected)),None))
        finally:hybrid.close()
    thresholds={}
    for n in (256,2048,8192):
        matching=[r for r in timings if r[1]==n];sizes=sorted({r[2] for r in matching});eligible=[]
        for minimum in sizes:
            tail=[r for r in matching if r[2]>=minimum]
            if all(r[7]>=1.10 for r in tail) and {r[0] for r in tail}=={'official','expanded'} and {r[4] for r in tail}=={'all','half'}:eligible.append(minimum)
        # Earlier interleaved runs showed noisy crossover at four coarse jobs.
        # Keep conservative tested floors for small, medium and finalist bills.
        floor={256:48,2048:8,8192:4}[n]
        thresholds[str(n)]=min((x for x in eligible if x>=floor),default=0)
    if not thresholds['8192']:raise ValueError(('No reproducibly faster high-precision threshold',thresholds))
    for filename,head,record in [('mixed-benchmark.csv',('物理核','样本','可路由作业','整批作业','组成','原Node端到端秒','RTX加原Stream端到端秒','倍率','完整JSON SHA256','交错原始秒数'),timings),
                                 ('qualification-cases.csv',('物理核','用例','作业数','样本','完整JSON SHA256','JSON字节数','冷建GPU含见证秒'),checks)]:
        with (HERE/filename).open('w',encoding='utf-8-sig',newline='') as f:w=csv.writer(f,lineterminator='\n');w.writerow(head);w.writerows(record)
    proof.update(complete=True,physics=sorted(PHYSICS),min_jobs=thresholds,minimum_share=.5,actual_device=actual_device,
                 source_sha256={n:hashlib.sha256((HERE/n).read_bytes()).hexdigest() for n in SOURCES},
                 controls_sha256=hashlib.sha256((HERE/'qualification-cases.csv').read_bytes()).hexdigest(),
                 timings_sha256=hashlib.sha256((HERE/'mixed-benchmark.csv').read_bytes()).hexdigest())
    with NamedTemporaryFile(dir=HERE,delete=False,mode='w',encoding='utf8') as f:tmp=Path(f.name);json.dump(proof,f,ensure_ascii=False,indent=2);f.write('\n')
    os.replace(tmp,HERE/'qualification.json');print('qualified',thresholds,actual_device,'paired batches',len(timings),'controls',len(checks),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--quick',action='store_true');main(p.parse_args().quick)
