"""Validate staged physical and policy evidence, then commit append-only rows under the original cohort lock."""
import argparse
import gzip
import hashlib
import json
from pathlib import Path
import sqlite3
import zlib

from broker import canon,card_sha,digest,readonly
from capsule import prepare
from lease import idle_official_level
from official_damage_barbs_inputs import SCRATCH
from official_dpr_party_policies import insert,path_for

DECISIONS = "(h TEXT PRIMARY KEY,lost INTEGER NOT NULL,evidence TEXT NOT NULL,after BLOB) WITHOUT ROWID"
RETAINED = "(h TEXT PRIMARY KEY,witness BLOB NOT NULL) WITHOUT ROWID"


def policy_rows(h,payload):
    with sqlite3.connect(":memory:") as check:
        check.execute("CREATE TABLE decisions "+DECISIONS)
        check.execute("CREATE TABLE retained "+RETAINED)
        insert(check,h,payload["retained"],payload["value"],payload["amended"])
        return (check.execute("SELECT lost,evidence,after FROM decisions WHERE h=?",(h,)).fetchone(),
                check.execute("SELECT witness FROM retained WHERE h=?",(h,)).fetchone())


def checked_rolls(path):
    if not path.is_file():
        return []
    with readonly(path) as db:
        rows = db.execute("SELECT p.h,n,seed,job,value_sha,v FROM proofs p JOIN dice d ON d.h=p.h")
        checked = []
        for h,n,seed,body,vh,v in rows:
            # The voucher stores the exact preimage, including the original
            # sorted physical JSON bytes. Hash those bytes without reformatting.
            physical = hashlib.blake2b(f"{n}/{seed}/".encode()+zlib.decompress(body),digest_size=16).digest()
            if physical!=h or digest(v.encode())!=vh:
                raise ValueError("paid physical evidence changed")
            checked.append((h,v))
        return checked


def validated_controls(work,release,physics,rules,policy):
    freeze=work/"qualifications.json"
    if not freeze.is_file():return []
    doc=json.loads(freeze.read_bytes())
    if (doc["release"],doc["dice"],doc["rules"],doc["policy"])!=(release,physics,rules,policy):
        return []
    result=[]
    for h in doc["cards"]:
        folder=work/"cards"/h
        if not (folder/"receipt.json").is_file():
            folder=work/"qualification-sources"/h
        meta=json.loads((folder/"receipt.json").read_bytes())
        if (not (folder/"commit.json").is_file() or meta.get("absolute_equal") is not True
                or meta["remote"]["queried"]<doc.get("minimum_queries",10000) or meta["remote"]["answer"]!=meta["reference"]["sha256"]
                or meta["key"]["hash"]!=h or meta["release"]!=release):
            raise ValueError("heavy cross-machine control is not complete")
        result.append(h)
    if len(set(result))<2:raise ValueError("two independent accepted heavy controls are required")
    return result


def checked_selection(folder,card,proof):
    selected=proof["remote"].get("accelerator")
    if not selected:return None
    work=folder.parents[1]
    parts=work/"selection-packages"/selected/"root"
    manifest=(parts/"cohort-manifest.json").read_bytes()
    if digest(manifest)!=selected:raise ValueError("selection package signature differs")
    sources=json.loads(manifest)
    if set(sources)!={"choice-order-controls.json","indexed_launcher.py","stable_choices.py"}:
        raise ValueError("selection package member list differs")
    if any(digest((parts/n).read_bytes())!=h for n,h in sources.items()):raise ValueError("selection package member changed")
    prior=json.loads((parts/"choice-order-controls.json").read_bytes())
    if prior["implementation_sha256"]!=sources["stable_choices.py"] or [card["cls"],card["lv"]] not in prior["enabled"]:
        raise ValueError("selection acceleration not qualified for this character")
    checks=[json.loads(p.read_bytes()) for p in (work/"selection-checks"/selected).glob("*/receipt.json")]
    if (len(checks)<2 or not any(c["party_changed"] for c in checks)
            or any(c["base"]!=proof["release"] or c["actual"]!=c["original_projection"] for c in checks)):
        raise ValueError("normal FLOW verification of selection order is missing")
    return selected


def write_group(measured, policy, dice, h, payload, rolls):
    vote,witness = policy_rows(h,payload)
    measured.parent.mkdir(parents=True,exist_ok=True)
    policy.parent.mkdir(parents=True,exist_ok=True)
    dice.parent.mkdir(parents=True,exist_ok=True)
    if len({p.resolve().anchor for p in (measured,policy,dice)})!=1:
        raise ValueError("a cross-volume cohort transaction is unsupported")
    with sqlite3.connect(measured,timeout=90,isolation_level=None) as db:
        db.execute("ATTACH DATABASE ? AS proof",(str(policy.resolve()),))
        db.execute("ATTACH DATABASE ? AS price",(str(dice.resolve()),))
        for schema in ("main","proof","price"):
            mode=db.execute(f"PRAGMA {schema}.journal_mode").fetchone()[0].lower()
            if mode not in ("delete","persist","truncate"):
                raise ValueError(("original journal mode cannot guarantee an atomic cross-file commit",schema,mode))
            db.execute(f"PRAGMA {schema}.synchronous=FULL")
        db.execute("BEGIN IMMEDIATE")
        try:
            db.execute("CREATE TABLE IF NOT EXISTS main.measured(k TEXT PRIMARY KEY,v BLOB NOT NULL) WITHOUT ROWID")
            db.execute("CREATE TABLE IF NOT EXISTS proof.decisions "+DECISIONS)
            db.execute("CREATE TABLE IF NOT EXISTS proof.retained "+RETAINED)
            db.execute("CREATE TABLE IF NOT EXISTS price.dice(h BLOB PRIMARY KEY,v TEXT NOT NULL) WITHOUT ROWID")
            old = db.execute("SELECT v FROM main.measured WHERE k=?",(h,)).fetchone()
            if old and canon(json.loads(zlib.decompress(old[0]))) != canon(payload["value"]):
                raise ValueError(("published lane differs from returned lane",h))
            known = db.execute("SELECT lost,evidence,after FROM proof.decisions WHERE h=?",(h,)).fetchone()
            if known and known!=vote:
                raise ValueError(("published party decision differs",h))
            prior = db.execute("SELECT witness FROM proof.retained WHERE h=?",(h,)).fetchone()
            if prior and prior!=witness:
                raise ValueError(("published displaced choices differ",h))
            additions = 0
            for key,value in rolls:
                kept = db.execute("SELECT v FROM price.dice WHERE h=?",(key,)).fetchone()
                if kept:
                    if canon(json.loads(kept[0]))!=canon(json.loads(value)):
                        raise ValueError(("published physical price differs",key.hex()))
                else:
                    db.execute("INSERT INTO price.dice VALUES (?,?)",(key,value))
                    additions+=1
            if not known:
                db.execute("INSERT INTO proof.decisions VALUES (?,?,?,?)",(h,*vote))
            if witness and not prior:
                db.execute("INSERT INTO proof.retained VALUES (?,?)",(h,*witness))
            if not old:
                raw=json.dumps(payload["value"],ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()
                db.execute("INSERT INTO main.measured VALUES (?,?)",(h,zlib.compress(raw,3)))
            db.execute("COMMIT")
        except BaseException:
            db.execute("ROLLBACK")
            raise
    return {"new_measured":int(not old),"new_policy":int(not known),"new_physical":additions,"physical_checked":len(rolls)}


def commit_stage(folder, *, preview=None, locked=False):
    disk = json.loads(gzip.decompress((folder/"input.json.gz").read_bytes()))
    card = prepare(disk["who"],disk["lv"],disk["option"],disk["lane"],disk["own"])
    if card_sha(disk)!=card_sha(card):
        raise ValueError("staged input no longer equals this exact official fixed card")
    proof = json.loads((folder/"receipt.json").read_bytes())
    indexed=checked_selection(folder,card,proof)
    h = card["hash"]
    with readonly(folder/"staged.sqlite3") as db:
        rec = db.execute("SELECT input_sha,payload_sha,payload FROM leases WHERE h=?",(h,)).fetchone()
        if indexed:
            meta=db.execute("SELECT meta FROM receipts WHERE h=?",(h,)).fetchone()
            if not meta or json.loads(zlib.decompress(meta[0])).get("accelerator")!=indexed:
                raise ValueError("staged selection engine differs from returned engine")
    if not rec or rec[0]!=card_sha(card) or not rec[2]:
        raise ValueError("missing accepted staged lease")
    payload = json.loads(zlib.decompress(rec[2]))
    control = proof.get("reference",{}).get("sha256")
    verified = control==rec[1] and proof.get("absolute_equal") is True
    if not verified and proof.get("qualified_controls"):
        controls=validated_controls(folder.parents[1],proof["release"],card["dice"],card["rules"],card["policy"])
        verified=controls==proof["qualified_controls"] and proof.get("physical_check_stride")==32
    if (proof["key"]["hash"]!=h or rec[1]!=digest(canon(payload)) or proof["remote"]["answer"]!=rec[1] or not verified):
        raise ValueError("staged return, signed endpoint or independent comparison disagree")
    rolls = checked_rolls(folder/"verified-dice.sqlite3")
    if preview:
        dests = [preview/n for n in ("measured.sqlite3","policy.sqlite3","dice.sqlite3")]
    else:
        cls,lv = card["cls"],card["lv"]
        dests = [SCRATCH/("full-"+card["rules"][:16])/f"{cls}-{lv}.sqlite3",path_for("official",cls,lv),
                 SCRATCH/("dice-"+card["dice"][:16])/f"{cls}-{lv}.sqlite3"]
    if locked or preview:
        return write_group(*dests,h,payload,rolls)
    with idle_official_level(card["cls"],card["lv"]) as acquired:
        if not acquired:
            raise BlockingIOError("the normal producer owns this class/level")
        return write_group(*dests,h,payload,rolls)


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("stage",type=Path)
    mode=p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--preview",type=Path)
    mode.add_argument("--commit",action="store_true")
    args=p.parse_args()
    print(json.dumps(commit_stage(args.stage,preview=args.preview),ensure_ascii=False))
