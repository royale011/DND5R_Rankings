"""Publish any newly completed same-revision numerical records in one pass."""
from official_damage_atomic import replace,writer_lock
import hashlib,json,os
from pathlib import Path
from tempfile import NamedTemporaryFile
from official_damage import CACHE
from official_damage_certify import collect,import_domain_receipts
from official_damage_export import publish
from official_damage_egw import directory as egw
from official_damage_sorrow import directory as sorrow
from official_damage_retention import directory as retained

def stamp(paths):
    h=hashlib.sha256()
    for p in sorted(set(paths)):
        if p.is_file():h.update(f"{p.name}/{p.parent.name}/{p.stat().st_size}/{p.stat().st_mtime_ns}\n".encode())
    return h.hexdigest()

def run():
    with writer_lock(CACHE/"official-refresh.lock"):
        return publish_change()

def publish_change():
    meta=json.loads((CACHE/"active-run.json").read_text("utf8"));folders={k:CACHE/v for k,v in meta["folders"].items()}
    alljobs=[p for c,d in folders.items() for p in d.glob(c+"-*-all.json")]
    special=[*sorrow().glob("*-filtered.json"),*egw("tags").glob("*-filtered.json")]
    raw=stamp([*alljobs,*special,*retained(meta).glob("*.json")])
    prefix=meta["rules"]+"-"+meta["dice"]
    import_domain_receipts(meta)
    signed=CACHE/("signed-"+prefix);views=CACHE/("personal-views-"+prefix)
    eligible=stamp([*signed.glob("*.json"),*views.glob("*-views.json")])
    receipt=CACHE/("last-preview-"+prefix+".json")
    previous=json.loads(receipt.read_text("utf8")) if receipt.exists() else {}
    if raw!=previous.get("raw"):publish(folders,partial=True)
    count=None
    if raw!=previous.get("raw") or eligible!=previous.get("eligible"):count=collect(meta)
    note=dict(raw=raw,eligible=eligible,full_class_levels=len(alljobs),signed_rows=count if count is not None else previous["signed_rows"])
    with NamedTemporaryFile(dir=CACHE,mode="w",encoding="utf8",delete=False) as fp:json.dump(note,fp);tmp=Path(fp.name)
    replace(tmp,receipt)
    return note["full_class_levels"],note["signed_rows"]
if __name__=="__main__":print(*run(),flush=True)

