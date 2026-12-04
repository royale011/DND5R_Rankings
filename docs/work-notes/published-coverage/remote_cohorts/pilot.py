"""Stage one unmeasured Paladin lane while holding the original idle class/level mutex."""
import argparse
import json
from pathlib import Path
import time

from broker import ColdTickets, Staging, canon, readonly
from capsule import prepare, pack
from dpr.resource_matrix.subclasses.adoption import probabilities
from dpr.resource_matrix.subclasses.catalog import catalog
from flow import run
from lease import idle_official_level
from official_damage_barbs_full import revision
from official_damage_barbs_inputs import SCRATCH, key_digest, original
from reference import original_card


def first_candidate(level,report):
    source = SCRATCH / ("full-"+revision()[:16])
    dbfile = source / f"Paladin-{level}.sqlite3"
    if not dbfile.is_file():
        return None
    people = sorted({k for k,lv,_ in original() if lv == level and k.startswith("Paladin/")})
    specs = {s.key:s for s in catalog()}
    with readonly(dbfile) as db:
        for who in people:
            if (source / (key_digest(who)[:18]+f"-{level}.json.gz")).is_file():
                continue
            choices = probabilities("Paladin",level,specs[who])
            preferred = ["evocation@early_dual","ordinary@early_dual","ordinary@shield"]
            for opt in dict.fromkeys([*preferred,*sorted(choices,key=choices.get,reverse=True)]):
                if choices.get(opt,0) <= 0:
                    continue
                for lane in ("ranged_aoe","ranged_sustained","ranged_burst"):
                    card = prepare(who,level,opt,lane)
                    if card["hash"] not in report["returned"] and not db.execute("SELECT 1 FROM measured WHERE k=?",(card["hash"],)).fetchone():
                        return card
                report["old_cards_skipped"] += 1
                # Avoid rechecking equivalent whole careers of the preceding identity.
                if report["old_cards_skipped"] >= 24:
                    return None


def main(release,out,levels,seconds,pay_limit=0):
    out.mkdir(parents=True,exist_ok=True)
    journal = Staging(out/"staged.sqlite3")
    sampler = None
    if pay_limit:
        from missing import ColdSampler
        sampler = ColdSampler(out/"verified-dice.sqlite3",pay_limit)
    deadline = time.perf_counter()
    evidence = {"locked":[], "occupied":[], "old_cards_skipped":0, "returned":{},
                "started_utc":time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime())}
    try:
        for level in levels:
            with idle_official_level("Paladin",level) as acquired:
                if not acquired:
                    evidence["occupied"].append(level)
                    continue
                evidence["locked"].append(level)
                started = time.perf_counter()
                card = first_candidate(level,evidence)
                if card is None:
                    continue
                (out/"input.json.gz").write_bytes(pack(card))
                evidence["lookup_wall"] = time.perf_counter()-started
                evidence["key"] = {k:card[k] for k in ("hash","who","cls","lv","lane","option","own","fee","rules","dice","policy")}
                (out/"lease.json").write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding="utf8")
                try:
                    stats,result = run(card,release,journal,seconds,cold_sampler=sampler)
                except ColdTickets as exc:
                    evidence["returned"][card["hash"]] = [level,card["who"],card["lane"],*exc.args]
                    (out/"returned.json").write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding="utf8")
                    if len(evidence["returned"]) >= 4:
                        raise
                    continue
                check,payload = original_card(card,out/"verified-dice.sqlite3" if sampler else None)
                if canon(payload) != canon(result["payload"]) or check["sha256"] != result["sha256"]:
                    raise ValueError("independent local projection did not match every numerical value and choice")
                source = SCRATCH / ("full-"+card["rules"][:16]) / f"Paladin-{level}.sqlite3"
                with readonly(source) as original_db:
                    if original_db.execute("SELECT 1 FROM measured WHERE k=?",(card["hash"],)).fetchone():
                        raise ValueError("the canonical key was created outside the reserved class-level cohort")
                if sampler:
                    evidence["paid"] = dict(sampler.controls)
                    evidence["sample_wall"] = sampler.wall
                    evidence["independent_original_node_control_wall"] = sampler.control_wall
                evidence.update(remote=stats,reference=check,absolute_equal=True,formal_untouched=True,
                                elapsed=time.perf_counter()-deadline, release=release.name)
                (out/"receipt.json").write_text(json.dumps(evidence,ensure_ascii=False,indent=2),encoding="utf8")
                print(json.dumps(evidence,ensure_ascii=False),flush=True)
                return
    finally:
        if sampler:
            sampler.close()
        journal.db.close()
    raise ValueError(("no unmeasured, idle level within the requested range",evidence))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("release",type=Path)
    p.add_argument("out",type=Path)
    p.add_argument("--levels",type=int,nargs="+",required=True)
    p.add_argument("--seconds",type=int,default=60)
    p.add_argument("--pay-verified",type=int,default=0,help="Maximum number of new double-checked physical tickets in scratch")
    args = p.parse_args()
    main(args.release,args.out,args.levels,args.seconds,args.pay_verified)
