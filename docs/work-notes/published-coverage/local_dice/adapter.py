"""Route a certified, profitable subset to the local RTX; preserve the original Stream contract."""
import hashlib
import json
import math
import os
from pathlib import Path
import threading

from .gpu import Session
from .plan import emit,ok,results

HERE=Path(__file__).resolve().parent
PHYSICS={'caa303dfb63e0873df54780efe31bb222962357d0f93424965773a56a9fe8408',
         '34149ac4a07638b85660e989a5885fff94dd4671633f749212c3bd91107594b7'}


def allowed(job,n):
    try:
        if not ok(job):return False
        t=job['target'];return n*(t['hp']*t['count'])**2<=2**53
    except (TypeError,KeyError,ValueError,OverflowError,AttributeError,IndexError):return False


class MixedStream:
    def __init__(self,original,proof,factory=Session):
        self.original=original;self.proof=proof;self.factory=factory;self.session=None;self.disabled=None;self.lock=threading.RLock()
        self.calls=0;self.gpu_jobs=0;self.fallback_jobs=0
    def __getattr__(self,name):return getattr(self.original,name)
    def _fallback(self,jobs,n,seed):
        self.fallback_jobs+=len(jobs);return self.original(jobs,n,seed)
    def _initialize(self):
        if self.session is not None:return
        self.session=self.factory(self.proof['device'],self.proof['buffer_limit_bytes'])
        example=self.proof['canary'];jobs=example['jobs'];n=example['trials'];seed=example['seed']
        got=results(self.session.execute(emit(jobs,n,seed)),jobs,n)
        if json.dumps(got,separators=(',',':'))!=json.dumps(example['values'],separators=(',',':')):
            raise RuntimeError('OpenCL device did not reproduce the signed reference draw')
    def __call__(self,jobs,n,seed):
        with self.lock:return self._evaluate(jobs,n,seed)
    def _evaluate(self,jobs,n,seed):
        # The original sampler resets both streams from the job salt. No job
        # is reordered within either stream or within the returned result.
        if not jobs:return []
        cap=self.proof['min_jobs'].get(str(n));self.calls+=1
        if self.disabled or not cap or len(jobs)<cap or len(jobs)>800 or n not in (256,2048,8192) or type(seed) is not int or not 0<=seed<2**32:
            return self._fallback(jobs,n,seed)
        chosen=[];rest=[]
        for i,j in enumerate(jobs):(chosen if allowed(j,n) else rest).append(i)
        if len(chosen)<cap or len(chosen)<self.proof['minimum_share']*len(jobs):return self._fallback(jobs,n,seed)
        selected=[jobs[i] for i in chosen]
        try:
            self._initialize();raw=self.session.execute(emit(selected,n,seed))
            if len(raw)!=len(chosen)*15*8:raise ValueError('Incomplete OpenCL result')
            native=results(raw,selected,n)
            for j,row in zip(selected,native):
                ceiling=j['target']['hp']*j['target']['count']/len(j['turns'])
                if not all(math.isfinite(x) and x>=0 for x in row) or row[1]>min(ceiling,row[0])+1e-10 or row[2]>1:
                    raise ValueError('Impossible native result')
                if j.get('actorReport') and (row[-2]>row[0]+1e-10 or row[-1]>row[1]+1e-10):raise ValueError('Impossible native attribution')
        except Exception as err:
            self.disabled=f'{type(err).__name__}: {err}'
            if self.session is not None:
                try:self.session.close()
                except Exception:pass
                self.session=None
            return self._fallback(jobs,n,seed)
        extra=self._fallback([jobs[i] for i in rest],n,seed) if rest else []
        if len(extra)!=len(rest):raise ValueError('Incomplete result from the original sampler')
        out=[None]*len(jobs)
        for i,v in zip(chosen,native):out[i]=v
        for i,v in zip(rest,extra):out[i]=v
        self.gpu_jobs+=len(native);return out
    def close(self):
        with self.lock:
            try:
                if self.session is not None:self.session.close()
            finally:
                self.session=None;callback=getattr(self.original,'close',None)
                if callback:callback()


def wrap(stream,physics,*,enabled=True):
    if not enabled or os.name!='nt' or physics not in PHYSICS:return stream
    path=HERE/'qualification.json'
    try:
        proof=json.loads(path.read_text('utf8'))
        if proof.get('complete') is not True or physics not in proof['physics']:return stream
        for name,digest in proof['source_sha256'].items():
            if Path(name).name!=name or hashlib.sha256((HERE/name).read_bytes()).hexdigest()!=digest:return stream
    except (OSError,KeyError,ValueError,TypeError):return stream
    return MixedStream(stream,proof)
