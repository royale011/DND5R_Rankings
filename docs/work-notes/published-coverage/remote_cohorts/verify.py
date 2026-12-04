"""Join every adopted distributed card back to its unchanged ordinary measured and policy stores."""
import argparse
import csv
import gzip
import io
import json
import os
from pathlib import Path
import tempfile
import zlib

from broker import canon,card_sha,digest,readonly
from commit import checked_selection,policy_rows
from official_damage_barbs_inputs import SCRATCH
from official_dpr_party_policies import path_for


def signed_rows(stages):
    sources={}
    policies={}
    try:
        for folder in stages:
            proof=json.loads((folder/"receipt.json").read_bytes())
            meta=json.loads((folder/"commit.json").read_bytes()) if (folder/"commit.json").is_file() else None
            if meta is None:raise ValueError(("no original store commit",folder))
            c=json.loads(gzip.decompress((folder/"input.json.gz").read_bytes()))
            indexed=checked_selection(folder,c,proof)
            h,cls,lv=c["hash"],c["cls"],c["lv"]
            if h!=proof["key"]["hash"]:raise ValueError("card hash differs from its return receipt")
            with readonly(folder/"staged.sqlite3") as staging:
                s,raw,answer=staging.execute("SELECT input_sha,payload,payload_sha FROM leases WHERE h=?",(h,)).fetchone()
                if indexed:
                    extra=staging.execute("SELECT meta FROM receipts WHERE h=?",(h,)).fetchone()
                    if not extra or json.loads(zlib.decompress(extra[0])).get("accelerator")!=indexed:
                        raise ValueError("selection method differs in the returned proof")
            value=json.loads(zlib.decompress(raw))
            if s!=card_sha(c) or digest(canon(value))!=answer or proof["remote"]["answer"]!=answer:
                raise ValueError(("staged card sequence or numerical result changed",h))
            unit=cls,lv,c["rules"]
            if unit not in sources:
                sources[unit]=readonly(SCRATCH/("full-"+c["rules"][:16])/f"{cls}-{lv}.sqlite3")
                policies[unit]=readonly(path_for("official",cls,lv))
            stored=sources[unit].execute("SELECT v FROM measured WHERE k=?",(h,)).fetchone()
            if not stored or canon(json.loads(zlib.decompress(stored[0])))!=canon(value["value"]):
                raise ValueError(("published primary row",h))
            vote,kept=policy_rows(h,value)
            got=policies[unit].execute("SELECT lost,evidence,after FROM decisions WHERE h=?",(h,)).fetchone()
            seen=policies[unit].execute("SELECT witness FROM retained WHERE h=?",(h,)).fetchone()
            if (got,seen)!=(vote,kept):raise ValueError(("published party row",h))
            paid=proof.get("paid",{})
            checked=proof.get("independently_checked_this_attempt",{})
            yield [cls,c["who"],lv,c["option"],c["lane"],h,s,answer,vote[0],vote[1],
                   proof["remote"].get("queried"),*[paid.get(str(n),0) for n in (256,2048,8192)],
                   meta["new_physical"],proof.get("physical_check_stride",1),
                   sum(checked.values()) if checked else None,
                   "独立整栏确认" if proof.get("absolute_equal") else "双重卡校准与分层票据抽查",
                   proof["remote"].get("host_cpu"),proof["remote"].get("worker",{}).get("cpu")]
    finally:
        for conn in list(sources.values())+list(policies.values()):conn.close()


def export(work,dest,pilot=None,funding=False):
    booked=[f.parent for f in sorted((work/"cards").glob("*/commit.json"))]
    if pilot:booked.append(pilot)
    if not booked:raise ValueError("no complete cohort receipts")
    dest.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=dest.parent,delete=False) as fp:
        temp=Path(fp.name)
        try:
            with gzip.GzipFile(fileobj=fp,mode="wb",filename="",mtime=0,compresslevel=6) as packed:
                with io.TextIOWrapper(packed,encoding="utf-8-sig",newline="") as stream:
                    out=csv.writer(stream,lineterminator="\n")
                    header=["本职","身份","等级","固定构筑","伤害分项","正式物理菜单键","有序输入SHA256","原始值及队友凭证SHA256",
                                  "需保留的队友选择数","队友选择SHA256","不同查询","新增256次投骰","新增2048次投骰","新增8192次投骰",
                                  "主库新增物理行","物理抽验步长","末次回流独立抽验数","整栏检验","末次主机CPU秒","末次远端CPU秒"]
                    if funding:
                        header.extend(["已准备银光","此分支付的法术","该身份的已备份额","具名身份构筑份额","具名身份构筑与付款联合份额","选术证据SHA256","已核验的选择索引SHA256"])
                    out.writerow(header)
                    if funding:
                        from official_damage_barbs_inputs import entry
                        from dpr.resource_matrix.subclasses.adoption import probabilities
                        from dpr.resource_matrix.subclasses.catalog import catalog
                        specs={s.key:s for s in catalog()}
                        weights={}
                        for source,row in zip(booked,signed_rows(booked),strict=True):
                            proof=json.loads((source/"receipt.json").read_bytes())
                            card=proof["key"]
                            who,lv=card["who"],card["lv"]
                            if (who,lv) not in weights:weights[who,lv]=probabilities(card["cls"],lv,specs.get(who))
                            share,payers,identity=entry(who,lv)
                            base=weights[who,lv][card["option"]]
                            if card["own"] and (share<=0 or set(payers)!={card["fee"]}) or not card["own"] and card["fee"]:
                                raise ValueError(("the listed paid choice does not match the character",card))
                            joint=base*(share if card["own"] else 1-share)
                            out.writerow(row+[str(card["own"]),card["fee"],share,base,joint,identity,proof["remote"].get("accelerator") or ""])
                    else:
                        out.writerows(signed_rows(booked))
        except BaseException:
            fp.close()
            temp.unlink(missing_ok=True)
            raise
    os.replace(temp,dest)
    return {"cards":len(booked),"sha256":digest(dest.read_bytes()),"gzip_bytes":dest.stat().st_size}


if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("work",type=Path)
    p.add_argument("output",type=Path)
    p.add_argument("--pilot",type=Path)
    p.add_argument("--funding",action="store_true")
    a=p.parse_args()
    print(json.dumps(export(a.work,a.output,a.pilot,a.funding),ensure_ascii=False))
