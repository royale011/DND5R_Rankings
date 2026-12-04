"""Edition-qualified public scope. Numeric holdouts are marked separately."""
from contextlib import closing
from functools import lru_cache
import csv
import json
from pathlib import Path
from .store import connection,file_sha,parse_name

PRECHECKED=frozenset(("GuideDrakkenheim","ChroniclesOfEberron","MercerMaestro","MercerFundamentalChaos","ktwe"))

@lru_cache(maxsize=3)
def verified_scope(path,mtime,size,signature):
    got=file_sha(path)
    if signature!=got:raise ValueError(("publication eligibility has changed",path,signature,got))
    with path.open(encoding="utf-8-sig",newline="") as stream:
        rows=list(csv.DictReader(stream))
    values={r["identity"]:r["status"] for r in rows}
    if len(values)!=len(rows):raise ValueError("duplicate publication identity")
    return values

def scope(output,who):
    original,_=parse_name(who)
    if original in ("EldritchKnight","ValorTurret"):return "holdout"
    if original.endswith(" [已付款本职]"):return "comparison"
    folder=Path(output)
    path=folder/"public-scope.csv";ready=folder/"public-scope-ready.json"
    if ready.is_file() and path.is_file():
        proof=json.loads(ready.read_text("utf8"))
        def locate(d):
            if not isinstance(d,dict):return None
            for k,v in d.items():
                if k in ("sha256","scope_sha256","csv_sha256","public-scope.csv") and isinstance(v,str) and len(v)==64:return v
            return next((s for value in d.values() if (s:=locate(value))),None)
        claim=proof.get("authoritative",{}).get("scope") or locate(proof)
        if not claim:raise ValueError(("public scope ready marker has no CSV fingerprint",ready))
        st=path.stat()
        return verified_scope(path,st.st_mtime_ns,st.st_size,claim).get(original,"unresolved")
    file=folder/"resource-index.sqlite3"
    if not file.is_file():raise FileNotFoundError(file)
    with closing(connection(file)) as db:
        spec=db.execute("SELECT base_source,origin,scope_status FROM career WHERE identity=?",(original,)).fetchone()
    if spec is None:return "unresolved"
    if spec["scope_status"] not in ("ranked","holdout","main","included","eligible"):return spec["scope_status"]
    if spec["base_source"] in PRECHECKED or spec["origin"]=="旧中文档案对照":return "archive-only"
    return spec["scope_status"]


def included(output,who):
    return scope(output,who) in ("ranked","main","eligible","included","holdout","comparison")
