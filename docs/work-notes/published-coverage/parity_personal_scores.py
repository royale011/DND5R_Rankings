"""Publish the complete overall-score preview once both personal ledgers are independently signed."""
import argparse
import hashlib
import json
import subprocess
import sys
import time
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from library import HERE,read,write,write_bytes
from parity_inputs import WORK
from parity_obligations import label
from parity_score_inputs import expected_expansion_levels
from run_trial import digest
from dpr.resource_matrix.model import CASES,CN,LANES
from dpr.resource_matrix.subclasses.catalog import catalog


RUNS=("official-damage-personal-run.json","extension-damage-personal-run.json")
PREVIEW=WORK/"personal-score-preview"


def ready(folder):
    for name in RUNS:
        f=folder/name
        if not f.is_file() or json.loads(f.read_text("utf8")).get("complete") is not True:return False
    return True


def expected_official_levels():
    return {(k,lv,CN[l]) for k in set(CASES)|{s.key for s in catalog()} for lv in range(1,21) for l in LANES}


def numerical_key(values):
    from official_func_total_manifest import encoded
    h=hashlib.sha256()
    for k,pair in sorted(values.items()):
        row=[*k,*(encoded(v) for v in pair)]
        h.update(json.dumps(row,ensure_ascii=False,separators=(",",":")).encode("utf8")+b"\n")
    return h.hexdigest()


def ledger(path,expected,expanded):
    record=json.loads(path.read_text("utf8"))
    if record.get("complete") is not True or record["rows"]!=len(expected):raise ValueError(("incomplete personal publication",path))
    name=record["file"]
    if Path(name).name!=name:raise ValueError(("unexpected personal input filename",name))
    source=path.parent/name
    if digest(source)!=record["sha256"]:raise ValueError(("different confirmed personal source",source))
    values={}
    for r in read(source):
        identity=r["计算身份"] if expanded else r["身份"]
        lane=CN[r["lane"]];key=identity,int(r["等级"]),lane
        v=tuple(Decimal(r[n]) for n in ("N可归因%","own可归因%"))
        if key in values or not all(x.is_finite() and 0<=x<=100+Decimal("0.00000001") for x in v):
            raise ValueError(("invalid personal outcome",key,v))
        values[key]=v
    if set(values)!=expected:raise ValueError(("personal identity or level mismatch",path,len(set(values)^expected)))
    return values,source,record


def generate(source_dir,output):
    from parity_official_join import join as join_official
    from parity_class_duties import compare_personal
    from parity_release import validate_score_table
    from model_scores import run
    from published_rank_report import main as report
    source_dir=source_dir.resolve();output=output.resolve();output.mkdir(parents=True,exist_ok=True)
    if not ready(source_dir):raise ValueError("personal score inputs are still being measured")
    expected=(expected_official_levels(),expected_expansion_levels())
    if tuple(map(len,expected))!=(18360,14640):raise ValueError("a source publication changed its legal population")
    datasets=[];evidence={}
    source_copy=output/"inputs";source_copy.mkdir(exist_ok=True)
    for name,required,expanded in zip(RUNS,expected,(False,True),strict=True):
        meta=source_dir/name;data,path,receipt=ledger(meta,required,expanded)
        for original in (path,meta):write_bytes(source_copy/original.name,original.read_bytes())
        if digest(source_copy/path.name)!=receipt["sha256"]:raise ValueError(("source changed while archiving",path))
        datasets.append(data)
        evidence["扩展" if expanded else "官方与构筑"]={"manifest":meta.name,"sha256":digest(meta),"personal_values":numerical_key(data),
                                             "personal_file":path.name,"personal_file_sha256":receipt["sha256"],"cells":len(data)}
    observation=source_dir/"parity-observations-run.json"
    record=json.loads(observation.read_text("utf8"))
    if record.get("encounters")!=1256:raise ValueError("the resolved campaign tests are incomplete")
    for n in ("official-parity-probe-cells.csv.gz","official-parity-control-deltas.csv"):
        write_bytes(output/n,(source_dir/n).read_bytes())
    join_official(output)
    run(SimpleNamespace(input=WORK/"production",label=label(WORK,"production"),output=output,
                        levels=list(range(1,21)),prior=False,partial=False,expanded_only=False,
                        signed_personal=tuple(datasets),current_peers=True,official_functional=output/"official-functional.csv",
                        regional_bridge=source_dir/"setting-damage-seat-bridge.csv.gz",
                        regional_deltas=source_dir/"setting-damage-weighted-deltas.csv"))
    report("",output,totals_only=True)
    values,canonical=validate_score_table(output)
    class_terms=compare_personal(source_dir,output,datasets)
    for name,raw in zip(("官方","扩展"),datasets,strict=True):
        copies={(r["身份"],int(r["等级"]),r["分项"]):(Decimal(r["N可归因%"]),Decimal(r["own可归因%"]))
                for r in read(output/"damage-levels.csv.gz")}
        required={k for k in raw if (k[0],1+sum(k[1]>=v for v in (5,11,17))) in values}
        if not required<=copies.keys() or any(copies[k]!=raw[k] for k in required):
            raise ValueError(("unrounded personal inputs were not preserved",name))
    result={"personal_sources":evidence,"encounters":digest(observation),"canonical_tiers":len(canonical),"all_book_tiers":len(values),
            "official_functional":digest(output/"official-functional.csv"),"scores":digest(output/"scores.csv"),
            "report":digest(output/"ranks.md"),"class_comparisons":digest(output/"class-comparisons.md"),
            "verified_named_party_subtotals":class_terms,"scale":digest(HERE.parent/"tier-adventure-days/field-trial/conversion.csv")}
    write_bytes(output/"personal-score-run.json",(json.dumps(result,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode("utf8"))
    print(len(canonical),"confirmed central tiers;",len(values),"including related-book careers;",output/"ranks.md",flush=True)
    return result


def reconcile(full,extension_levels,preview=PREVIEW):
    stamp=preview/"personal-score-run.json"
    if not stamp.exists():return None
    previous=json.loads(stamp.read_text("utf8"))
    if digest(preview/"scores.csv")!=previous["scores"]:raise ValueError("personal-score preview has changed")
    def amounts(path,expanded):
        key="计算身份" if expanded else "身份"
        return {(r[key],int(r["等级"]),CN[r["lane"]]):tuple(Decimal(r[n]) for n in ("N可归因%","own可归因%")) for r in read(path)}
    same={}
    for category,path,expanded in (("官方与构筑",full/"dpr-levels.csv.gz",False),("扩展",extension_levels,True)):
        current=amounts(path,expanded)
        before=previous["personal_sources"][category]
        same[category]=numerical_key(current)==before["personal_values"]
    def table(path):return {(r["身份"],int(r["Tier"])):r for r in read(path/"scores.csv")}
    old,new=table(preview),table(full)
    if old.keys()!=new.keys():raise ValueError("the two overall-score reports have different identities")
    fields=("综合定档分","综合档","主版本","标准分","标准档","设定加权分","设定加权档","资格上限")
    changes=[(k,t,*(old[k,t][n] for n in fields[:3]),*(new[k,t][n] for n in fields[:3]))
             for k,t in sorted(new) if any(old[k,t][n]!=new[k,t][n] for n in fields)]
    joint=previous["encounters"]==digest(full/"parity-observations-run.json") and previous["official_functional"]==digest(full/"official-functional.csv")
    if all(same.values()) and joint and changes:raise ValueError(("identical functional and personal sources produced different scores",changes[:3]))
    if changes:
        write(full/"parity-personal-score-superseded.csv",["身份","Tier","先行分","先行档","先行环境","完整分","完整档","完整环境"],changes)
    check={"personal_values_equal":same,"functional_sources_equal":joint,"tier_rows_checked":len(new),
           "changed_score_or_grade":len(changes),"preview_manifest":digest(stamp),"full_scores":digest(full/"scores.csv")}
    write_bytes(full/"parity-personal-score-verification.json",json.dumps(check,ensure_ascii=False,indent=2).encode("utf8"))
    return check


def preserve(preview,publication):
    from parity_release import validate_score_table
    preview=preview.resolve();publication=publication.resolve()
    proof=json.loads((preview/"personal-score-run.json").read_text("utf8"))
    for n,h in (("ranks.md",proof["report"]),("scores.csv",proof["scores"]),("class-comparisons.md",proof["class_comparisons"])):
        if digest(preview/n)!=h:raise ValueError(("score preview changed after certification",n))
    files=["scores.csv","components.csv.gz","score-level-net.csv.gz","career-environments.csv","repeatability.csv",
           "damage-levels.csv.gz","functional-levels.csv.gz","official-functional.csv","class-comparisons.md","ranks.md"]
    for source in proof["personal_sources"].values():
        for field,checksum in (("manifest","sha256"),("personal_file","personal_file_sha256")):
            n=Path(source[field]).name;name="inputs/"+n
            if digest(preview/name)!=source[checksum]:raise ValueError(("personal score evidence differs",name))
            source[field]=name
            files.append(name)
    publication.mkdir(parents=True,exist_ok=True)
    for n in files:
        src=preview/n;dest=publication/n;dest.parent.mkdir(parents=True,exist_ok=True)
        if not dest.is_file() or digest(src)!=digest(dest):write_bytes(dest,src.read_bytes())
    values,canonical=validate_score_table(publication)
    if (len(values),len(canonical))!=(proof["all_book_tiers"],proof["canonical_tiers"]):raise ValueError("installed preview is incomplete")
    proof["files"]={n:digest(publication/n) for n in sorted(files)}
    write_bytes(publication/"personal-score-run.json",(json.dumps(proof,sort_keys=True,ensure_ascii=False,indent=2)+"\n").encode("utf8"))
    return publication/"ranks.md"


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__);p.add_argument("--source",type=Path,default=WORK/"results")
    p.add_argument("--output",type=Path,default=PREVIEW);p.add_argument("--wait",action="store_true")
    p.add_argument("--publish-existing",action="store_true")
    a=p.parse_args()
    if a.publish_existing:print(preserve(a.output,HERE/"overall-score-preview"))
    elif a.wait:
        while not ready(a.source) or not (a.source/"parity-observations-run.json").is_file():time.sleep(60)
        subprocess.run([sys.executable,"-X","utf8",str(Path(__file__).resolve()),"--source",str(a.source),"--output",str(a.output)],check=True)
    else:generate(a.source,a.output)
