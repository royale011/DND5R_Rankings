"""Replay the same signed jobs via an explicitly chosen CPU executable or local OpenCL device."""
import argparse
import csv
import gzip
import hashlib
import json
from pathlib import Path
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

HERE=Path(__file__).resolve().parent;sys.path.insert(0,str(HERE.parent))
from local_dice.plan import emit,results
from local_dice.gpu import Session


def main():
    p=argparse.ArgumentParser();device=p.add_mutually_exclusive_group(required=True);device.add_argument('--cpu',type=Path);device.add_argument('--gpu');a=p.parse_args()
    with gzip.open(HERE/'fixtures.json.gz','rt',encoding='utf8') as fp:fixtures=json.load(fp)['reference']
    gpu=Session(a.gpu) if a.gpu else None
    def serialized(v):return json.dumps(v,separators=(',',':'),allow_nan=False).encode()
    out=csv.writer(sys.stdout,lineterminator='\n');out.writerow(('case','jobs','trials','median_pack_seconds','median_backend_seconds','median_finish_seconds','full_JSON_SHA256'))
    try:
        with TemporaryDirectory(prefix='dpr-native-reference-') as scratch:
            raw=Path(scratch)/'plan.bin';done=Path(scratch)/'out.bin'
            for name,record in fixtures.items():
                jobs=record['jobs'];n=record['trials'];seed=record['seed'];packing=[];rolling=[];finishing=[];reference=serialized(record['values'])
                for _ in range(4):
                    start=time.perf_counter();plan=emit(jobs,n,seed);packing.append(time.perf_counter()-start)
                    if gpu:
                        tic=time.perf_counter();stats=gpu.execute(plan);rolling.append(time.perf_counter()-tic)
                    else:
                        raw.write_bytes(plan);timed=json.loads(subprocess.check_output([str(a.cpu.resolve()),str(raw),str(done),'1']));stats=done.read_bytes();rolling.append(timed['native_seconds'][0])
                    tic=time.perf_counter();actual=results(stats,jobs,n);finishing.append(time.perf_counter()-tic)
                    if serialized(actual)!=reference:raise ValueError(('different full JSON',name))
                out.writerow((name,len(jobs),n,*(statistics.median(x[1:]) for x in (packing,rolling,finishing)),hashlib.sha256(reference).hexdigest()))
    finally:
        if gpu:gpu.close()


if __name__=='__main__':main()
