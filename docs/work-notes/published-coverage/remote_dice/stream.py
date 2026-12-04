"""Function-compatible stream. All official caches and durable publications stay in the caller."""
import atexit,hashlib,hmac,json,math,os,socket,threading,time
from functools import lru_cache
from pathlib import Path
from .flow_host import ROOT,WORK

MAX=38*1024*1024
@lru_cache(maxsize=24)
def file_digest(path,size,mtime):
    with Path(path).open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()

def entry(config,path):
    path=Path(path).resolve();info=config['entries'].get(str(path))
    if not info:return None
    deps={path:info['original']}
    for name in ('martial.mjs','dunamancy.mjs','orb.mjs'):
        dependency=(ROOT/'dpr/resource_matrix/subclasses'/name) if name=='orb.mjs' else path.parent/name
        deps[dependency]=config['hashes'][info['key']+'/'+name]
    for dependency,expected in deps.items():
        st=dependency.stat()
        if file_digest(str(dependency),st.st_size,st.st_mtime_ns)!=expected:return None
    return info

def truth(value):
    return True if isinstance(value,(list,dict)) else bool(value)

def result_width(job,schema):
    turns=job['turns'];base=4+2*truth(job.get('actorReport'))
    if not any(turns):return base
    if len(turns)==1 and len(turns[0])==1:
        item=turns[0][0]
        if (item.get('kind') in ('auto','save') and all(not truth(item.get(k)) for k in schema['exactBlocked'])
            and all(k not in item for k in schema['exactAbsent'])):return base
    return base+len(turns)*(truth(job.get('report'))+2*truth(job.get('trajectory')))

def checked(raw,jobs,schema):
    values=json.loads(raw)
    if not isinstance(values,list) or len(values)!=len(jobs):raise ValueError('incomplete numeric batch')
    for job,row in zip(jobs,values):
        if (not isinstance(row,list) or len(row)!=result_width(job,schema) or
            any(type(n) not in (int,float) or not math.isfinite(n) for n in row)):
            raise ValueError('invalid numeric row, output width or nonfinite value')
    return values

def work_units(jobs,n):
    """A scheduling estimate only. A reroll, repeated attack and extra body
    imply more work; nothing inferred here changes a single numeric job."""
    total=0;nontrivial=False
    for job in jobs:
        count=max(1,job.get('target',{}).get('count',1))
        for turn in job.get('turns',()):
            for e in turn:
                hits=max(1,e.get('count',1));victims=min(count,e.get('targets',1) or 1)
                special=any(k in e for k in ('scc','dunamancy','orbDice','martial','stun','extWormDC','extGrappleTest','extPoisonWeb'))
                nontrivial|=e.get('kind')=='attack' or bool(e.get('deployedActor') or e.get('pet') or e.get('classCompanion') or
                    e.get('simulacrumActor') or e.get('dunamancy') or e.get('orbDice') or any(k.startswith('ext') for k in e))
                total+=hits*victims*(1+int(special))
    return total*n if nontrivial else 0

def request(endpoint,operation,timeout):
    message=json.dumps({'token':endpoint['token'],**operation},separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()+b'\n'
    if len(message)>=MAX:raise ValueError('numeric frame is too large')
    with socket.create_connection(('127.0.0.1',endpoint['port']),timeout=min(2,timeout)) as conn:
        conn.settimeout(timeout);conn.sendall(message)
        with conn.makefile('rb') as f:reply=f.readline(MAX)
    if not reply.endswith(b'\n') or len(reply)>=MAX:raise ConnectionError('incomplete numeric reply')
    answer=json.loads(reply)
    if not hmac.compare_digest(str(answer.get('request','')),str(operation.get('request',''))):raise ConnectionError('unmatched reply')
    if not answer.get('ok'):raise ConnectionError(answer.get('error','worker unavailable'))
    return answer

class RemoteStream:
    def __init__(self,path,local_factory=None,*,endpoint=None,min_jobs=8,min_units=262144,timeout=185,clock=time.monotonic):
        if local_factory is None:
            from extension_damage_kernel import Stream
            local_factory=Stream
        self.path=Path(path);self.local_factory=local_factory
        chosen=endpoint or os.environ.get('DND5R_REMOTE_DICE_ENDPOINT')
        self.endpoint=Path(chosen) if chosen else None
        self.min_jobs=min_jobs;self.min_units=min_units;self.timeout=timeout;self.clock=clock
        self.local=None;self.cooldown=0.;self.lock=threading.RLock();self.counter=0
        self.remote_calls=self.local_calls=self.fallbacks=0;self.last_error=''
        atexit.register(self.close)
    def _local(self):
        if self.local is None:self.local=self.local_factory(self.path)
        return self.local
    @property
    def proc(self):
        # Compatibility for existing local process/CPU diagnostics.
        return self._local().proc
    def __call__(self,jobs,n,seed):
        if not jobs:return []
        with self.lock:
            eligible=bool(self.endpoint) and len(jobs)>=self.min_jobs and self.clock()>=self.cooldown
            if eligible:
                try:eligible=work_units(jobs,n)>=self.min_units
                except (AttributeError,KeyError,TypeError,ValueError):eligible=False
            if eligible:
                try:
                    endpoint=json.loads(self.endpoint.read_text('utf8'))
                    bundle=json.loads((WORK/'bundle.json').read_text('utf8'));schema=entry(bundle,self.path)
                    if schema and endpoint['tag']==bundle['tag']:
                        self.counter+=1;identifier=f'{os.getpid()}-{id(self)}-{self.counter}'
                        ans=request(endpoint,dict(op='roll',request=identifier,kernel=schema['key'],jobs=jobs,trials=n,seed=seed),self.timeout)
                        raw=ans['raw']
                        if hashlib.sha256(raw.encode()).hexdigest()!=ans['sha256']:raise ConnectionError('checksum mismatch')
                        values=checked(raw,jobs,schema)
                        self.remote_calls+=1;return values
                except (OSError,ValueError,KeyError,TypeError,ConnectionError) as exc:
                    self.fallbacks+=1;self.last_error=type(exc).__name__+': '+str(exc)[:150];self.cooldown=self.clock()+15.
            self.local_calls+=1
            return self._local()(jobs,n,seed)
    def close(self):
        with self.lock:
            if self.local is not None:self.local.close();self.local=None
        try:atexit.unregister(self.close)
        except ValueError:pass
