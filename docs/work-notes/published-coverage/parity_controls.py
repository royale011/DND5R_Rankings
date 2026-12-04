"""Re-run all eleven controlled functions and their ward, alarm, relay and joint tests."""
import argparse
import json
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

import legacy_checks as legacy
from arcane_order_surge_scores import MOVES, extended_relay
from library import HERE, TMP, read, write, write_bytes
from parity_inputs import WORK, GROUPS, subjects
from run_trial import digest
from parity_obligations import source_manifest


def ward_engine(root):
    original = (HERE.parent / "overall-score-trial" / "ward_rolls.mjs").read_text("utf8")
    changes = (
        ("arcanum:4,clockcap:8", "arcanum:4,clockcap:8,lesserSurge:8"),
        ('a.name.split("／")[0]===b.name.split("／")[0]||a.concentration',
         'a.name.split("／")[0]===b.name.split("／")[0]&&![a.resource,b.resource].includes("lesserSurge")||a.concentration'),
        ('if(label.endsWith("／用位"))names.add',
         'if(label.endsWith("／用位")||label.endsWith("／次级法术涌动"))names.add'),
        ('const gain=Math.min(maximum[j]-hp[j],heal);',
         '''if(m.name.startsWith("Flawed Reconstruction／")){
              const rank=(m.dice-3)/2+1;
              maximum[j]=Math.max(1,maximum[j]-roll(rank,6,s,r,j,330+19*e,salt));
              hp[j]=Math.min(hp[j],maximum[j]);
            }
            const gain=Math.max(0,Math.min(maximum[j]-hp[j],heal));'''),
        ("  if(dispel)names.add", '''  if(gate.length>6){
    const [current,entries]=gate[6],shelf=new Map(entries);
    const asks=pair.map(i=>moves[i]?.name??"").filter(n=>n.endsWith("／进阶配方")||n.endsWith("／长休换一配方")).map(n=>n.split("／")[0]);
    if(asks.filter(n=>!current.includes(n)).length>1)return false;
    for(const level of new Set(asks.map(n=>shelf.get(n)))){
      if(asks.filter(n=>shelf.get(n)===level).length>current.filter(n=>shelf.get(n)===level).length)return false;
    }
  }
  if(dispel)names.add'''),
    )
    for before, after in changes:
        if original.count(before) != 1:
            raise ValueError(("ward engine source changed", before))
        original = original.replace(before, after)
    folder = root / "ward-engine"
    folder.mkdir(parents=True, exist_ok=True)
    write_bytes(folder / "ward_rolls.mjs", original.encode("utf8"))
    return folder


def enable_surge_relay(*,emit_source=True):
    if getattr(legacy.transport_signature, "includes_surge", False):
        return
    from casting_book import grant_rows
    from spell_growth_extras import special_grants
    original_signature, original_relay = legacy.transport_signature, legacy.relay
    with_surge = extended_relay(emit_source=emit_source)
    @cache
    def signature(card):
        original = original_signature(card)
        if getattr(card, "key", "") != "Magus/Arcane Order/Magus2024" or card.lv < 7:
            return original, (), 0
        eligible = (set(card.known) | set(special_grants(card.key, card.lv))
                    | {n for gate, kind, n in grant_rows(card.key) if gate <= card.lv and kind in ("always", "free")})
        return original, tuple(i for i, n in enumerate(MOVES) if n in eligible), card.rank
    @cache
    def replay(terms, route):
        base, choices, rank = terms
        return with_surge(base, route, choices, rank) if choices else original_relay(base, route)
    signature.includes_surge = True
    legacy.transport_signature, legacy.relay = signature, replay


def check_level(task):
    lv, group, root, only, screen_only = task
    directory = root / group
    roster = subjects(group)
    source = legacy.readzip(TMP / ("final-" + group) / f"level-{lv}.json.gz")
    requested = sorted({k.removesuffix(" [关联出版物]") for k in source["families"]
                        if k.removesuffix(" [关联出版物]") in roster and k not in legacy.CORE})
    if only:
        requested = [k for k in requested if k in only]
    from parity_probe_cards import install
    install()
    enable_surge_relay()
    legacy.LEG = root / "ward-engine"
    packet = (lv, requested, directory)
    name=f"level-{lv}.json.gz"
    source_req=directory/"legacy-in"/name
    source_out=directory/"legacy"/name
    old_req=legacy.readzip(source_req) if source_req.is_file() and source_out.is_file() else None
    old_values=legacy.readzip(source_out) if old_req else None
    legacy.runlevel(packet)
    if screen_only:
        return
    updated=legacy.readzip(source_req)
    proof=directory/"legacy"/f"level-{lv}.receipt.json"
    previous=json.loads(proof.read_text("utf8")) if proof.exists() else {}
    physics=digest(legacy.LEG/"ward_rolls.mjs")
    if old_req and old_req["req"]==updated["req"] and old_req["families"]==updated["families"] and previous.get("ward")==physics and previous.get("result")==digest(source_out):
        measured=updated["results"]
        for k,v in measured.items():v["ward"]=old_values[k]["ward"]
        legacy.writezip(source_out,measured)
    else:
        legacy.guardlevel(packet)
        measured=legacy.readzip(source_out)
    expected = set(source["families"]) if not only else set(requested)
    if expected - set(measured):
        raise ValueError(("missing controlled test cards", lv, group, sorted(expected - set(measured))))
    write_bytes(proof,json.dumps({"level":lv,"group":group,"mode":"joint","ward":physics,"input":digest(source_req),
                                "result":digest(source_out),"identities":len(measured)},sort_keys=True).encode())
    print(f"controlled L{lv}: {len(measured)} actual identities, all eleven functions and ward", flush=True)


def warlord_controls(book, lv, required, original):
    from warlord_pack_trial import targets
    from prepare import readzip
    name=f"level-{lv}.json.gz";cards=book/name;area=book/"controlled"
    data=area/"legacy"/name;req=area/"legacy-in"/name
    proof=json.loads(data.with_name(f"level-{lv}.receipt.json").read_text("utf8"))
    hashes=(digest(cards),digest(data),digest(req),digest(area/"ward-engine/ward_rolls.mjs"),digest(HERE/"warlord_pack_cards.py"))
    if tuple(proof[f] for f in ("data","result","input","ward","rules"))!=hashes:
        raise ValueError(("unsigned printed Warlord controlled input",lv))
    new=readzip(data)
    for k in ("Ref",*legacy.CORE):
        if original[k]!=new[k]:raise ValueError(("Warlord probe changed a comparison character",lv,k))
    names=set(targets(readzip(cards)))&required
    if not names:return {},None
    return {k:new[k] for k in names},proof["result"]


def residual_controls(scope):
    result={}
    if scope is None:return result
    rules=json.loads(scope.read_text("utf8"))
    from parity_obligations import verify_source_parent
    verify_source_parent(rules,scope)
    if set(rules["controls"])!={"Ref",*legacy.CORE}:raise ValueError(("unmatched residual control seats",scope))
    for row in rules["tasks"]:
        if row["kind"]!="controlled":continue
        key=row["group"],int(row["lv"]),row["key"];file=(TMP/row["file"]).resolve()
        file.relative_to(TMP.resolve())
        if key in result:raise ValueError(("duplicate remeasured controlled seat",key))
        result[key]=file
    return result


def adopt(ready,root,levels,corrections=None,book=None,residual=None):
    receipts=[]
    updates={}
    if corrections:
        for r in read(corrections):
            group=r["来源组"].removeprefix("final-")
            axis=legacy.AXES.index(r["分项"]);case="ABCD".index(r["题目"])
            key=group,int(r["等级"]),r["身份"],axis,case
            value=float(r["修正后本席完成率"])
            if key in updates or not 0<=value<=1:raise ValueError(("duplicate or invalid measured correction",key,value))
            updates[key]=value
    used=set();further=residual_controls(residual)
    from parity_preclass import inherited
    from parity_peer_inputs import legacy as official_opponents
    preclass=inherited()
    for group in GROUPS:
        for lv in levels:
            name=f"level-{lv}.json.gz";base=ready/group
            proof=base/"legacy"/f"level-{lv}.receipt.json"
            data=json.loads(proof.read_text("utf8"))
            observed=legacy.readzip(base/"legacy"/name)
            fixed=legacy.readzip(root/group/name)
            if (not set(fixed["families"])<=set(observed) or data["mode"]!="joint"
                or digest(base/"legacy-in"/name)!=data["input"] or digest(base/"legacy"/name)!=data["result"]
                or digest(ready/"ward-engine/ward_rolls.mjs")!=data["ward"]):
                raise ValueError(("incomplete updated controlled inputs",group,lv))
            for subject,row in observed.items():
                if len(row["panel"])!=11 or not all(len(q)==4 for q in row["panel"]) or len(row["ward"])!=16:
                    raise ValueError(("incomplete operator",group,lv,subject))
            amended,book_hash=warlord_controls(book,lv,set(fixed["families"]),observed) if book else ({},None)
            observed.update(amended)
            residual_files={};residual_names=set()
            for (g,l,k),f in further.items():
                if (g,l)!=(group,lv):continue
                if k not in observed or k in amended:raise ValueError(("unexpected residual controlled subject",group,lv,k))
                if f not in residual_files:
                    proof_path=f.with_name(f"level-{lv}.receipt.json")
                    source=json.loads(proof_path.read_text("utf8"))
                    if digest(f)!=source.get("result",source.get("sha256")) or corrections and source.get("jointSkillBase")!=digest(corrections):
                        raise ValueError(("unsigned or differently priced residual controlled result",f))
                    record=legacy.readzip(f)
                    if any(record[peer]!=observed[peer] for peer in ("Ref",*legacy.CORE)):
                        raise ValueError(("residual rules changed a control character",f))
                    residual_files[f]=record
                row=residual_files[f][k]
                if any(len(row[name])!=n for name,n in (("panel",11),("ward",16),("alarm",24),("civil",6),("joint",12))):
                    raise ValueError(("incomplete residual controlled measures",k,lv))
                observed[k]=row;residual_names.add(k)
            dest=root/group/"legacy"
            dest.mkdir(exist_ok=True,parents=True)
            apply=[(key,v) for key,v in updates.items() if key[:2]==(group,lv)]
            for key,value in apply:
                _,_,subject,axis,case=key
                if subject not in observed:raise ValueError(("expanded check not on this shelf",key))
                if subject in amended:raise ValueError(("additional controlled resource must be priced on new Warlord card",key))
                # The residual source receives the prior skill rules during its
                # own full rerun. A still different paid card legitimately changes
                # the answer, so that complete result supersedes the sparse one.
                if subject not in residual_names:observed[subject]["panel"][axis][case]=value
                used.add(key)
            entered={}
            if lv<3:
                for k in fixed["families"]:
                    cls=preclass.get((lv,k))
                    if cls:
                        if k in amended or k in residual_names:raise ValueError(("early subclass also has a separately verified change",k,lv))
                        observed[k]=official_opponents(lv)[cls];entered[k]=cls
            if apply or amended or residual_names or entered:legacy.writezip(dest/name,observed)
            else:write_bytes(dest/name,(base/"legacy"/name).read_bytes())
            record={**data,"sourceResult":data["result"],"jointCells":len(apply),"result":digest(dest/name)}
            if apply:record["jointCorrection"]=digest(corrections)
            if amended:record["source316"]={"result":book_hash,"identities":sorted(amended)}
            if residual_names:record["residual"]={"results":sorted(digest(f) for f in residual_files),"identities":sorted(residual_names)}
            if entered:record["beforeSubclass"]=entered
            write_bytes(dest/proof.name,json.dumps(record,sort_keys=True).encode())
            receipts.append((group,lv,len(observed),data["ward"],data["input"],data["result"],len(apply),len(amended),book_hash or "",len(residual_names),record["result"]))
    if used!={k for k in updates if k[1] in levels}:raise ValueError("not every remeasured cell was adopted")
    write((root/"results/parity-controlled-executions.csv").resolve(),["人物组","等级","含替补与比较席","五轮守闸执行SHA","受控输入SHA","配对前成绩SHA","补测格数","数字军阀付费身份数","数字军阀实测SHA","另有原书修正身份数","完整受控成绩SHA"],receipts)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--group", choices=GROUPS, default="production")
    p.add_argument("--root", type=Path, default=WORK)
    p.add_argument("--adopt",type=Path,help="Load a completed joint-rule controlled run after checking both populations")
    p.add_argument("--joint-cells",type=Path)
    p.add_argument("--book",type=Path,default=TMP/"warlord-pack-316-current")
    p.add_argument("--residual",type=Path,default=source_manifest(TMP/"parity-residual"))
    p.add_argument("--levels", nargs="+", type=int, default=list(range(1, 21)))
    p.add_argument("--keys", nargs="+")
    p.add_argument("--screen-only", action="store_true")
    p.add_argument("--workers", type=int, default=3)
    args = p.parse_args()
    if args.adopt:
        adopt(args.adopt,args.root,args.levels,args.joint_cells,args.book,args.residual);sys.exit(0)
    ward_engine(args.root)
    jobs = [(lv, args.group, args.root, args.keys, args.screen_only) for lv in args.levels]
    if args.workers == 1:
        for job in jobs:
            check_level(job)
    else:
        with ProcessPoolExecutor(max_workers=args.workers,max_tasks_per_child=1) as pool:
            list(pool.map(check_level, jobs))
