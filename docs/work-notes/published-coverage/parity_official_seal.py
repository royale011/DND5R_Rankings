"""Seal updated functional outcomes with untouched or explicitly re-certified official raw damage."""
import argparse
import hashlib
import json
from pathlib import Path
from statistics import mean
from library import HERE,TMP,ROOT,read,write,write_bytes
from model_scores import source_dpr,FIELD
from official_func_summary import damage_weights
from calibrate import project
from official_func_total_manifest import COLUMNS,TOTAL,PERSONAL,EVIDENCE,MANIFEST,sha
from official_func_damage_inputs import staged


def seal(folder):
    folder=folder.resolve()
    functional=list(read(folder/"official-functional.csv"))
    physical=source_dpr(release=folder)
    prev={(r["身份"],int(r["Tier"])):r for r in read(HERE/TOTAL)}
    scale={int(r["Tier"]):tuple(float(r[c]) for c in ("净增中心pp","档序中心","每pp斜率")) for r in read(FIELD/"conversion.csv")}
    predecessor=TMP/"parity/previous"/MANIFEST
    current=json.loads((predecessor if predecessor.is_file() else HERE/MANIFEST).read_text("utf8"))
    tags=current["rules"],current["dice"]
    incoming=staged(folder,raw_percentages=True)
    if incoming is not None:
        exact,source=incoming
        tags=source["rules"],source["dice"]
        original=list(read(HERE/PERSONAL))
        rows=[]
        for old in original:
            key=old["身份"],int(old["等级"]),old["分项"]
            n,own=exact[key]
            rec={**old,"N可归因%":format(n,"f"),"own可归因%":format(own,"f"),
                 "规则指纹":tags[0],"投骰指纹":tags[1]}
            rows.append(tuple(rec[n] for n in original[0]))
        if len(rows)!=18120:raise ValueError("missing complete official personal ledger")
        write(folder/PERSONAL,list(original[0]),rows)
    rows=[]
    for r in functional:
        k,t=r["身份"],int(r["Tier"]);m,b=damage_weights(k,t,physical)
        seats=(float(r["九成混合净增pp"])+m,float(r["九成诗人净增pp"])+b)
        net=mean(seats);cap=r["资格上限"];_,score,grade=project(net,scale[t],cap)
        origin=prev[k,t]
        rows.append((k,r["本职"],t,*seats,net,m,b,cap,score,grade,origin["原分"],origin["原档位"],r["高档见证"]))
    if len(rows)!=604 or {(r[0],r[2]) for r in rows}!=set(prev):raise ValueError("official identity/level mismatch")
    write(folder/TOTAL,COLUMNS,sorted(rows,key=lambda r:(r[0],r[2])))
    if incoming is None and (folder/PERSONAL).exists() and sha(folder/PERSONAL)!=sha(HERE/PERSONAL):
        raise ValueError("a different official physical ledger requires the corresponding DPR publication")
    deps={**{(HERE/n).relative_to(ROOT).as_posix():sha(folder/n if (folder/n).exists() else HERE/n) for n in (TOTAL,PERSONAL,EVIDENCE)},
          **{p.relative_to(ROOT).as_posix():sha(p) for p in (FIELD/"conversion.csv",FIELD/"scores.csv")}}
    mark=(folder/"official-parity-functional-id.txt").read_text("ascii").strip()
    identity=hashlib.sha256(json.dumps((tags,mark,deps),sort_keys=True,separators=(",",":")).encode()).hexdigest()
    result={**current,"rules":tags[0],"dice":tags[1],"identity":identity,"parent_identity":current["identity"],"functional_snapshot":mark,"sha256":deps,
            "initial_source_files":{n:sha(folder/n) for n in ("official-functional.csv","official-gates.csv.gz","official-gate-inputs.csv.gz")}}
    write_bytes(folder/MANIFEST,(json.dumps(result,ensure_ascii=False,indent=2)+"\n").encode("utf8"))
    return identity


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--destination",type=Path,default=TMP/"parity/results")
    print(seal(p.parse_args().destination))
