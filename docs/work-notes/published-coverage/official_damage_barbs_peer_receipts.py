"""Import independently evaluated, SHA-checked open-Nova Bard snapshots into the same personal source."""
import json
import math
from pathlib import Path
from official_damage_barbs_inputs import ROOT,OUT,SCRATCH,key_digest,original,save
from official_damage_barbs_run import stamp,write
from official_damage_barbs_kernel import program
from official_damage_barbs_publish import load,sha
from dpr.resource_matrix.model import LANES
from dpr.resource_matrix.subclasses.adoption import probabilities

def merge():
    rules=stamp();dice=program()[1];root=ROOT/"tmp/published-coverage/barbs/nova-personal"/(rules[:16]+"-"+dice[:16])/"private-on"
    dest=SCRATCH/("personal-"+rules[:16]);dest.mkdir(exist_ok=True,parents=True)
    results=[];old=original()
    for path in sorted(root.glob("level-*.receipt.json")):
        r=json.loads(path.read_text("utf8"));lv=r["level"];f=Path(r["file"]).resolve()
        if not f.is_relative_to(root.resolve()) or (r["who"],r["rules"],r["dice"])!=("Bard",rules,dice) or sha(f)!=r["output"]:
            raise ValueError(("独立本职诗人资料签名不合",path))
        d=load(f);weights=probabilities("Bard",lv,None);seen={}
        for code,w,lane,b,n,k,h in d["parts"]:
            assert weights[code]==w and len(h)==64 and len(b)==len(n)==4
            if (code,lane) in seen:raise ValueError(("重复构筑",lv,code,lane))
            seen[code,lane]=b,n,h
        if set(seen)!={(o,l) for o,w in weights.items() if w for l in LANES}:raise ValueError(("不全的本职构筑",lv))
        for lane in LANES:
            prior=[math.fsum(w*seen[o,lane][0][i] for o,w in weights.items() if w) for i in range(4)]
            new=[math.fsum(w*seen[o,lane][1][i] for o,w in weights.items() if w) for i in range(4)]
            ref=old["Bard",lv,lane];truth=[float(ref[k]) for k in ("N可归因%","own可归因%","N有效%","own有效%")]
            if prior!=truth or new!=d["levels"][lane]["conditional"]:raise ValueError(("固定卡或正式母值不能复现",lv,lane))
        output=dest/(key_digest("Bard")[:18]+f"-{lv}.json.gz");compared=0
        if output.exists():
            local=load(output)
            prior={(o,l):(b,n,h) for o,w,l,b,n,k,h in local["parts"]}
            if seen!=prior:raise ValueError(("独立投影与中心工位不等",lv))
            compared=len(seen)*4
        else:write(output,d)
        results.append((lv,len(seen),compared,r["output"],rules,dice))
    save(OUT/"official-barbs-dpr-bard-peer.csv",("等级","实际构筑分项","重叠逐数一致","独立文件SHA256","个人规则","物理规则"),results)
    print("独立本职诗人",[(r[0],r[2]) for r in results],flush=True)
if __name__=="__main__":merge()
