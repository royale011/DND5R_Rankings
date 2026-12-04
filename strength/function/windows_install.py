"""Install already received, verified functional data after prior Windows readers close."""
import argparse
import json
import os
from pathlib import Path
import time
from .core import sha


def install(root,timeout):
    root=Path(root);pending=root/"function-current-verification.json.next"
    if not pending.is_file():return
    ledger=json.loads(pending.read_bytes())
    if not ledger["complete"]:raise ValueError("current functional confirmations not complete")
    expected=ledger["sha256"];name="function-current.sqlite3"
    updated=root/(name+".next")
    if updated.is_file() and sha(updated)!=expected:raise ValueError("physical source did not survive transfer")
    stop=time.monotonic()+timeout
    while True:
        for n in ("function.sqlite3",name):
            src=root/(n+".next")
            if src.exists():
                try:os.replace(src,root/n)
                except PermissionError:pass
        if not updated.exists() and not (root/"function.sqlite3.next").exists():
            if sha(root/name)!=expected:raise ValueError("another generation took the destination")
            if json.loads(pending.read_bytes())["sha256"]!=expected:raise ValueError("the pending generation changed")
            os.replace(pending,root/"function-current-verification.json");return
        if time.monotonic()>=stop:raise TimeoutError("the previous immutable readers are still using the published copies")
        time.sleep(50)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);p.add_argument("--timeout",type=int,default=43200)
    a=p.parse_args();install(a.root,a.timeout)
