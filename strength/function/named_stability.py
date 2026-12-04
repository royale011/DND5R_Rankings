"""Confirm numeric equality separately from serialization order on the submitted named careers."""
import argparse
from contextlib import closing
import gzip
import json
from pathlib import Path
import sqlite3
from .core import sha
from strength.storage import write_json


def compare(previous,stage):
    target=stage/"function-builds.sqlite3";changed=[];resealed=[];n=0
    with closing(sqlite3.connect(previous.resolve().as_uri()+"?mode=ro",uri=True)) as a,closing(sqlite3.connect(target.resolve().as_uri()+"?mode=ro",uri=True)) as b:
        ar=a.execute("SELECT identity,variant,level,scene,controlled FROM build ORDER BY identity,variant,level")
        br=b.execute("SELECT identity,variant,level,scene,controlled FROM build ORDER BY identity,variant,level")
        for left,right in zip(ar,br,strict=True):
            if left[:3]!=right[:3]:raise ValueError("named character roster mismatch")
            n+=1
            if left[3:]==right[3:]:continue
            resealed.append(left[:3]);x,y=(json.loads(gzip.decompress(z)) for z in left[3:]);u,v=(json.loads(gzip.decompress(z)) for z in right[3:])
            if x["absolute"]!=u["absolute"] or any(y[k]!=v[k] for k in ("panel","ward","alarm","civil","joint")):changed.append(left[:3])
    write_json(stage/"function-builds-stability.json",{"complete":n==320 and not changed,"previous_sha256":sha(previous),"current_sha256":sha(target),
               "checked_character_levels":n,"resealed":resealed,"changed_numeric_endpoints":changed,
               "cause":"Mystic Arcanum ownership is an unordered map. Serializing its spell names in sorted order makes its receipt stable between Python interpreters."})
    if changed or n!=320:raise ValueError(("real named build change",changed))
    print(n,"complete absolute matrices",len(resealed),"re-serialized",len(changed),"numerical changes")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("previous",type=Path);p.add_argument("stage",type=Path);a=p.parse_args();compare(a.previous,a.stage)
