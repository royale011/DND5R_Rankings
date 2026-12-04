"""Replay the remote team's already measured tickets on RTX plus the normal local fallback."""
import csv,gzip,hashlib,json,os,statistics,sys,time
from pathlib import Path

HERE=Path(__file__).resolve().parent;PUB=HERE.parent;sys.path.insert(0,str(PUB))
from local_dice import wrap
from local_dice.adapter import allowed
from local_dice.qualify import JS,serial
from remote_dice.flow_host import WORK
from official_damage_barbs_kernel import program
from official_damage_barbs_extension import combined
from official_damage_barbs_kernel_fast import selected


def main():
    with gzip.open(WORK/'recorded-batches.json.gz','rt',encoding='utf8') as f:cases=json.load(f)
    evidence=PUB/'remote_dice/remote-dice-recorded-benchmark.csv'
    with evidence.open(encoding='utf-8-sig',newline='') as f:prior={r['实票类型']:r for r in csv.DictReader(f)}
    output=[]
    for kind,origin in (('official',program),('expanded',combined)):
        script,physics=origin();root=JS(selected(script,physics));candidate=wrap(root,physics)
        try:
            for c in cases:
                if c['kernel']!=kind:continue
                name=c['case'];jobs=c['jobs'];n=c['trials'];seed=c['seed'];known=prior[name]
                expected=root(jobs,n,seed);wire=root.last_bytes;payload=wire[len(b'{"values":'):-1]
                if hashlib.sha256(payload).hexdigest()!=known['完整Node JSON SHA256'] or c['sourceFileSHA256']!=known['来源文件SHA256']:raise ValueError(('different recorded batch',name))
                before=candidate.gpu_jobs;v=candidate(jobs,n,seed);used=candidate.gpu_jobs-before
                if serial(v)!=serial(expected):raise ValueError(('coupled output changed',name))
                samples={'local':[],'mixed':[]}
                if used:
                    for tag in ('local','mixed','mixed','local','mixed','local','local','mixed'):
                        start=time.perf_counter();val=(root if tag=='local' else candidate)(jobs,n,seed);duration=time.perf_counter()-start
                        if serial(val)!=serial(expected):raise ValueError(name)
                        samples[tag].append(duration)
                output.append((name,kind,len(jobs),n,sum(allowed(j,n) for j in jobs),used,
                               statistics.median(samples['local']) if used else '',statistics.median(samples['mixed']) if used else '',
                               known['FLOW8线程含通信中位秒'],known['完整Node JSON SHA256'],known['来源文件SHA256']))
        finally:candidate.close()
    with (HERE/'remote-ticket-comparison.csv').open('w',encoding='utf-8-sig',newline='') as f:
        w=csv.writer(f,lineterminator='\n');w.writerow(('原远程实票','物理核','全批作业','样本','严格可接','实交RTX','本机Node交错秒','RTX加本机回退交错秒','同票原FLOW八线程含通信秒','完整Node JSON SHA256','相同夹具SHA256'));w.writerows(output)
    print('matched prior remote tickets',len(output),'routed',[(r[0],r[5],r[7],r[8]) for r in output if r[5]],flush=True)

if __name__=='__main__':main()
