"""Verify that the causal runner imported exactly the frozen shared mechanics."""
import argparse
import hashlib
import json
from pathlib import Path
from barbs_results import WORK,HERE
from library import write


def run(core,reference,study):
    info=json.loads((WORK/(study+"-plan.json")).read_text("utf8"))
    home=WORK/"engines"/info["revision"];options=json.loads((home/"engine.json").read_text("utf8"))
    official=json.loads(reference.read_text("utf8"));rows=[]
    assert hashlib.sha256(json.dumps(official,sort_keys=True).encode()).hexdigest()[:18]==core.name
    for name,digest in sorted(options.items()):
        with (home/name).open("rb") as f:actual=hashlib.file_digest(f,"sha256").hexdigest()
        assert actual==digest
        if name=="published-coverage/barbs_runner.mjs":
            rows.append((name,"三态共用抽样入口",digest,""));continue
        with (core/name).open("rb") as f:source=hashlib.file_digest(f,"sha256").hexdigest()
        if official.get(name)!=source or digest!=source:raise ValueError(("试算与正式共用引擎不同",name))
        rows.append((name,"正式共同引擎",digest,source))
    write("barbs-engine-files.csv",["源文件","用途","三态SHA256","正式共同SHA256"],rows)
    print(core.name,info["revision"],len(rows)-1,"个共用文件逐位相同")


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--engine",type=Path,required=True);p.add_argument("--manifest",type=Path,required=True)
    p.add_argument("--study",default="official-confirmation");a=p.parse_args();run(a.engine,a.manifest,a.study)
