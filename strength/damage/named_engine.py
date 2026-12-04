"""Run one real multiclass manuscript through the same six damage lanes."""
from __future__ import annotations
from contextlib import closing
from dataclasses import replace
from pathlib import Path
from statistics import fmean

from .store import CN,LANES,connection,packed,unpack,legacy_imports
from .named_weapons import NamedSheet,native_weapon,event
from .named_rotations import barrage,monk,moon,quicken

RESULTS="damage-build-results.sqlite3"

def table(output):
    db=connection(Path(output)/RESULTS,write=True)
    db.executescript("""CREATE TABLE IF NOT EXISTS lane(identity TEXT NOT NULL,variant TEXT NOT NULL,level INTEGER NOT NULL,lane TEXT NOT NULL,
       source_card TEXT NOT NULL,physical TEXT NOT NULL,menu TEXT NOT NULL,result TEXT NOT NULL,payload BLOB NOT NULL,
       PRIMARY KEY(identity,variant,level,lane)) WITHOUT ROWID;
       CREATE TABLE IF NOT EXISTS lane_rule(identity TEXT,variant TEXT,level INTEGER,lane TEXT,source_card TEXT,result TEXT,rule TEXT,
            PRIMARY KEY(identity,variant,level,lane)) WITHOUT ROWID;
       CREATE TABLE IF NOT EXISTS superseded_lane AS SELECT *,'' AS reason FROM lane WHERE 0;
       CREATE UNIQUE INDEX IF NOT EXISTS history_rule_per_output ON superseded_lane(identity,variant,level,lane,source_card,result,reason);
       CREATE TABLE IF NOT EXISTS ex(identity TEXT NOT NULL,variant TEXT NOT NULL,level INTEGER NOT NULL,lane TEXT NOT NULL,
       receipt TEXT NOT NULL,payload BLOB NOT NULL,PRIMARY KEY(identity,variant,level,lane,receipt)) WITHOUT ROWID;""")
    return db


def named_spells(sheet,lane):
    from extension_damage_spells import official_spells
    from .cards import same_actions
    from dpr.resource_matrix.model import dice
    result=[]
    roles=list(sheet.raw["spellcasting"])
    roles += [name for name in sheet.raw["spells"]["limited_uses"] if name.startswith("Magic Initiate")]
    if "Finder's Magic" in sheet.raw["spells"]["limited_uses"]:roles.append("Mark of Finding")
    for cls in roles:
        origin=replace(sheet,role=cls)
        for r in official_spells(origin,lane):
            tr=[]
            for turn in r.turns:
                ordered=[]
                for e in turn:
                    if e.get("castSpell")=="Eldritch Blast" and e["kind"]=="attack" and sheet.has("Agonizing Blast (Eldritch Blast)"):
                        e=dict(e,flat=sheet.stat("cha"))
                    if sheet.slug=="Dora 探险支援" and sheet.raw["levels"].get("Artificer",0)>=5 and cls=="Artificer":
                        nm=e.get("castSpell")
                        if nm in ("Guiding Bolt","Mind Spike","Call Lightning") and not (nm=="Call Lightning" and tr):
                            e=dict(e,flat=e.get("flat",0)+sheet.stat("int"))
                    if e.get("castSpell")=="True Strike" and e.get("weapon") and sheet.raw["resource_pools"].get("sneak_attack"):
                        e=dict(e,first=dice(sheet.raw["resource_pools"]["sneak_attack"]["dice"],6),sneakAdv=True)
                    ordered.append(e)
                tr.append(ordered)
            result.append(r.variant(name=cls+"／"+r.name,turns=tr))
    return same_actions(result)


def extra_actions(sheet,lane):
    from dpr.resource_matrix.model import attack,dice
    from extension_damage_weapons import rider
    from .named_rotations import route
    r=[];near=lane.startswith("close");area=lane.endswith("aoe");sus=lane.endswith("sustained");n=3 if sus else 1
    s=sheet.raw;lv=s["levels"];cast=s["spellcasting"]
    if sheet.slug=="Dora 探险支援" and lv.get("Artificer",0)>=5:
        if not near and not area and "Guiding Bolt" in sheet.known:
            for pay in (0,1):
                slots=sheet.budget(sus or not pay);turns=[]
                for i in range(n):
                    if i<len(slots):turns.append([attack(dice(3+slots[i],6),sheet.stat("int"),cast["Artificer"]["attack"],castSpell="Guiding Bolt")])
                    else:turns.append([dict(event(sheet,False),count=sheet.person.attacks)])
                r.append(route(sheet,"Guiding Bolt／制图师",turns,120,spend=pay))
        if lv.get("Rogue",0)>=3 and lv["Artificer"]>=11 and not area and sus:
            w=dict(event(sheet,near),count=sheet.person.attacks)
            extra=dict(w,count=1,actionEconomy="haste Attack")
            r.append(route(sheet,"储法魔法武器／Haste／快手附赠",[[w,extra] for _ in range(n)],sheet.printed_weapons[near]["range"],
                           conc=True,spend=1,note="同一储法物品当天选择加速。快手附赠启用一次；真正的加速攻击每轮仅一击。"))
    if near and sheet.has("Eldritch Smite") and sheet.has("Pact of the Blade") and not area:
        pact=s["pact_slots"]
        if pact["count"] and pact["rank"]:
            hit=event(sheet,True);wc=sheet.person.attacks
            for pay in (0,1):
                uses=pact["count"] if pay else pact["count"]//2
                if not uses:continue
                rr=rider(dict(hit,count=wc),"Eldritch Smite",dice(1+pact["rank"],8),charges=uses)
                r.append(route(sheet,"契刃／Eldritch Smite",[[rr] for _ in range(n)],5,spend=pay,note="只花契约位，命中后每回合最多一次。"))
                if "Divine Smite" in sheet.known:
                    normal=sorted((j for j,num in enumerate(s["spell_slots"],1) for _ in range(num)),reverse=True)
                    normal=normal if pay else normal[1::2];tr=[]
                    for i in range(n):
                        ranked=normal[i] if i<len(normal) else 0
                        tr.append([rider(rr,"Divine Smite",dice(1+ranked,8),charges=n) if ranked else rr])
                    r.append(route(sheet,"两池分别支付／魔能斩与至圣斩",tr,5,spend=pay,note="同一次武器命中。前者支付契约位，后者支付常规法术位与附赠动作。"))
    return r


def build_menu(info):
    legacy_imports()
    from .cards import Build,same_actions
    from dpr.resource_matrix import engine
    from dpr.resource_matrix.subclasses.actor_origins import mark_origins
    from dpr.resource_matrix.model import Access,targets
    from official_damage_barbs_full import funded_scopes
    from extension_damage_engine import scopes
    from extension_damage_spells import bind
    from extension_damage_projects import standins
    s=NamedSheet(info);ports={}
    for lane in LANES:
        sp=named_spells(s,lane)
        from .named_defender import weapons as defender_weapons
        attacks=defender_weapons(s,lane,native_weapon(s,lane))
        native=[*attacks,*sp,*barrage(s,lane),*monk(s,lane),*moon(s,lane),*quicken(s,lane,sp),*extra_actions(s,lane)]
        make_copies=bind(standins,official_spells=named_spells)
        native+=make_copies(s,lane,native)
        native=[r.variant(boon=s.has("Boon of Combat Prowess")) for r in same_actions(native)]
        if lane.startswith("ranged") and not lane.endswith("aoe"):
            backup=[r for r in native if r.access==Access() and r.reach>=60 and not r.deploy]
            if backup:native.append(max(backup,key=lambda a:engine.rough(a,targets()[s.lv,lane])).variant(name="随身短弓"))
        ports[lane]=mark_origins(s.cls,s.lv,lane,native)
    schedule=funded_scopes(scopes(s),s.cls,s.lv,None,s.career)
    return Build("manuscript:"+info["variant"],1.,s.cls,s.lv,ports,schedule,"named","",False,
                 {"manuscript":info["id"],"variant":info["variant"],"source":info["source_sha256"],"line":info["progression_line"],
                  "actual_spell_choices":info["spells"],"selected":sorted(s.known),"feat_history":info["features"]},
                 {"stats":info["stats"],"pb":info["proficiency"],"caster":info["spellcasting"],"weapons":s.printed_weapons},
                 {"slots":info["spell_slots"],"pact":info["pact_slots"],"source_pools":info["resource_pools"]},s)


def run_cases(output,identities,levels=None,*,source_dir=None):
    from .sampler import Sampler
    from .execute import calculate
    from .named_defender import valid_lanes,revision
    source=Path(source_dir or output);db=table(output);wrote=0;old=0
    try:
        with closing(connection(source/"damage-build-cards.sqlite3")) as cards:
            for who,variant in identities:
                for row in cards.execute("SELECT level,proof,card FROM build WHERE id=? AND variant=? ORDER BY level",(who,variant)):
                    lv=row["level"]
                    if levels and lv not in levels:continue
                    previous=valid_lanes(db,who,variant,lv,row["proof"])
                    wanted=[lane for lane in LANES if lane not in previous];old+=len(previous)
                    if not wanted:continue
                    info=unpack(row["card"]);b=build_menu(info)
                    from .named_witness import joint_witness,weapon_against_carapace
                    observations=[("ranged_aoe",x) for x in joint_witness(output,who,variant,b)]
                    carapace=weapon_against_carapace(info)
                    if carapace:observations.append(("close_burst",carapace))
                    observations=[(lane,{**rec,"source_card":row["proof"]}) for lane,rec in observations]
                    from .store import digest
                    with db:
                        db.executemany("INSERT OR IGNORE INTO ex VALUES(?,?,?,?,?,?)",((who,variant,lv,lane,digest(rec),packed(rec)) for lane,rec in observations))
                    with Sampler(output,"named",b.cls,lv) as sampler:
                        for lane in wanted:
                            menu,measurement,value=calculate(output,who,variant,b,lane,sampler=sampler,scenario="fixed manuscript/"+variant)
                            with db:
                                rule=revision(who,lv,lane)
                                db.execute("INSERT OR IGNORE INTO superseded_lane SELECT *,? FROM lane WHERE identity=? AND variant=? AND level=? AND lane=?",
                                           (rule or "published source card changed",who,variant,lv,lane))
                                db.execute("INSERT OR REPLACE INTO lane VALUES(?,?,?,?,?,?,?,?,?)",
                                           (who,variant,lv,lane,row["proof"],sampler.physics,menu,measurement,packed(value)))
                                if rule:db.execute("INSERT OR REPLACE INTO lane_rule VALUES(?,?,?,?,?,?,?)",(who,variant,lv,lane,row["proof"],measurement,rule))
                            wrote+=1
    finally:db.close()
    return {"already_signed":old,"signed":wrote}


def tier_rows(folder,who,tier,variant,environment,edition,variant_dir):
    from dpr.resource_matrix.rank_bands import grade
    from .witnesses import for_lane
    if variant_dir:raise ValueError("a manuscript counterfactual needs measurements for that exact variant")
    lo,hi=((1,4),(5,10),(11,16),(17,20))[tier-1];result={}
    with closing(connection(Path(folder)/RESULTS)) as db:
        for lane in LANES:
            parts=[];screens={}
            for r in db.execute("SELECT * FROM lane WHERE identity=? AND variant=? AND level BETWEEN ? AND ? AND lane=? ORDER BY level",(who,variant,lo,hi,lane)):
                from .named_defender import current
                if not current(db,who,variant,r["level"],lane,r["source_card"],r["result"]):continue
                v=unpack(r["payload"])
                from .ex_screen import add,sample,results
                add(screens,who,variant,r["level"],lane,"manuscript:"+variant,sample(v))
                parts.append(dict(level=r["level"],n=v["N"]["attributed"],own=v["own"]["attributed"],central=v["base"],se_bound=v["se_bound"],
                                  actor=v["base"]-v["unit"],deployed=v["unit"],scarce=v["scarce"],rich=v["rich"],proof=r["result"]))
            if len(parts)!=hi-lo+1:
                from .query import NeedsReplay
                raise NeedsReplay(("incomplete manuscript",who,variant,tier,lane,len(parts)))
            means={k:fmean(q[k] for q in parts) for k in ("n","own","central","actor","deployed","scarce","rich")}
            x=for_lane(folder,who,tier,lane,variant=variant)
            confirmed=[]
            for rec in db.execute("""SELECT e.payload,l.source_card FROM ex e JOIN lane l ON e.identity=l.identity AND e.variant=l.variant AND e.level=l.level AND e.lane=l.lane
                       WHERE e.identity=? AND e.variant=? AND e.level BETWEEN ? AND ? AND e.lane=?""",(who,variant,lo,hi,lane)):
                item=unpack(rec[0])
                if item.get("source_card")==rec[1]:confirmed.append(item)
            ordinary=grade(lane,means["central"],tier)
            yes=[r for r in confirmed if r.get("conditional")]
            from .uncertainty import summary as uncertainty
            result[lane]={**means,"ordinary_grade":ordinary,"grade":ordinary,"conditional_ex":yes,"named_counterexamples":[r for r in confirmed if not r.get("conditional")],"stage_ex":[],
                          "sampling_uncertainty":uncertainty(lane,tier,means["central"],fmean(v["se_bound"] for v in parts)),
                          "raw_screen":results(screens).get((who,variant,tier,lane)),
                          "named_witness_status":"certified-conditional" if yes else "tested-below-threshold" if confirmed else x["status"],
                          "new_witness_required":x["pending"],"levels":parts}
    return {"identity":who,"tier":tier,"variant":variant,"shelf":"printed manuscript","environment":environment,
            "target_environment":"standard XMM; sourced equipment is priced separately","lanes":result}


def score_coordinates(reader,identity,variant,level,environment,team,*,build_dir=None):
    from .reference import load
    from .query import NeedsReplay
    from .store import identity_id
    if team not in ("mixed","bard") or environment not in ("standard","setting"):raise ValueError((team,environment))
    if reader.overlay and reader.overlay.delta:raise NeedsReplay("a changed manuscript requires the corresponding build-specific receipt")
    parent=Path(reader.db.execute("PRAGMA database_list").fetchone()[2]).parent
    folder=Path(build_dir) if build_dir is not None else parent
    if not (folder/RESULTS).is_file():raise NeedsReplay((identity,variant,"named build physics not released"))
    with closing(connection(folder/RESULTS)) as results:
        from .named_defender import current
        rows={r["lane"]:dict(r) for r in results.execute("SELECT lane,result,source_card,payload FROM lane WHERE identity=? AND variant=? AND level=?",
                    (identity,variant,level)) if current(results,identity,variant,level,r["lane"],r["source_card"],r["result"])}
    if set(rows)!=set(LANES):raise NeedsReplay((identity,variant,level,sorted(set(LANES)-rows.keys())))
    if build_dir is not None:
        from .named_cards import card
        from .store import digest
        signature=digest(card(parent,identity,level,variant))
        if any(r["source_card"]!=signature for r in rows.values()):raise NeedsReplay(("different printed character inputs",identity,variant,level))
    bard=identity_id(reader.db,"Bard")
    if reader.overlay:other=reader.overlay.person(bard,level)
    else:other={r["lane"]:dict(r) for r in reader.db.execute("SELECT c.lane,p.* FROM personal p JOIN cell c ON c.id=p.cell WHERE c.who=? AND c.level=?",(bard,level))}
    spend,windows,pair,ref=load(reader.db);names={v:k for k,v in CN.items()};t=1+(level>=5)+(level>=11)+(level>=17)
    column=int(team=="bard");values={};ans=[]
    for lane in LANES:
        r=rows[lane]
        v=unpack(r["payload"])
        for view in ("N","own"):
            subject=v[view]["attributed"];b=other[lane]
            val=pair(subject/100,ref(level,lane),float(b[view.lower()])/100)[column];values[lane,view]=val
            f=spend[names[lane][-2:]];f=f if view=="own" else 1-f
            ans.append(dict(term_id=f"damage.common.{lane}.{view}",group="damage",lane=lane,view=view,environment=environment,team=team,
                            raw_seat_pp=val,default_weight=.05/6*f,status="signed named character",
                            evidence={"identity":identity,"variant":variant,"source_card":r["source_card"],"subject":r["result"],"bard":b["proof"],
                                      "subject_hp_pct":subject,"bard_hp_pct":b[view.lower()],"replacement_hp_pct":100*ref(level,lane)}))
    for i,(name,paid,site) in enumerate(windows[t-1]):
        l=CN[name];view="own" if paid else "N";r=rows[l]
        ans.append(dict(term_id=f"damage.tier.{t}.{i}",group="damage",lane=l,view=view,environment=environment,team=team,
                        raw_seat_pp=values[l,view],default_weight=.05/8,status="signed named character",
                        evidence={"identity":identity,"variant":variant,"window":i,"site":site,"source_card":r["source_card"],
                                  "subject":r["result"],"scene_fraction":0,"scope":"the same XMM damage window; the manuscript's equipment is costed before evaluation"}))
    return ans
