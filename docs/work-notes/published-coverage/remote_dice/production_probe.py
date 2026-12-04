"""Four already running local clients, alternating local and FLOW groups; process startup excluded."""
import gzip,hashlib,json,statistics,subprocess,sys,time,uuid
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from remote_dice.flow_host import HERE,WORK,state,sha
from remote_dice.stream import RemoteStream,request
from remote_dice.session import config
from extension_damage_kernel import Stream
from library import write

def child():
    cfg=json.loads(sys.stdin.buffer.readline());local=Stream(cfg['path'])
    remote=RemoteStream(cfg['path'],Stream,endpoint=cfg['endpoint'])
    print('ready',flush=True)
    try:
        while line:=sys.stdin.buffer.readline():
            mode=line.strip();runner=remote if mode==b'flow' else local
            t=time.perf_counter();answer=runner(cfg['jobs'],cfg['trials'],cfg['seed']);duration=time.perf_counter()-t
            digest=sha(json.dumps(answer,separators=(',',':'),allow_nan=False).encode())
            print(json.dumps([digest,duration,remote.remote_calls,remote.fallbacks,remote.local_calls]),flush=True)
    finally:local.close();remote.close()

def main():
    src=WORK/'recorded-batches.json.gz'
    if not src.exists():src=HERE/'remote-dice-recorded-batches.json.gz'
    cfg=config();allcases=json.loads(gzip.decompress(src.read_bytes()))
    cases=[allcases[i] for i in (0,1,2,5)];ep=WORK/'production-broker.json';manifest=json.loads(ep.read_text('utf8'))
    procs=[];reference=None;samples=[];previous=None
    try:
        for c in cases:
            p=subprocess.Popen([sys.executable,'-B','-X','utf8',str(Path(__file__)),'child'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
            p.stdin.write(json.dumps({**{n:c[n] for n in ('jobs','trials','seed')},'path':cfg['versions'][c['kernel']],'endpoint':str(ep)}).encode()+b'\n');p.stdin.flush();procs.append(p)
        assert all(p.stdout.readline().strip()==b'ready' for p in procs)
        def run(mode):
            start=time.perf_counter()
            for p in procs:p.stdin.write(mode.encode()+b'\n');p.stdin.flush()
            records=[json.loads(p.stdout.readline()) for p in procs]
            elapsed=time.perf_counter()-start
            return elapsed,records
        t,pre=run('local');reference=[x[0] for x in pre]
        t,pre=run('flow');assert [x[0] for x in pre]==reference and all(x[2:]==[1,0,0] for x in pre)
        for repeat in range(3):
            cycle={}
            for mode in (('local','flow') if repeat%2==0 else ('flow','local')):
                elapsed,records=run(mode);assert [v[0] for v in records]==reference and all(v[3:]==[0,0] for v in records)
                if mode=='flow':assert all(v[2]==repeat+2 for v in records)
                cycle[mode]=elapsed
            samples.append(cycle)
        stat=request(manifest,dict(op='status',request='real-'+uuid.uuid4().hex),3)
        assert stat['peakClients']>=4 and stat['workers']==8 and stat['shared']
    finally:
        for p in procs:p.stdin.close()
        for p in procs:
            try:p.wait(timeout=6)
            except subprocess.TimeoutExpired:p.kill();p.wait()
    local,flow=[statistics.median([e[m] for e in samples]) for m in ('local','flow')]
    write(HERE/'remote-dice-production-clients.csv',['重复','已热本机4客户秒','已热FLOW共享8工位秒','逐批完整结果一致'],[(i+1,e['local'],e['flow'],True) for i,e in enumerate(samples)])
    state('production-probe.json',dict(cases=[c['case'] for c in cases],clientProcesses=[p.pid for p in procs],threads=8,
        peakClients=stat['peakClients'],localMedian=local,flowMedian=flow,ratio=local/flow,fullResultSHA256=reference,trials=samples))
    print('four live clients; eight total Node slots; median local',round(local,4),'FLOW',round(flow,4),'speedup',round(local/flow,2),flush=True)
if __name__=='__main__':child() if len(sys.argv)>1 and sys.argv[1]=='child' else main()
