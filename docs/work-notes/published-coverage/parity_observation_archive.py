"""Assemble and certify the common encounter outcomes independently of the later DPR publication."""
import hashlib,json
from library import HERE,TMP,read,write,write_bytes
from run_trial import digest
from parity_inputs import WORK
from parity_obligations import expected,label,source_manifest
from parity_source_fixtures import ensure_archives,SOURCES
from parity_encounter_overlays import join
from archive_results import main as export

GROUPS=("production","shelves","selective")
MODULES=("parity_observation_archive.py","parity_encounter_overlays.py","parity_obligations.py",
         "archive_results.py","barbs_named_results.py","barbs_results.py")
OUTPUTS=("parity-encounter-overlays.csv","parity-joined-results.csv.gz",
         *(prefix+n for prefix in ("","book-parent-") for n in (
             "measured-days.csv.gz","measured-fields.csv.gz","measured-damage.csv.gz","measured-controlled.jsonl.gz","measured-files.csv")))


def input_key(root,output):
    items=[HERE/n for n in MODULES]
    items.extend(HERE/n for n in ("barbs-published-resolved-run.json","barbs-published-run.json","barbs-selective-run.json"))
    items.extend(source_manifest(TMP/n) for n in SOURCES)
    items.append(output/"parity-archive-provenance.json")
    items.extend(root/g/"legacy"/f"level-{lv}.json.gz" for g in ("production","shelves") for lv in range(1,21))
    signature=hashlib.sha256()
    for f in items:signature.update(digest(f).encode()+b"\n")
    return signature.hexdigest()


def resolved_receipts(root):
    rows=[]
    for group in GROUPS:
        path=root/group/"batches"/label(root,group)
        for env,job,lv in sorted(expected(root,group)):
            f=path/env/job/f"level-{lv}.json.gz"
            proof=json.loads(f.with_name(f"level-{lv}.receipt.json").read_text("utf8"));h=digest(f)
            if proof["result"]!=h:raise ValueError(("joined outcome differs from signed result",group,env,job,lv))
            rows.append((group,env,job,lv,h))
    return rows


def assemble(root,output):
    from barbs_fixed_service import lock_cell
    with lock_cell(root/"locks/observation-assembly"):
        return assemble_locked(root,output)


def assemble_locked(root,output):
    output=output.resolve()
    ensure_archives(root,output)
    key=input_key(root,output)
    marker=output/"parity-observations-run.json"
    if marker.is_file():
        old=json.loads(marker.read_text("utf8"))
        if old.get("inputs")==key and set(old["outputs"])==set(OUTPUTS) and all(
                (output/n).is_file() and digest(output/n)==h for n,h in old["outputs"].items()):
            try:observed=resolved_receipts(root)
            except (FileNotFoundError,ValueError):observed=[]
            receipt=list(read(output/"parity-joined-results.csv.gz"))
            if observed and [tuple(str(v) for v in row) for row in observed]==[tuple(r.values()) for r in receipt]:
                print("Reused",len(observed),"verified joined encounter batches",flush=True)
                return old
    join(root,[source_manifest(TMP/n) for n in SOURCES],GROUPS,"published")
    for group in ("production","shelves"):export(root/group,label(root,group),group=="shelves",output)
    observed=resolved_receipts(root)
    write(output/"parity-joined-results.csv.gz",["人物组","环境","确认入口","等级","采用结果SHA256"],observed)
    if input_key(root,output)!=key:raise ValueError("encounter sources changed during measurement assembly")
    result={"inputs":key,"encounters":len(observed),"outputs":{n:digest(output/n) for n in OUTPUTS}}
    write_bytes(marker,json.dumps(result,sort_keys=True,indent=2).encode("utf8"))
    return result


if __name__=="__main__":print(assemble(WORK,WORK/"results"))
