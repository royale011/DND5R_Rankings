"""Inject corrupt frames on localhost only and verify a complete original-seed rerun."""
import hashlib,json,socketserver,sys,threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from remote_dice.flow_host import WORK,HERE,state,sha
from remote_dice.stream import RemoteStream,checked,result_width
from remote_dice.session import config
from extension_damage_kernel import Stream
from library import write

def main():
    bundle=config();rawpath=bundle['versions']['official'];news=bundle['entries'][rawpath];expanded=bundle['entries'][bundle['versions']['expanded']]
    target=dict(count=1,ac=18,hp=87,saves=dict.fromkeys(('str','dex','con','int','wis','cha'),3))
    attack={'kind':'attack','dice':[[2,6,1]],'bonus':7,'flat':4}
    save={'kind':'save','dice':[[3,6,1]],'dc':16,'stat':'dex','half':True}
    job=lambda salt,turns:{'salt':salt,'turns':turns,'target':target,'report':True,'trajectory':True,'actorReport':True}
    jobs=[job(17,[[attack],[attack]]),job(5,[[save]]),job(41,[[],[]]),job(17,[[attack],[attack]]),job(18,[[dict(save,scc={'mask':1,'stock':[1]})]])]
    ref=Stream(rawpath);expected=ref(jobs,256,137);ref.close()
    assert [len(r) for r in expected]==[result_width(j,news) for j in jobs]==[12,6,6,12,9]
    ext=job(9,[[dict(save,extTargetTypeChance=None)]])
    assert result_width(ext,news)==6 and result_width(ext,expanded)==9
    class Test(socketserver.StreamRequestHandler):
        def handle(self):
            q=json.loads(self.rfile.readline());condition=self.server.mode
            if condition=='network':return
            raw=json.dumps(expected,separators=(',',':'));req=q['request']
            if condition=='partial batch':raw=json.dumps(expected[:-1])
            if condition=='partial inner row':raw=json.dumps([expected[0][:-1],*expected[1:]])
            if condition=='long exact row':raw=json.dumps([expected[0],expected[1]+[1],*expected[2:]])
            if condition=='infinite':raw=json.dumps([[float('inf'),*expected[0][1:]],*expected[1:]])
            if condition=='null':raw=json.dumps([[None,*expected[0][1:]],*expected[1:]])
            if condition=='bool':raw=json.dumps([[True,*expected[0][1:]],*expected[1:]])
            if condition=='unmatched id':req='unrelated'
            if condition=='invalid json':raw='{"values":'
            ans=dict(ok=True,request=req,raw=raw,sha256='bad' if condition=='bad digest' else sha(raw.encode()))
            if condition=='busy lock':ans=dict(ok=False,request=req,error='power-mode lock held')
            self.wfile.write(json.dumps(ans,separators=(',',':')).encode()+b'\n')
    responses=[]
    with socketserver.ThreadingTCPServer(('127.0.0.1',0),Test) as listener:
        endpoint=WORK/'fault-endpoint.json';state(endpoint.name,dict(token='isolated-test',port=listener.server_address[1],tag=bundle['tag']))
        thread=threading.Thread(target=listener.serve_forever,daemon=True);thread.start()
        try:
            for name in ('network','partial batch','partial inner row','long exact row','infinite','null','bool','unmatched id','invalid json','bad digest','busy lock','valid'):
                listener.mode=name;calls=[]
                def factory(path):
                    actual=Stream(path)
                    class Recorded:
                        def __call__(self,j,n,s):calls.append([len(j),n,s]);return actual(j,n,s)
                        def close(self):actual.close()
                    return Recorded()
                stream=RemoteStream(rawpath,factory,endpoint=endpoint,min_jobs=1,min_units=0)
                try:seen=stream(jobs,256,137);assert seen==expected
                finally:stream.close()
                assert calls==([] if name=='valid' else [[len(jobs),256,137]]),(name,calls)
                responses.append((name,stream.remote_calls,stream.local_calls,stream.fallbacks,sha(json.dumps(seen,separators=(',',':')).encode())))
        finally:
            listener.shutdown();thread.join();endpoint.unlink(missing_ok=True)
    write(HERE/'remote-dice-faults.csv',['注入情形','采用远端完整批','本机完整调用','触发回退','同种子有序全量结果SHA256'],responses)
    print(len(responses),'transport outcomes; four-/six-field exact, empty, multi-round and extension-only widths checked')
if __name__=='__main__':main()
