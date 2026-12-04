"""One loopback transport for multiple Windows workers sharing the single verified FLOW lease."""
import argparse,hashlib,hmac,json,os,secrets,socketserver,sys,threading,time,uuid
from pathlib import Path
if __package__:
    from .flow_host import WORK,state,remote
    from .session import Session,config
    from .stream import MAX,request
else:
    sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
    from remote_dice.flow_host import WORK,state,remote
    from remote_dice.session import Session,config
    from remote_dice.stream import MAX,request

class Hub:
    def __init__(self,bundle,workers,idle,shared=False,deadline=3600):
        self.bundle=bundle;self.workers=workers;self.idle=idle;self.shared=shared;self.deadline=deadline;self.guard=threading.RLock()
        self.session=None;self.active=0;self.peak=0;self.last=time.monotonic();self.until=0.;self.stop=False;self.requests=0;self.jobs=0;self.misses=0
    def run(self,key,jobs,n,seed):
        if key not in {v['key'] for v in self.bundle['entries'].values()}:raise ValueError('unregistered kernel')
        with self.guard:
            if self.stop or time.monotonic()<self.until:raise ConnectionError('remote lease unavailable')
            if self.session is None or self.session.closed:
                if self.session:self.session.close();self.session=None
                try:self.session=Session(self.bundle,self.workers,deadline=self.deadline,shared=self.shared)
                except Exception:self.until=time.monotonic()+8;self.misses+=1;raise
            client=self.session;self.active+=1;self.peak=max(self.peak,self.active);self.requests+=1;self.jobs+=len(jobs)
        try:return client.submit(key,jobs,n,seed)
        finally:
            with self.guard:self.active-=1;self.last=time.monotonic()
    def tick(self):
        with self.guard:
            if self.session and not self.active and time.monotonic()-self.last>=self.idle:
                self.session.close();self.session=None
    def close(self):
        with self.guard:
            self.stop=True
            if self.session:self.session.close();self.session=None

class Server(socketserver.ThreadingTCPServer):
    allow_reuse_address=False
    daemon_threads=False
    request_queue_size=64
    def service_actions(self):self.hub.tick()

class Handler(socketserver.StreamRequestHandler):
    def handle(self):
        self.connection.settimeout(190);ident=''
        try:
            packet=self.rfile.readline(MAX)
            if not packet.endswith(b'\n') or len(packet)>=MAX:raise ValueError('invalid frame size')
            q=json.loads(packet)
            if not hmac.compare_digest(q.get('token',''),self.server.token):raise ValueError('local authentication failed')
            ident=q.get('request','');op=q.get('op');hub=self.server.hub
            if op=='stop':
                threading.Thread(target=self.server.shutdown,daemon=True).start();answer={'stopping':True}
            elif op=='status':answer={'active':hub.active,'requests':hub.requests,'jobs':hub.jobs,'misses':hub.misses,
                                       'remote':bool(hub.session and not hub.session.closed),'workers':hub.workers,'peakClients':hub.peak,'shared':hub.shared}
            elif op=='roll':
                if not isinstance(q.get('jobs'),list) or type(q.get('trials')) is not int or type(q.get('seed')) is not int:raise ValueError('invalid request')
                body=hub.run(q['kernel'],q['jobs'],q['trials'],q['seed']);answer={'raw':body,'sha256':hashlib.sha256(body.encode()).hexdigest()}
            else:raise ValueError('unknown operation')
            reply={'ok':True,'request':ident,**answer}
        except Exception as ex:reply={'ok':False,'request':ident,'error':type(ex).__name__+': '+str(ex)[:180]}
        try:self.wfile.write(json.dumps(reply,separators=(',',':')).encode()+b'\n')
        except (OSError,ValueError):pass

def serve(workers,idle,filename,shared=False):
    cfg=config();hub=Hub(cfg,workers,idle,shared)
    previous=WORK/filename
    if previous.exists():
        old=json.loads(previous.read_text('utf8'))
        try:request(old,{'op':'status','request':'existing'},3)
        except (OSError,ConnectionError,ValueError,KeyError):pass
        else:raise RuntimeError('a broker already owns this endpoint file')
    with Server(('127.0.0.1',0),Handler) as server:
        server.hub=hub;server.token=secrets.token_hex(32);port=server.server_address[1]
        state(filename,dict(port=port,token=server.token,pid=os.getpid(),tag=cfg['tag']))
        print(f'broker ready: {previous} (pid {os.getpid()}, maximum {workers} remote Node workers)',flush=True)
        try:server.serve_forever(poll_interval=.5)
        finally:
            server.server_close();hub.close()
            if previous.exists() and json.loads(previous.read_text('utf8')).get('token')==server.token:previous.unlink()
            state('last-broker.json',{'requests':hub.requests,'jobs':hub.jobs,'remoteUnavailable':hub.misses,'workers':workers,'peakClients':hub.peak})

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['serve','status','stop','quota']);p.add_argument('--workers',type=int,default=8);p.add_argument('--idle',type=int,default=30);p.add_argument('--state',default='broker.json');p.add_argument('--shared',action='store_true');args=p.parse_args()
    if Path(args.state).name!=args.state or not args.state.endswith('.json'):raise ValueError('state is one local filename')
    if args.action=='serve':serve(args.workers,args.idle,args.state,args.shared)
    elif args.action=='quota':
        record=WORK/'quota-before.json'
        if not record.exists():
            get="from pathlib import Path;p=Path.home()/'.cache/dnd5r-compute/cpu-quota.json';print(p.read_text('utf8') if p.exists() else 'null')"
            prior=json.loads(remote(['python3','-c',get]).stdout);state(record.name,{'previous':prior,'applied':args.workers})
        print(remote(['python3',config()['remote']+'/cpu_lease.py','configure',str(args.workers)]).stdout.decode().strip())
    else:
        d=json.loads((WORK/args.state).read_text('utf8'));print(request(d,{'op':args.action,'request':uuid.uuid4().hex},5))
