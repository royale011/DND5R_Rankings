"""Source reconstruction, scope counterexamples and causal controls for a completed resource generation."""
from __future__ import annotations

from collections import Counter
from pathlib import Path
import json

from .catalog import Catalog
from .schema import digest,resource_id
from .sources import ROOT,at_pointer,fetch
from .abilities import validate_allocation,origin_scores

def check(output_dir):
    with Catalog(output_dir) as db:
        totals=Counter();miss=[]
        from .source_attestations import history_for
        for rel,sha,rev in db.conn.execute("SELECT path,sha256,git_revision FROM input_file ORDER BY path"):
            old=history_for(rel,sha,rev)
            if old:
                # The actual historical object has a separate verifiable Git
                # locator; a clean checkout of the newer tree omits this file.
                totals['historical_attestations_excluded_from_current']+=db.conn.execute('select count(*) from attestation where file=?',(rel,)).fetchone()[0]
                continue
            path=ROOT/rel
            if not path.is_file():
                if rel.startswith("tmp/"):totals["archived_input_absent"]+=1;continue
                raise FileNotFoundError(path)
            if digest(path.read_bytes())!=sha:raise ValueError(("original file changed",rel))
            totals["verified_input_files"]+=1
            rows=db.conn.execute("SELECT id,pointer,hash FROM attestation WHERE file=?",(rel,)).fetchall()
            if not rows:continue
            data=fetch(path) if rel.endswith(".json") else None
            for rid,ptr,h in rows:
                actual=sha if not ptr and h==sha else digest(at_pointer(data,ptr))
                if actual!=h:miss.append((rid,rel,ptr,h,actual))
                totals["verified_source_objects"]+=1
        if miss:raise ValueError(("original object differs",len(miss),miss[:5]))
        class_key="base:Warlord/KT-CLL"
        pal="Paladin";fighter="Fighter";wiz="Wizard"
        reference="Fighter/Eldritch Knight/XPHB"
        src="KibblesWarlordPlayerPack"
        banner=db.find("Banner of Life","item",src)[0]["id"]
        candidates=db.eligible_competitors([banner],levels=[4,10,20],identities=(class_key,pal,fighter))
        if {r["identity"] for r in candidates}!={class_key} or any(r["adoption"] is not None for r in candidates):raise AssertionError("Warlord banner eligibility leaked")
        same={r["source"]:r["permission"] for r in db.shelf(class_key,10)}
        linked={r["source"]:r["permission"] for r in db.shelf(class_key,10,"related")}
        if same.get("KT-CLL")!="chassis_only" or linked.get("KT-CLL")!="full":raise AssertionError(("digital/source rights",same.get("KT-CLL"),linked.get("KT-CLL")))
        fire=db.find("Fireball","spell","XPHB")[0]["id"];ev=db.find("Evocation Adept","feat","AU")[0]["id"]
        changes=db.eligible_competitors([fire],levels=[4,5,9,13],identities=(pal,wiz,fighter,reference),variant="same")
        by={(x["identity"],x["level"]) for x in changes if ev in x["permission"]}
        assert (pal,9) in by and (pal,5) not in by and (wiz,5) in by and (reference,13) in by and not any(q==fighter for q,l in by)
        proposal=resource_id("item",src,"Test bound banner")
        proposed=db.eligible_competitors([proposal],levels=[10],identities=(class_key,pal),definitions={
             proposal:{"kind":"item","source":src,"name":"Test bound banner","rarity":"rare","reqAttuneTags":[{"class":"Warlord"}]}})
        if {x["identity"] for x in proposed}!={class_key}:raise AssertionError("new proposal did not reach an eligible nonowner")
        surge=db.find("Lesser Spell Surge","subclassFeature","Magus2024")[0]["id"]
        real=db.observed_users([surge],levels=[7],owner="actor")
        assert real and all(r["identity"]=="Magus/Arcane Order/Magus2024" for r in real)
        arcane=db.find("Holy Nova","spell","WoW")[0]["id"]
        assert db.observed_users([arcane],levels=[10],owner="actor")
        assert db.find("神圣新星","spell","WoW")[0]["id"]==arcane
        for lv in (1,4,5,10,11,16,17,20):
            part=db._part("profiles",str(lv))
            acquired={r[0] for r in part.execute("SELECT DISTINCT identity FROM profile")}
            required={r[0] for r in db.conn.execute("SELECT identity FROM career WHERE limit_level>=?",(lv,))}
            if acquired!=required:raise AssertionError(("missing or out-of-range career profiles",lv,sorted(required^acquired)))
        try:db.profiles("base:Captain/TLotRR",18)
        except ValueError:pass
        else:raise AssertionError("Middle-earth exceeded level cap")
        raw=validate_allocation("random_generation",[18,15,12,9,6,3],rolls=[[6]*4,[5]*4,[4]*4,[3]*4,[2]*4,[1]*4])
        assert raw["assigned"]==(18,15,12,9,6,3)
        assert origin_scores((15,14,15,8,10,8),(2,0,1,0,0,0),("str","dex","con"))==(17,14,16,8,10,8)
        try:origin_scores((15,14,15,8,10,8),(2,0,1,0,0,0),("int","wis","cha"))
        except ValueError:pass
        else:raise AssertionError("background ASI compatibility failed")
        old=db.find("Darkness","spell","PHB")[0]["id"];new=db.find("Darkness","spell","XPHB")[0]["id"]
        assert old!=new
        return {"counts":dict(totals),"publishedCohorts":db.conn.execute("SELECT COUNT(*) FROM career").fetchone()[0],
                "bannerEligibleInThreeSeatControl":len(candidates),"evocationAdeptFireballPairs":sorted(by),
                "oneUseSurgeReceiptsAt7":len(real),"unresolvedPrintedReferences":db.conn.execute("SELECT COUNT(*) FROM unresolved_reference").fetchone()[0]}
