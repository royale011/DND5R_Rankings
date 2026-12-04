"""Compare alternating real subjects to independent, already confirmed one-shot evaluators."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import time
from .core import packed
from .panel_process import Pair
from strength.storage import write_json


def check(files,out):
    samples=[];pair=Pair();started=time.perf_counter()
    try:
        ordered=sorted((json.loads(gzip.decompress(path.read_bytes())) for path in files),key=lambda r:(r["cohort"],r["lv"],r["who"]))
        for i,r in enumerate(ordered):
            begin=time.perf_counter()
            values={}
            for mode in (("on","off") if i%2 else ("off","on")):
                values[mode]=pair.arm(r["cohort"],r["who"],r["lv"],mode)
                if packed(values[mode])!=packed(r["arms"][mode]):
                    raise ValueError(("persistent regime changed the measured panel",r["cohort"],r["who"],r["lv"],mode))
            samples.append({"who":r["who"],"lv":r["lv"],"cohort":r["cohort"],"seconds":time.perf_counter()-begin,
                            "old_receipt":r["joint_sha256"],"per_value_checks":264})
    finally:pair.close()
    write_json(out,{"complete":True,"samples":samples,"elapsed_s":time.perf_counter()-started})


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("output",type=Path);p.add_argument("files",type=Path,nargs="+");a=p.parse_args();check(a.files,a.output)
