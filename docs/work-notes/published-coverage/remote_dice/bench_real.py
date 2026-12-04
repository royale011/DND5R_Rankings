"""Foundational A/B replays on already recorded physical dice, with local and SSH endpoints."""
import gzip,hashlib,json,os,secrets,statistics,subprocess,sys,threading,time,uuid
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from remote_dice.flow_host import HERE,WORK,state,sha
from remote_dice.stream import RemoteStream,checked,request,work_units

if __name__=='__main__' and len(sys.argv)>1 and sys.argv[1]=='child':
    print('ready',flush=True);q=json.loads(sys.stdin.buffer.readline())
    stream=RemoteStream(q['script'],endpoint=q['endpoint'],min_jobs=1,min_units=0)
    answer=stream(q['jobs'],q['trials'],q['seed'])
    print(json.dumps([os.getpid(),stream.remote_calls,stream.local_calls,answer],separators=(',',':')),flush=True);stream.close();sys.exit(0)

from bench import Local,sec
from broker import Server,Handler,Hub
from session import config
from library import write

def merged(parts):return '['+','.join(p[1:-1] for p in parts if p!='[]')+']'
class Reference:
    def __init__(self,cfg,threads):
        self.pool=ThreadPoolExecutor(threads);self.nodes={};self.threads=threads
        for key in ('official','expanded'):
            self.nodes[key]=[Local(cfg['versions'][key]) for _ in range(threads)]
    def raw(self,c):
        jobs=c['jobs'];stem=self.nodes[c['kernel']];step=(len(jobs)+self.threads-1)//self.threads
        parts=[self.pool.submit(node.raw,jobs[i:i+step],c['trials'],c['seed']) for node,i in zip(stem,range(0,len(jobs),step))]
        return merged([p.result() for p in parts])
    def close(self):
        for family in self.nodes.values():
            for p in family:p.close()
        self.pool.shutdown()

def main():
    cfg=config();src=WORK/'recorded-batches.json.gz'
    if not src.exists():src=HERE/'remote-dice-recorded-batches.json.gz'
    cases=json.loads(gzip.decompress(src.read_bytes()));threads=8;costs={};expected={}
    one=Reference(cfg,1);equal=Reference(cfg,threads);rawrows=[]
    for c in cases:
        k=c['case'];expected[k]=one.raw(c)
        if equal.raw(c)!=expected[k]:raise ValueError('local worker partition differs')
        costs[k]={'one':[],'eight':[],'remote':[]}
    for repeat in range(3):
        for c in cases[::1 if repeat%2==0 else -1]:
            duration,raw=sec(one.raw,c);assert raw==expected[c['case']]
            costs[c['case']]['one'].append(duration)
    children=[subprocess.Popen([sys.executable,'-B','-X','utf8',str(Path(__file__)),'child'],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE) for _ in range(4)]
    for proc in children:
        if proc.stdout.readline().strip()!=b'ready':raise RuntimeError('multiprocess client not ready')
    temp=WORK/'benchmark-broker.json';hub=Hub(cfg,threads,90,deadline=35)
    server=Server(('127.0.0.1',0),Handler);server.hub=hub;server.token=secrets.token_hex(32)
    endpoint={'token':server.token,'port':server.server_address[1],'tag':cfg['tag']};state(temp.name,endpoint)
    broker=threading.Thread(target=server.serve_forever,daemon=True);broker.start()
    def remote(c):
        key=cfg['entries'][cfg['versions'][c['kernel']]]['key']
        ans=request(endpoint,dict(op='roll',request=uuid.uuid4().hex,kernel=key,jobs=c['jobs'],trials=c['trials'],seed=c['seed']),35)
        raw=ans['raw']
        if ans['sha256']!=sha(raw.encode()):raise ValueError('raw checksum mismatch')
        checked(raw,c['jobs'],cfg['entries'][cfg['versions'][c['kernel']]])
        return raw
    try:
        start=time.perf_counter()
        for c in cases:
            if remote(c)!=expected[c['case']]:raise ValueError('real warmup differed')
        first=time.perf_counter()-start
        for repeat in range(3):
            for c in cases[::1 if repeat%2==0 else -1]:
                if time.perf_counter()-start>25:raise RuntimeError('stop before exclusive control window expires')
                sequence=('eight','remote') if (repeat+cases.index(c))%2==0 else ('remote','eight')
                for mode in sequence:
                    duration,observed=sec(remote if mode=='remote' else equal.raw,c)
                    if observed!=expected[c['case']]:raise ValueError(('real full byte mismatch',c['case'],mode,repeat))
                    costs[c['case']][mode].append(duration)
        chosen=[cases[i] for i in (0,1,2,6)]
        def one_client(item):
            p,c=item;payload=dict(script=cfg['versions'][c['kernel']],endpoint=str(temp),jobs=c['jobs'],trials=c['trials'],seed=c['seed'])
            out,err=p.communicate(json.dumps(payload,separators=(',',':')).encode()+b'\n',timeout=18)
            if p.returncode:raise ValueError(err.decode()[-300:])
            pid,r,l,values=json.loads(out)
            assert r==1 and l==0 and values==json.loads(expected[c['case']])
            return pid
        ts=time.perf_counter()
        with ThreadPoolExecutor(4) as pool:pids=list(pool.map(one_client,zip(children,chosen)))
        multi=time.perf_counter()-ts;stats=request(endpoint,{'op':'status','request':'final'},3)
        assert len(set(pids))==4 and stats['peakClients']>=2 and stats['workers']==8
    finally:
        server.shutdown();server.server_close();hub.close();broker.join(timeout=2)
        exclusive=time.perf_counter()-start;temp.unlink(missing_ok=True);one.close();equal.close()
        for p in children:
            if p.poll() is None:p.kill();p.wait()
    for c in cases:
        names=costs[c['case']];a,b,r=[statistics.median(names[k]) for k in ('one','eight','remote')]
        rawrows.append((c['case'],c['source'],c['kernel'],c['count'],c['trials'],c['seed'],work_units(c['jobs'],c['trials']),
            a,b,r,min(names['remote']),max(names['remote']),a/r,b/r,sha(expected[c['case']].encode()),c['sourceFileSHA256']))
    write(HERE/'remote-dice-recorded-benchmark.csv',['实票类型','来源样本','骰核','任务数','每条投骰','种子','估计事件试次','本机单Stream中位秒','本机8Stream中位秒','FLOW8线程含通信中位秒','FLOW最短秒','FLOW最长秒','本机单Stream/FLOW','本机8Stream/FLOW','完整Node JSON SHA256','来源文件SHA256'],rawrows)
    state('recorded-benchmark.json',dict(bundle=cfg['tag'],source=sha(src.read_bytes()),warmupSeconds=first,exclusiveSeconds=exclusive,threads=threads,
          repeats=3,batches=rawrows,clockSamples=costs,clientPids=pids,clientPeak=stats['peakClients'],multiClientSeconds=multi,multiSequentialSeconds=sum(statistics.median(costs[c['case']]['remote']) for c in chosen)))
    print('exclusive',round(exclusive,3),'real batches',len(cases),'client peak',stats['peakClients'],'multi wall',round(multi,4))
    print([(r[0],round(r[10],3),round(r[12],2)) for r in rawrows])
if __name__=='__main__':main()
