"""Resume exactly one retained, identified heavy card after its previous producer releases the level."""
import argparse
import gzip
import json
from pathlib import Path
import time
from lease import idle_official_level
from production import settle


def resume(work,release,key,timeout):
    folder=work/"cards"/key
    card=json.loads(gzip.decompress((folder/"input.json.gz").read_bytes()))
    if card["hash"]!=key:raise ValueError("unexpected retained card")
    while not (folder/"commit.json").is_file():
        with idle_official_level(card["cls"],card["lv"]) as owned:
            if owned:
                print(settle(card,release,work,timeout,50000,False),flush=True)
                return
        time.sleep(20)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("release",type=Path)
    p.add_argument("key")
    p.add_argument("--timeout",type=int,default=2400)
    a=p.parse_args()
    resume(a.work,a.release,a.key,a.timeout)
