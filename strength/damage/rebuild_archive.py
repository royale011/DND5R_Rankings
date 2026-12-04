"""Selective immutable evidence transport, including the complete ordered alternative menu."""
from contextlib import closing
from functools import lru_cache
from pathlib import Path
import csv
import gzip
import json
import sqlite3

from .store import ROOT,connection,digest,file_sha,unpack


@lru_cache(maxsize=1)
def closure():
    """Physical roll, option expansion and joint choice rules, independently of storage/CLI code."""
    from .rebuild_code import programs
    names=programs()["physical_guard_files"]
    return digest([(n,digest((ROOT/n).read_bytes().replace(b"\r\n",b"\n"))) for n in names])


def _comparison(archive,who,shelf,lv,lane,label,original,raw):
    from .graph import menu_details,catalog_files
    from .recipes import read
    site=(who,shelf,lv,label,lane)
    if "raw_key" in original:
        cls=who.split("/")[0] if not who.startswith("base:") else who.split("/")[0].split(":",1)[1]
        if who.startswith("Fighter/Eldritch Knight/"):cls="EldritchKnight"
        try:g=read([archive],cls,original["raw_key"],include_sequences=False,site=site)
        except KeyError:return None
        if len(g["fixed_characters"])!=1:return None
        return {"family":"recipe","roles":g["roles"],"character":g["fixed_characters"][0]["character_choices"],
                "target":g["target"],"scopes":g["availability"],"compiler":g["physics"],"origin_key":original["raw_key"]}
    if "bannerOpportunity" in raw:return None  # Each alternate flag loadout requires its own hold/stock/hand proof.
    if "menu" not in original or "result" not in original:return None
    from .graph import locate
    menu=original["menu"];p=locate([archive],menu,original["result"],site=site)
    with closing(connection(p)) as db:
        r=db.execute("SELECT * FROM menu WHERE key=?",(menu,)).fetchone()
        q=db.execute("""SELECT a.choice,a.derived,a.resources FROM actor_card a JOIN menu_use u ON u.card=a.key
             WHERE a.identity=? AND a.shelf=? AND a.level=? AND a.profile=? AND u.lane=? AND u.menu=?""",(*site,menu)).fetchone()
        if q is None:return None
        cand=[[canonical,[v[0] for v in db.execute("SELECT candidate FROM menu_candidate WHERE menu=? AND role=? ORDER BY ordinal",(menu,role))]]
              for role,canonical in (("native","native"),("area-price-source","same-action-price"))]
        # menu.role names are part of a receipt; never silently interpret a new role.
        if sum(len(row[1]) for row in cand)!=db.execute("SELECT count(*) FROM menu_candidate WHERE menu=?",(menu,)).fetchone()[0]:return None
        return {"family":"graph","roles":cand,"character":dict(zip(("choices","derived","resources"),map(unpack,q))),
                "target":unpack(r["target"]),"scopes_sha":r["policy"],
                "compiler":original.get("physics"),"origin_key":menu}


def pack(archive,export_dir,cases,*,release=None):
    """Export ONLY specified original fixed receipts. Does not write or alter the published archive."""
    from .query import NeedsReplay
    from .reference import physical_edition
    from .rebuild import write
    archive=Path(archive).resolve();out=Path(export_dir).resolve()
    if out==archive or out.is_relative_to(archive):raise ValueError("write a separate transport directory")
    out.mkdir(parents=True,exist_ok=True);rows=[];unavailable=[]
    with closing(connection(archive/"damage.sqlite3")) as db:
        ed=physical_edition(db)
        if not ed:raise ValueError("need the final, not a pending, physical edition")
        for who,shelf,lv,lane in cases:
            result=list(db.execute("""SELECT f.*,v.body,v.sha256 FROM identity i JOIN current_fixed f ON f.who=i.id
               JOIN current_value v ON v.measurement=f.measurement WHERE i.identity=? AND i.shelf=? AND f.level=? AND f.lane=? AND f.edition=?
               ORDER BY f.profile""",(who,shelf,lv,lane,ed)))
            old=db.execute("""SELECT q.* FROM identity i JOIN cell c ON i.id=c.who JOIN current_cell q ON q.cell=c.id
               WHERE i.identity=? AND i.shelf=? AND c.level=? AND c.lane=? AND q.edition=?""",(who,shelf,lv,lane,ed)).fetchone()
            if not old or digest([(z["profile"],z["weight"],z["measurement"],z["receipt"]) for z in result])!=old["proof"]:
                raise ValueError(("incomplete or different signed coordinate",who,shelf,lv,lane))
            for z in result:
                raw=unpack(z["body"]);original=unpack(z["provenance"])
                if digest(z["body"])!=z["sha256"] or digest(original)!=z["receipt"]:raise ValueError("corrupt immutable source")
                try:comparison=_comparison(archive,who,shelf,lv,lane,z["profile"],original,raw)
                except NeedsReplay:comparison=None
                if comparison is None:
                    unavailable.append([who,shelf,lv,lane,z["profile"]]);continue
                rows.append({"site":[who,shelf,lv,lane,z["profile"]],"comparison":comparison,"full_physical":raw,
                             "original":original,"measurement":z["measurement"],"receipt":z["receipt"],
                             "raw_payload_sha":digest(raw),"source_cell_proof":old["proof"]})
    data=gzip.compress(json.dumps(rows,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode(),compresslevel=5,mtime=0)
    from strength.storage import atomic_bytes
    name="damage-preserved-candidates.json.gz";atomic_bytes(out/name,data)
    if release is None:
        guard=json.loads(Path(__file__).with_name("rebuild-release-guard.json").read_bytes())
        release=guard["release"] if guard["edition"]==ed else None
    record={"edition":ed,"parent_release":release,"rows":len(rows),"unavailable":unavailable,"file":name,"sha256":digest(data)}
    write(out/"damage-preserved-inputs.json",record)
    return record


@lru_cache(maxsize=4)
def archive_batch(folder,stamp):
    folder=Path(folder);r=json.loads((folder/"damage-preserved-inputs.json").read_bytes());data=(folder/r["file"]).read_bytes()
    if digest(data)!=r["sha256"]:raise ValueError("archived input transport no longer matches its manifest")
    records=json.loads(gzip.decompress(data));by={tuple(x["site"]):x for x in records}
    if len(by)!=len(records) or len(by)!=r["rows"]:raise ValueError("nonunique transported physical receipts")
    return r,by


def inherited(prior,who,shelf,card,lane,target,compiler,*,changed=False):
    """An unsupported formula, newly funded spell or changed target is an explicit cold miss."""
    if changed or not prior:return None
    guard=json.loads(Path(__file__).with_name("rebuild-release-guard.json").read_bytes())
    if guard["physical_solver_sha256"]!=closure():return None
    path=Path(prior)/"damage-preserved-inputs.json";site=(who,shelf,card.lv,lane,card.label)
    if path.is_file():
        r,all_rows=archive_batch(str(path.parent),path.stat().st_mtime_ns);found=all_rows.get(site)
    elif (Path(prior)/"damage.sqlite3").is_file():
        from .reference import physical_edition
        from .query import NeedsReplay
        with closing(connection(Path(prior)/"damage.sqlite3")) as donor:
            ed=physical_edition(donor)
            if ed!=guard["edition"]:return None
            z=donor.execute("""SELECT f.provenance,f.receipt,f.measurement,v.body,v.sha256,q.proof cellproof FROM identity i
                JOIN current_fixed f ON f.who=i.id JOIN current_value v ON v.measurement=f.measurement
                JOIN cell c ON c.who=i.id AND c.level=f.level AND c.lane=f.lane
                JOIN current_cell q ON q.cell=c.id AND q.edition=f.edition
                WHERE i.identity=? AND i.shelf=? AND f.level=? AND f.lane=? AND f.profile=? AND f.edition=?""",(*site,ed)).fetchone()
        if not z:return None
        raw=unpack(z["body"]);proof=unpack(z["provenance"])
        if digest(z["body"])!=z["sha256"] or digest(proof)!=z["receipt"]:raise ValueError("corrupt immutable baseline")
        try:c=_comparison(Path(prior),*site,proof,raw)
        except NeedsReplay:return None
        if c is None:return None
        r={"edition":ed,"parent_release":guard["release"]}
        found={"comparison":c,"full_physical":raw,"raw_payload_sha":digest(raw),"original":proof,
               "receipt":z["receipt"],"measurement":z["measurement"],"source_cell_proof":z["cellproof"]}
    else:return None
    if r["edition"]!=guard["edition"]:return None
    if found is None:return None
    v=found["comparison"]
    from .recipes import card_fields,saved_route
    from .graph_write_batch import keys
    c=card_fields(card);prices=card.ports[lane.replace("aoe","burst")] if lane.endswith("aoe") else []
    role_inputs=(("native",card.ports[lane]),("same-action-price",prices))
    if compiler!=v["compiler"] or digest(target)!=digest(v["target"]):return None
    if v["family"]=="recipe":
        roles=[[role,[digest(saved_route(a)) for a in routes]] for role,routes in role_inputs]
        if digest(c)!=digest(v["character"]) or digest(c["funded_availability"])!=digest(v["scopes"]):return None
    elif v["family"]=="graph":
        roles=[[role,[a[0] for a in keys(routes)]] for role,routes in role_inputs]
        if digest(dict(choices=card.choices,derived=card.values,resources=card.resources))!=digest(v["character"]) or digest(c["funded_availability"])!=v["scopes_sha"]:return None
    else:return None
    if digest(roles)!=digest(v["roles"]):return None
    raw=found["full_physical"]
    if digest(raw)!=found["raw_payload_sha"] or digest(found["original"])!=found["receipt"]:raise ValueError("changed archived phenotype or provenance")
    original=found["original"]
    return raw,{**original,"archive_result":original.get("result",found["measurement"]),"physics":compiler,
                "archive_release":r["parent_release"],"immutable_cell_proof":found["source_cell_proof"],"original_fixed_receipt":found["receipt"],
                "compared":"all ordered candidate and same-action prices; target; purchased character; jointly funded scopes; solver and physics"}
