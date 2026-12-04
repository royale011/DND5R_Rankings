"""Make the exact day/field/usage readback independent of temporary batch folders."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_STORED
from library import HERE,write_bytes
from barbs_results import WORK


def run(study,tag):
    spec=json.loads((WORK/(study+"-plan.json")).read_text("utf8"))
    completed=json.loads((WORK/(study+"-complete.json")).read_text("utf8"))
    assert completed["count"]==len(spec["jobs"]) and completed["revision"]==spec["revision"]
    def add(z,name,data):
        entry=ZipInfo(name,date_time=(1980,1,1,0,0,0));entry.compress_type=ZIP_STORED
        z.writestr(entry,data)
    fd,tmp=tempfile.mkstemp(dir=HERE,prefix=".barbs-replay-");os.close(fd);archive=Path(tmp)
    try:
        with ZipFile(archive,"w",allowZip64=True) as z:
            add(z,"plan.json",json.dumps(spec,ensure_ascii=False,separators=(",",":")).encode())
            for g,region,lv,n in spec["jobs"]:
                key=f"{g}/{region}/{lv}/";raw=WORK/"batches"/spec["revision"]/g/region/f"level-{lv}-0-{n}.json.gz"
                receipt=json.loads(raw.with_suffix(".receipt.json").read_text("utf8"))
                data=raw.read_bytes();assert receipt["output"]==hashlib.sha256(data).hexdigest()
                add(z,key+"observed.json.gz",data)
                sub=Path(g)/region/f"level-{lv}.json.gz";old=(WORK/"policies"/sub).read_bytes()
                add(z,key+"archive.json.gz",old)
                if spec.get("anchor")=="on":anch=(WORK/"policies-on"/sub).read_bytes();add(z,key+"anchor.json.gz",anch)
                else:anch=old
                assert receipt["inputs"]["policies"]==hashlib.sha256(anch).hexdigest()
                add(z,key+"receipt.json",json.dumps(receipt,separators=(",",":")).encode())
        final=HERE/f"barbs-{tag}-replay.zip"
        # Payloads and dated ZIP headers are deterministic.
        for i in range(6):
            try:os.replace(archive,final);break
            except PermissionError:
                if i==5:raise
                import time;time.sleep(.06*2**i)
        with final.open("rb") as f:code=hashlib.file_digest(f,"sha256").hexdigest()
        result={"study":study,"engine":spec["revision"],"jobs":len(spec["jobs"]),
                "anchor":spec.get("anchor","legacy"),"archive":final.name,"sha256":code}
        if spec.get("sourceEngine"):result["sourceEngine"]=spec["sourceEngine"]
        if tag=="published":
            extra=HERE/"barbs-ambuscade-run.json"
            if not extra.is_file():raise ValueError("出版总表须先收齐2015游侠的具名开场补片")
            result["overlays"]={extra.name:hashlib.sha256(extra.read_bytes()).hexdigest()}
        if tag=="published":
            selective=HERE/"barbs-selective-run.json";result["overlays"][selective.name]=hashlib.sha256(selective.read_bytes()).hexdigest()
        if tag in ("official","published"):
            resolved=HERE/f"barbs-{tag}-resolved-run.json"
            result.setdefault("overlays",{})[resolved.name]=hashlib.sha256(resolved.read_bytes()).hexdigest()
        write_bytes(HERE/f"barbs-{tag}-run.json",json.dumps(result,indent=2).encode())
    finally:archive.unlink(missing_ok=True)
    print(final.name,len(spec["jobs"]),code)


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--study",required=True);p.add_argument("--tag",required=True)
    a=p.parse_args();run(a.study,a.tag)
