"""A single foreground SSH lease and ordered responses for multiple local callers."""
import atexit,concurrent.futures,json,os,shlex,subprocess,threading,time,uuid
try:from .flow_host import HOST,SSH,WORK
except ImportError:from flow_host import HOST,SSH,WORK

class Session:
    def __init__(self,config,threads=8,deadline=120,shared=False):
        self.config=config;self.threads=threads;self.closed=False;self.mutex=threading.Lock();self.pending={}
        self.serialize=threading.Lock();self.ready=concurrent.futures.Future();self.trace=[]
        command=shlex.join(['python3','-u',config['remote']+'/remote_service.py',str(threads),str(deadline),*(['--shared'] if shared else [])])
        self.proc=subprocess.Popen([*SSH,command],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        self.reader=threading.Thread(target=self._listen,daemon=True);self.reader.start()
        try:self.banner=self.ready.result(timeout=14)
        except BaseException:self.close();raise
        atexit.register(self.close)

    def fail(self,ex):
        with self.mutex:
            self.closed=True
            if not self.ready.done():self.ready.set_exception(ex)
            for f in self.pending.values():
                if not f.done():f.set_exception(ex)
            self.pending.clear()

    def _listen(self):
        try:
            while True:
                b=self.proc.stdout.readline()
                if not b:break
                r=json.loads(b)
                if not self.ready.done():
                    if not r.get('ready') or r.get('hostname')!='NERO-FLOW' or r.get('node')!=self.config['node'] or r.get('manifest')!=self.config['tag']:
                        raise RuntimeError(str(r.get('reason','unverified remote handshake')))
                    self.ready.set_result(r);continue
                with self.mutex:f=self.pending.pop(r['id'],None)
                if f is None:continue
                if 'error' in r:f.set_exception(RuntimeError(r['error']))
                else:f.set_result(r['raw'])
        except Exception as exc:self.fail(exc)
        finally:self.fail(ConnectionError('numeric SSH session ended'))

    def submit(self,key,jobs,trials,seed,width=None):
        if not jobs:return '[]'
        ident=uuid.uuid4().hex;f=concurrent.futures.Future()
        line=json.dumps({'id':ident,'kernel':key,'jobs':jobs,'trials':trials,'seed':seed,'width':width or self.threads},separators=(',',':'),ensure_ascii=False,allow_nan=False).encode()+b'\n'
        if len(line)>=38*1024*1024:raise ValueError('request exceeds the signed remote frame budget')
        with self.mutex:
            if self.closed:raise ConnectionError('numeric SSH session is closed')
            self.pending[ident]=f
        try:
            with self.serialize:self.proc.stdin.write(line);self.proc.stdin.flush()
            return f.result(timeout=180)
        except BaseException:
            with self.mutex:self.pending.pop(ident,None)
            raise

    def close(self):
        if not hasattr(self,'proc') or self.proc is None:return
        proc=self.proc
        with self.serialize:
            try:
                if proc.poll() is None:proc.stdin.write(b'{"stop":true}\n');proc.stdin.flush()
            except (BrokenPipeError,OSError,ValueError):pass
            try:proc.stdin.close()
            except (ValueError,OSError):pass
        try:proc.wait(timeout=3)
        except subprocess.TimeoutExpired:
            proc.terminate();proc.wait(timeout=5)
        self.reader.join(timeout=1);self.fail(ConnectionError('numeric lease closed'))
        self.proc=None
        try:atexit.unregister(self.close)
        except ValueError:pass

def config():return json.loads((WORK/'bundle.json').read_text('utf8'))
