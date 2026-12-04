"""Linux-side, foreground SSH stdio server. It evaluates only installed numeric kernels."""
import argparse,concurrent.futures,fcntl,hashlib,json,math,os,queue,signal,subprocess,sys,threading,time
from pathlib import Path
from cpu_lease import acquire

BASE=Path(__file__).resolve().parent
LIMIT=40*1024*1024
WRITE=threading.Lock()
def emit(message):
    with WRITE:
        sys.stdout.buffer.write(json.dumps(message,ensure_ascii=False,separators=(',',':')).encode()+b'\n')
        sys.stdout.buffer.flush()

class Worker:
    def __init__(self,fds,programs,registry):
        self.fds=fds;self.programs=programs;self.registry=registry;self.nodes={}
    def run(self,kernel,jobs,n,seed):
        p=self.nodes.get(kernel)
        if not p or p.poll() is not None:
            # An unexpected lost parent terminates the child. The inherited flock
            # also protects the device until the last of this session's children exits.
            p=subprocess.Popen(['setpriv','--pdeathsig','TERM','node',str(BASE/self.programs[kernel]),'--stream'],
                stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.DEVNULL,pass_fds=tuple(self.fds))
            self.nodes[kernel]=p;self.registry.append(p)
        encoded=json.dumps(dict(jobs=jobs,trials=n,seed=seed),allow_nan=False,separators=(',',':')).encode()+b'\n'
        p.stdin.write(encoded);p.stdin.flush()
        raw=p.stdout.readline(LIMIT)
        if not raw or len(raw)>=LIMIT or not raw.startswith(b'{"values":[') or not raw.endswith(b']}\n'):
            p.terminate();raise ValueError('missing numeric output, excessive output or kernel error')
        # Keep the exact Javascript decimal spellings, including very small
        # exponents, even when this batch is split across multiple Node processes.
        return raw[len(b'{"values":['):-3].decode()

def main(threads,deadline,shared):
    manifest=json.loads((BASE/'manifest.json').read_text('utf8'))
    for name,expected in manifest['files'].items():
        if hashlib.sha256((BASE/name).read_bytes()).hexdigest()!=expected:raise ValueError('installed hash mismatch')
    if not 1<=threads<=32 or not 5<=deadline<=3600:raise ValueError('worker count or lifetime out of range')
    if subprocess.check_output(['node','--version']).decode().strip()!=manifest['node']:raise ValueError('different Node version')
    try:fds,threads=acquire(threads,shared)
    except (FileNotFoundError,BlockingIOError):emit({'busy':True,'reason':'power-mode lock or shared CPU quota unavailable'});return
    os.nice(8);registry=[];local=threading.local();closing=threading.Event()
    pool=concurrent.futures.ThreadPoolExecutor(threads)
    slots=threading.BoundedSemaphore(3*threads)
    def stop(*_):raise SystemExit
    signal.signal(signal.SIGHUP,stop);signal.signal(signal.SIGTERM,stop);signal.signal(signal.SIGINT,stop)
    signal.signal(signal.SIGALRM,stop);signal.alarm(deadline)
    def part(kernel,chunk,n,seed):
        if closing.is_set():raise RuntimeError('closed')
        if not hasattr(local,'worker'):local.worker=Worker(fds,manifest['kernels'],registry)
        return local.worker.run(kernel,chunk,n,seed)
    def answer(task,expected):
        pending,errors,raw,guard=expected
        def capture(ix,future):
            try:piece=future.result()
            except Exception as ex:piece=None;error=type(ex).__name__+': '+str(ex)[:200]
            else:error=None
            with guard:
                if error:errors.append(error)
                raw[ix]=piece
                if len(raw)!=pending:return
                if not closing.is_set():
                    try:
                        if errors:emit({'id':task,'error':errors[0]})
                        else:emit({'id':task,'raw':'['+','.join(raw[i] for i in range(pending))+']'})
                    except BrokenPipeError:closing.set()
                slots.release()
        return capture
    try:
        emit({'ready':True,'hostname':os.uname().nodename,'pid':os.getpid(),'threads':threads,'node':manifest['node'],'manifest':hashlib.sha256((BASE/'manifest.json').read_bytes()).hexdigest()})
        while not closing.is_set():
            line=sys.stdin.buffer.readline(LIMIT)
            if not line:break
            if len(line)>=LIMIT:raise ValueError('request too large')
            task=json.loads(line)
            if task.get('stop'):break
            tag=task.get('id');kernel=task.get('kernel');jobs=task.get('jobs');n=task.get('trials');seed=task.get('seed');width=task.get('width',threads)
            if kernel not in manifest['kernels'] or not isinstance(jobs,list) or not jobs or type(n) is not int or n<1 or type(seed) is not int:
                emit({'id':tag,'error':'invalid numeric request'});continue
            chunks=min(len(jobs),threads,max(1,int(width)))
            stride=math.ceil(len(jobs)/chunks);groups=[jobs[i:i+stride] for i in range(0,len(jobs),stride)]
            slots.acquire();callback=answer(tag,(len(groups),[],{},threading.Lock()))
            for ix,group in enumerate(groups):
                future=pool.submit(part,kernel,group,n,seed)
                future.add_done_callback(lambda f,j=ix,cb=callback:cb(j,f))
    finally:
        closing.set()
        for p in registry:
            if p.poll() is None:p.terminate()
        pool.shutdown(wait=True,cancel_futures=True)
        for p in registry:
            if p.poll() is None:p.kill()
            p.wait()
        for fd in fds:os.close(fd)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('threads',type=int);p.add_argument('deadline',type=int);p.add_argument('--shared',action='store_true');args=p.parse_args()
    main(args.threads,args.deadline,args.shared)
