"""FLOW-only production packet replay, fixed temperature policy, same jobs, original seed."""
import os,sys,time,statistics,json,hashlib,threading,queue,subprocess,fcntl
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from collections import defaultdict
BASE=Path.home()/'.cache/dnd5r-strength/2026-12-02/workspace/tmp/strength-vectors/flow-tuning'
BUNDLE=Path.home()/'.cache/dnd5r-remote-dice/59a31511cc4141acf1744ed825cb44ec078bad372f3444f4d917d3f23d55b7b0'
LOCK=Path.home()/'.cache/dnd5r-compute/power-mode.lock'
def read(p):
 try:return p.read_text().strip()
 except OSError:return None
def measured(db,val):
 vals=sorted(x for x in val if x is not None)
 if not vals:return None
 return {'median':statistics.median(vals),'min':vals[0],'max':vals[-1],'n':len(vals)}
def snapshot():
 ci=Path('/sys/devices/system/cpu');hw=Path('/sys/class/hwmon')
 sensors={read(x/'name'):x for x in hw.iterdir()}
 cpus={str(i):{'core':read(ci/f'cpu{i}/topology/core_id'),'siblings':read(ci/f'cpu{i}/topology/thread_siblings_list'),'L3':read(ci/f'cpu{i}/cache/index3/shared_cpu_list')} for i in sorted(os.sched_getaffinity(0))}
 return {'utc':time.strftime('%FT%TZ',time.gmtime()),'topology':cpus,'affinity':sorted(os.sched_getaffinity(0)),'cpuset':read(Path('/sys/fs/cgroup/cpuset.cpus.effective')),
  'ac':read(Path('/sys/class/power_supply/AC0/online')),'tdp':subprocess.check_output(['z13ctl-plus','tdp','--get'],text=True),
  'thermal':read(sensors['k10temp']/'temp1_input'),'socPPT':read(sensors['amdgpu']/'power1_average'),
  'cpuEnergyReadable':os.access('/sys/class/powercap/intel-rapl:0/energy_uj',os.R_OK),'node':subprocess.check_output(['node','--version'],text=True).strip(),'mode':'exclusive CPU; GPU untouched'}
def digest(b):return hashlib.sha256(b).hexdigest()
def emit(p,obj):
 q=p.with_suffix(p.suffix+'.part');q.write_text(json.dumps(obj,ensure_ascii=True,indent=2)+'\n','utf8');os.replace(q,p)
def ticks(p):
 try:
  s=Path('/proc')/str(p.pid)/'stat';w=s.read_text().rsplit(')',1)[1].split();return (int(w[11])+int(w[12]))/os.sysconf('SC_CLK_TCK')
 except OSError:return 0.
class Slot:
 def __init__(self,cpu,programs):self.cpu=cpu;self.programs=programs;self.procs={}
 def call(self,source,jobs,n,seed):
  p=self.procs.get(source)
  if p is None:
   p=subprocess.Popen(['setpriv','--pdeathsig','TERM','taskset','-c',str(self.cpu),'node',str(self.programs[source]),'--stream'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
   self.procs[source]=p
  wire=json.dumps({'jobs':jobs,'trials':n,'seed':seed},ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()+b'\n'
  p.stdin.write(wire);p.stdin.flush();rv=p.stdout.readline(32*1024*1024)
  if not rv.startswith(b'{"values":[') or not rv.endswith(b']}\n'):raise ValueError(('invalid node frame',p.pid,repr(rv[:50])))
  return rv[11:-3]
 def close(self):
  for p in self.procs.values():
   p.stdin.close()
  for p in self.procs.values():
   try:p.wait(timeout=2)
   except subprocess.TimeoutExpired:p.terminate();p.wait()
def main():
 with LOCK.open('a') as lease:
  fcntl.flock(lease,fcntl.LOCK_EX|fcntl.LOCK_NB)
  first=snapshot();assert first['ac']=='1' and len(first['affinity'])==32 and '75' in first['tdp']
  manifest=json.loads((BUNDLE/'manifest.json').read_text())
  for name,sha in manifest['files'].items():assert digest((BUNDLE/name).read_bytes())==sha
  assert manifest['node']==first['node']
  kernels={'official':'2542e72df7740aa5fb199346','expanded':'3b3e4a25a8b4f8e0ce5b4657'}
  progs={s:BUNDLE/manifest['kernels'][k] for s,k in kernels.items()}
  fixturefiles=['new-card-official-8192.json','new-card-expanded-8192.json','new-card-expanded-2048.json']
  read0=time.perf_counter();cases=[];fixture_meta=[]
  for name in fixturefiles:
   b=(BASE/'fixtures'/name).read_bytes();j=json.loads(b);src=name.split('-')[2]
   cases.append((src,j['jobs'],j['trials'],j['seed']))
   fixture_meta.append({'name':name,'bytes':len(b),'sha':digest(b),'jobs':len(j['jobs']),'samples':j['trials'],'seed':j['seed'],'physics':j['physics']})
  inputread=time.perf_counter()-read0
  available=first['affinity']
  ccd0=list(range(8));ccd1=list(range(8,16))
  configs={'8-ccd0':ccd0,'8-split':ccd0[:4]+ccd1[:4],'16-physical':ccd0+ccd1,'16-smt-ccd0':ccd0+list(range(16,24)),'32-smt':available}
  slots={i:Slot(i,progs) for i in available};samples=[];cold=[];checks=[]
  with ThreadPoolExecutor(max_workers=32) as executor:
   try:
    # Boot every signed kernel on each CPU; cold startup is recorded separately, not attributed to throughput.
    t=time.perf_counter()
    for i,(src,jobs,n,seed) in enumerate(cases[:2]):
     fs=[executor.submit(slot.call,src,jobs[:1],256,seed) for slot in slots.values()]
     vals=[f.result() for f in fs];assert len(set(vals))==1
    cold.append({'all64KernelProcessStartsAndWarmupSec':time.perf_counter()-t})
    reference=[]
    for src,jobs,n,seed in cases:
     ref=slots[0].call(src,jobs,n,seed);rows=json.loads(b'['+ref+b']');assert len(rows)==len(jobs)
     reference.append(tuple(json.dumps(r,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode() for r in rows))
    def run(name,repetitions):
     use=configs[name];todo=queue.Queue()
     for k in range(repetitions):
      for i,(src,jobs,n,seed) in enumerate(cases):
       for j in range(0,len(jobs),4):todo.put((k,i,j))
     found={};counts={};snap=[];stop=threading.Event()
     def watch():
      while not stop.is_set():
       cfs=[int(read(Path('/sys/devices/system/cpu')/f'cpu{x}/cpufreq/scaling_cur_freq') or 0)/1e6 for x in use]
       tt=float(read(Path('/sys/class/hwmon/hwmon6/temp1_input')) or 0)/1000
       ww=float(read(Path('/sys/class/hwmon/hwmon5/power1_average')) or 0)/1e6
       snap.append((statistics.mean(cfs),tt,ww));stop.wait(.10)
     th=threading.Thread(target=watch);th.start()
     done=threading.Barrier(len(use)+1)
     def execute(cpu):
      slot=slots[cpu];done.wait();nChunks=0
      while True:
       try:k,i,j=todo.get_nowait()
       except queue.Empty:break
       src,jobs,n,seed=cases[i];val=slot.call(src,jobs[j:j+4],n,seed)
       # Compare the exact numeric arrays in the original position, not aggregate damage.
       found[k,i,j]=val;nChunks+=1
      return cpu,nChunks
     before=sum(ticks(p) for x in use for p in slots[x].procs.values())
     futures=[executor.submit(execute,x) for x in use];start=time.perf_counter();done.wait();counts=dict(f.result() for f in futures);elapsed=time.perf_counter()-start
     after=sum(ticks(p) for x in use for p in slots[x].procs.values());stop.set();th.join()
     for k in range(repetitions):
      for i,(_,jobs,_,_) in enumerate(cases):
       joined=b'['+b','.join(found[k,i,j] for j in range(0,len(jobs),4))+b']'
       vals=tuple(json.dumps(y,ensure_ascii=False,allow_nan=False,separators=(',',':')).encode() for y in json.loads(joined))
       if vals!=reference[i]:raise ValueError(('ordered-result mismatch',name,k,i))
     return {'configuration':name,'wall':elapsed,'jobs':sum(len(j) for _,j,n,s in cases)*repetitions,'usefulCPUSeconds':after-before,'effectiveCPUs':(after-before)/elapsed,'slotsWithWork':sum(bool(c) for c in counts.values()),'chunksPerSlot':counts,'freqGHz':measured(None,[q[0] for q in snap]),'TctlC':measured(None,[q[1] for q in snap]),'SoCPPTW':measured(None,[q[2] for q in snap])}
    order=['8-ccd0','16-physical','32-smt','8-split','16-smt-ccd0']
    for name in order:run(name,1)
    for rep in range(5):
     # Latin-square rotation and reversal prevent one core count from consistently sampling the cold or hot machine.
     names=(order if rep%2==0 else order[::-1]);names=names[rep:]+names[:rep]
     for name in names:
      v=run(name,6);v['rep']=rep;samples.append(v);emit(BASE/'cpu-grid-progress.json',samples)
    summary={}
    for name in order:
     s=[x for x in samples if x['configuration']==name]
     summary[name]={'seconds':measured(None,[x['wall'] for x in s]),'jobsPerSec':statistics.median(x['jobs']/x['wall'] for x in s),'effCores':statistics.median(x['effectiveCPUs'] for x in s),'GHZ':statistics.median(x['freqGHz']['median'] for x in s),'temperatureC':statistics.median(x['TctlC']['median'] for x in s),'socPPTW':statistics.median(x['SoCPPTW']['median'] for x in s)}
    result={'before':first,'after':snapshot(),'fixtures':fixture_meta,'orderedOutputSha':[digest(b'['+b','.join(r)+b']') for r in reference],'readOnFLOWSeconds':inputread,'cold':cold,'configs':configs,'summary':summary,'trials':samples,'best':min(summary,key=lambda k:summary[k]['seconds']['median']),'timing':'From barrier release through complete pipe read for all chunks. Verification is outside timer; local CPU sampler/pipe encode/decode included.'}
    emit(BASE/'cpu-grid.json',result);print(json.dumps(summary),flush=True)
   finally:
    for x in slots.values():x.close()
if __name__=='__main__':main()
