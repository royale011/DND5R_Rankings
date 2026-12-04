"""Battle Smith manuscript: price the actual command, reach and on-hit daily pool together."""
from contextlib import contextmanager
from dataclasses import replace

from .store import digest


SUFFIX="：魔法装备武器平台"
OFFICIAL="Artificer/Battle Smith/EFA"
REVISION="EFA Steel Defender 40 ft plus 5-ft reach; Arcane Jolt shares one on-hit pool, doubles dice on a critical, odd uses across two fights"


def revision(who,level,lane):
    if not who.endswith(SUFFIX) or level<3:return None
    if level>=5 and lane.startswith("close"):
        return digest((REVISION,"actual melee weapon, printed smites, one command and one eligible first-turn Action Surge/2"))
    # A changed burst action also changes the alternative paid for an area spell.
    return digest(REVISION) if lane.startswith("ranged") else None


def current(db,who,variant,level,lane,card,result):
    needed=revision(who,level,lane)
    if not needed:return True
    if not db.execute("SELECT 1 FROM sqlite_master WHERE name='lane_rule'").fetchone():return False
    return bool(db.execute("SELECT 1 FROM lane_rule WHERE identity=? AND variant=? AND level=? AND lane=? AND source_card=? AND result=? AND rule=?",
                           (who,variant,level,lane,card,result,needed)).fetchone())


def valid_lanes(db,who,variant,level,proof):
    rows=db.execute("SELECT lane,result FROM lane WHERE identity=? AND variant=? AND level=? AND source_card=?",(who,variant,level,proof))
    return {lane for lane,result in rows if current(db,who,variant,level,lane,proof,result)}


def defender(e):return bool(e.get("classCompanion") and e.get("pet"))


def positions(r,lane):
    if not lane.startswith("ranged") or r.reach<60 or not any(defender(e) for line in r.turns for e in line):return [r]
    # Far starts 60 ft away. From its owner's position the companion cannot
    # Rend this turn. It can finish the first move and reach on its next turn.
    far=[list(row) if i else [e for e in row if not defender(e)] for i,row in enumerate(r.turns)]
    note="60尺开战，守卫首轮移动40尺并保留动作，次轮可接近至5尺。主人每次指挥撕扯仍占附赠动作。"
    old=r.name
    if "［长投］" in old:return [r.variant(turns=far,reach=60,ledger=r.ledger+note)]
    return [r.variant(name=old+"［近投］",reach=45),r.variant(name=old+"［长投］",turns=far,reach=60,ledger=r.ledger+note)]


def smites(sheet,lane):
    from dpr.resource_matrix.model import attack,dice
    from dpr.resource_matrix.subclasses.shining_smite import Weapons,_core
    from extension_damage_weapons import rider
    from .named_rotations import route
    from .named_weapons import event
    if not lane.startswith("close") or "Shining Smite" not in sheet.known:return []
    raw=sheet.raw;weapon=sheet.printed_weapons[True];art=raw["levels"]["Artificer"]
    if weapon["name"]!="Rapier" or art<5:return []
    strike=event(sheet,True);number=raw["action_economy"]["weapon_attacks_per_Attack"]
    rend=attack(dice(1,8),2+sheet.stat("int"),raw["spellcasting"]["Artificer"]["attack"],
                pet=True,deployedActor=True,classCompanion=True,ownTurn=True)
    gear=Weapons("原稿普通细剑与钢铁守卫","细剑与盾",5,(strike,)*number,(rend,),True)
    turns=3 if lane.endswith("sustained") else 1;out=[]
    surge_options=(False,True) if raw["resource_pools"].get("action_surge",{}).get("short",0) else (False,)
    for spend in (0,1):
        pool=sheet.budget(turns==3 or not spend);legal=[rank for rank in pool if rank>=2]
        if not legal:continue
        for rank in sorted({min(legal),max(legal)}):
            for mode in ("保留附赠","守卫替一击"):
                for surge in surge_options:
                    tr=_core("Artificer",art,gear,rank,turns,mode,(),"cold")
                    if surge:tr[0]=_core("Artificer",art,replace(gear,attacks=gear.attacks*2),rank,1,mode,(),"cold")[0]
                    out.append(route(sheet,"原稿细剑／闪耀斩／"+mode+f"／{rank}环"+("／首轮动作如潮" if surge else ""),tr,5,
                               spend=max(spend,int(surge)),conc=True,note="仅细剑命中可付位、附赠并照亮；即使首轮有两次攻击动作，守卫仍只有一次动作。"))
        if "Banishing Smite" not in sheet.known or not any(x>=5 for x in pool):continue
        charges=sum(x>=5 for x in pool)
        for replace_one in (False,True):
            own=rider(dict(strike,count=number-int(replace_one)),"Banishing Smite",dice(5,10),charges=charges)
            for surge in surge_options:
                rows=[[dict(own,count=own["count"]+(number if i==0 and surge else 0)),*([rend] if replace_one else [])] for i in range(turns)]
                out.append(route(sheet,"原稿细剑／放逐斩"+("／守卫替一击" if replace_one else "")+("／首轮动作如潮" if surge else ""),rows,5,
                           spend=max(spend,int(surge)),conc=True,note="实际命中后用附赠和一枚5环位；只记5d10的真实削血。若打算次轮继续同目标，先结束自己的专注使其返回。"))
    return out


def weapons(sheet,lane,base):
    if sheet.raw["subclasses"].get("Artificer")!="Battle Smith" or lane.endswith("aoe"):return base
    from dpr.resource_matrix.model import dice
    from extension_damage_weapons import rider
    art=sheet.raw["levels"].get("Artificer",0);weapon=sheet.printed_weapons[not lane.startswith("ranged")]
    uses=max(1,sheet.stat("int"));out=[]
    note="奥能震荡在本人魔法武器或钢铁守卫实际命中后支付。本人一回合共触发一次，伤害骰随该次重击加掷。"
    for r in [*base,*smites(sheet,lane)]:
        options=[r]
        if art>=9:
            for pay in (0,1):
                limit={"charges":uses if pay else uses//2}
                if not pay and uses%2:limit={"pairCharges":uses}
                def eligible(e):return defender(e) or (weapon.get("magic") and e.get("weaponType")==weapon["name"].casefold())
                if not any(eligible(e) for tr in r.turns for e in tr):continue
                turns=[[rider(e,"Arcane Jolt",dice(4 if art>=15 else 2,6),**limit) if eligible(e) else e for e in tr] for tr in r.turns]
                options.append(r.variant(name="奥能震荡／"+r.name,turns=turns,access=replace(r.access,spend=max(pay,r.access.spend)),ledger=r.ledger+note))
        for route in options:out.extend(positions(route,lane))
    return out


def official_routes(level,lane,rows):
    """Work before subsequent copies, crossbook deployments and true feat costs."""
    if level<3 or lane.endswith("aoe"):return rows
    from dpr.resource_matrix.model import dice,primary
    from extension_damage_weapons import rider
    names={r.name:r for r in rows};out=[];uses=max(1,primary(level))
    for r in rows:
        original=[r]
        if lane.startswith("ranged") and r.reach<60 and not r.access.special and not r.deploy and "［近投］" not in r.name:
            # A short original composite may combine a 120-ft spell with the
            # defender, or a 30-ft spell. Only the former can inherit a 60-ft
            # replacement. Check the source owner's actions and expense first.
            label=r.name.replace("钢铁守卫／","",1)
            if r.name=="智力魔法武器＋钢铁守卫":label="智力魔法长弓"
            other=names.get(label)
            owner=[[e for e in tr if not defender(e)] for tr in r.turns]
            if (other and other.reach>=60 and r.access==other.access and r.conc==other.conc and r.deploy==other.deploy
                    and owner==other.turns and any(defender(e) for e in r.turns[0])):
                original+=positions(r.variant(reach=60),lane)
        for q in original:
            out.append(q)
            if level<9 or "奥能震荡" in q.name:continue
            magic=("智力魔法" in q.name or "魔法武器与钢铁守卫" in q.name)
            def eligible(e):
                if e.get("kind")!="attack" or e.get("markOnly"):return False
                return defender(e) or (magic and e.get("weapon") and not e.get("pet") and not e.get("deployedActor"))
            if not any(eligible(e) for tr in q.turns for e in tr):continue
            for spend in (0,1):
                stock={"charges":uses if spend else uses//2}
                if not spend and uses%2:stock={"pairCharges":uses}
                seq=[[rider(e,"Arcane Jolt",dice(4 if level>=15 else 2,6),**stock) if eligible(e) else e for e in tr] for tr in q.turns]
                out.append(q.variant(name="同池奥能震荡／"+q.name,turns=seq,access=replace(q.access,spend=max(spend,q.access.spend)),
                    ledger=q.ledger+" 仅本人魔法武器与钢铁守卫真实命中可共同使用这一个池；本回合只买一次，重击加掷附伤。"))
    return out


@contextmanager
def official_source(who):
    if who!=OFFICIAL:
        yield;return
    from dpr.resource_matrix.subclasses.hybrid_classes import FAMILIES
    from unittest.mock import patch
    base,notes=FAMILIES["Artificer"]
    def apply(spec,level,lane,rows):
        original=base(spec,level,lane,rows)
        return official_routes(level,lane,original) if spec.key==who else original
    with patch.dict(FAMILIES,{"Artificer":(apply,notes)}):yield


def controls(source_dir,workspace):
    from contextlib import closing
    import json
    from pathlib import Path
    import subprocess
    from .handoff import atomic
    from .named_cards import PERSONAL_ARCHIVE
    from .named_weapons import NamedSheet,native_weapon
    from .sampler import Sampler
    from .store import ROOT,LANES,connection,file_sha,legacy_imports,unpack
    legacy_imports()
    from dpr.resource_matrix import engine
    from dpr.resource_matrix.model import targets
    root=Path(source_dir);work=Path(workspace)
    with closing(connection(root/PERSONAL_ARCHIVE)) as db:
        source=[NamedSheet(unpack(x[0])) for x in db.execute("SELECT card FROM build WHERE id LIKE ? ORDER BY level",("%"+SUFFIX,))]
    assert len(source)==20
    scope=[];checked=0;paid_smite_routes=0
    for s in source:
        for lane in LANES:
            raw=native_weapon(s,lane);options=weapons(s,lane,raw)
            for r in options:
                if r.reach>=60 and lane.startswith("ranged") and any(defender(e) for e in r.turns[0]):
                    raise ValueError(("60-foot opener cannot use a 40-foot move and Rend",s.lv,lane,r.name))
                if "原稿细剑／" in r.name:
                    assert lane.startswith("close") and r.conc and s.raw["levels"]["Artificer"]>=5
                    assert not any(e.get("weaponType")=="hand crossbow" for tr in r.turns for e in tr)
                    if "守卫替一击" in r.name:
                        for i,tr in enumerate(r.turns):
                            expected=s.person.attacks*(1+int(i==0 and "首轮动作如潮" in r.name))-1
                            assert sum(e.get("count",1) for e in tr if e.get("weaponType")=="rapier")==expected
                            assert sum(defender(e) for e in tr)==1
                    paid_smite_routes+=1
                for line in r.turns:
                    for e in line:
                        for x in e.get("onceBonus",[]):
                            if x.get("key")!="Arcane Jolt":continue
                            assert s.raw["levels"].get("Artificer",0)>=9 and x.get("crit",True) and not x.get("eachHit")
                            assert x["dice"][0][0]==(4 if s.raw["levels"]["Artificer"]>=15 else 2)
                            assert defender(e) or s.printed_weapons[not lane.startswith("ranged")].get("magic")
                checked+=1
            scope.append([s.lv,lane,len(raw),len(options)])
    pairs=[]
    for s in (source[2],source[10],source[19]):
        with Sampler(work,"named",s.cls,s.lv,local_only=True) as roll:
            for lane in ("ranged_burst","ranged_sustained"):
                opts=weapons(s,lane,native_weapon(s,lane));jolt=s.raw["levels"]["Artificer"]>=9
                a=next(r for r in opts if "［近投］" in r.name and r.access.spend==0 and ("奥能震荡" in r.name)==jolt)
                b=next(r for r in opts if r.name==a.name.replace("［近投］","［长投］") and r.access==a.access)
                assert any(defender(e) for e in a.turns[0]) and not any(defender(e) for e in b.turns[0])
                if lane.endswith("sustained"):assert all(any(defender(e) for e in line) for line in b.turns[1:])
                common=targets()[s.lv,lane];jobs=[engine.route_job(s.cls,s.lv,lane,r,common) for r in (a,b)]
                values=roll(jobs,8192,engine.SEED);pairs.append({"level":s.lv,"lane":lane,
                       "target":common,"trials":8192,"seed":engine.SEED,"physical":roll.physics,"20ft":values[0],"60ft":values[1],
                       "source_card":digest(s.raw),"actions":[[r.name,r.reach,digest(r.turns)] for r in (a,b)]})
    martial=ROOT/"dpr/resource_matrix/subclasses/martial_events.mjs"
    js="""import {prepareRiders,attackRiders} from MODULE;
const e={bonuses:prepareRiders({onceBonus:[{key:'Arcane Jolt',dice:[[4,6,1]],pairCharges:5}]},(p,m=1)=>({roll:()=>p[0][0]*m}))};
function spend(roll,crit){const charges={},out=[];for(let j=0;j<4;j++){const ctx={used:new Set(),charges,crit,random:()=>roll};out.push([attackRiders(e,ctx),attackRiders(e,ctx)]);}return out;}
process.stdout.write(JSON.stringify([spend(.1,true),spend(.9,true),spend(.9,false)]));"""
    result=json.loads(subprocess.check_output(["node","--input-type=module","-e",js.replace("MODULE",json.dumps(martial.as_uri()))]))
    assert result==[[[8,0],[8,0],[8,0],[0,0]],[[8,0],[8,0],[0,0],[0,0]],[[4,0],[4,0],[0,0],[0,0]]]
    evidence={"rule":digest(REVISION),"subject":source[0].key,"source_level_card_checks":scope,"route_checks":checked,"paid_rapier_smite_routes":paid_smite_routes,
              "raw_endpoint_pairs":pairs,"source_rules":["Steel Defender (EFA), Speed and Force-Empowered Rend","Battle Smith (EFA), Arcane Jolt and Improved Defender","Critical Hit (XPHB)"],
              "sampler_columns":["raw HP per turn","effective HP per turn","all targets defeated probability","effective HP standard error","deployment raw HP if present","deployment effective HP if present"],
              "two_body_same_turn_control":{"module_sha256":file_sha(martial),"dice_units_and_expenditure":result},
              "allocation":"both bodies share a single hit-trigger budget each turn. Odd long-rest pools split across the two normal encounters before use."}
    atomic(work/"damage-named-defender.json",json.dumps(evidence,ensure_ascii=False,indent=2).encode());return evidence


def official_comparison(folder):
    """Every published before/after; exact same-edition counterfactual only where independently recorded."""
    import csv,gzip,json
    from collections import defaultdict
    from contextlib import closing
    from math import fsum
    from pathlib import Path
    from .assignment import policy
    from .source_revision import needed,proven
    from .store import LANES,connection,file_sha,legacy_imports
    from .handoff import atomic
    from dpr.resource_matrix.rank_bands import grade
    legacy_imports()
    from official_damage_barbs_parent import asset
    root=Path(folder);parent=asset("dpr-levels.csv.gz");ed=policy()["edition"]
    with gzip.open(parent,"rt",encoding="utf-8-sig",newline="") as src:
        stored={(int(r["等级"]),r["lane"]):r for r in csv.DictReader(src) if r["身份"]==OFFICIAL}
    expected={(lv,lane) for lv in range(1,21) for lane in LANES}
    if set(stored)!=expected:raise ValueError("missing first-party predecessor measurements for the Battle Smith")
    columns=("n","own","central","unit")
    out=[];levels=defaultdict(list)
    from .defender_pairs import read as read_pairs,FILE as pair_archive
    independent=read_pairs(root)
    with closing(connection(root/"damage.sqlite3")) as db:
        rows=db.execute("""SELECT c.level,c.lane,v.* FROM identity i JOIN cell c ON i.id=c.who JOIN current_cell v ON v.cell=c.id
               WHERE i.identity=? AND i.shelf='same' AND v.edition=? ORDER BY c.level,c.lane""",(OFFICIAL,ed)).fetchall()
        for r in rows:
            lv,lane=r["level"],r["lane"];rule=needed(OFFICIAL,lv)
            if rule and not proven(db,ed,r["cell"],rule):continue
            p=stored[lv,lane];was=[float(p[k]) for k in ("N可归因%","own可归因%","查档用未舍入%","部署加权有效%")]
            new=[r[k] for k in columns];pair=None;origin=None
            if not rule:pair,origin=new,"pre-feature identical physical case"
            else:
                prev=db.execute("SELECT * FROM archived_source_cell WHERE cell=? AND edition=? AND reason=? ORDER BY rowid LIMIT 1",(r["cell"],ed,rule)).fetchone()
                if prev is not None:pair,origin=[prev[k] for k in columns],prev["proof"]
                else:
                    prev=db.execute("SELECT * FROM full WHERE cell=? AND party_verified=1",(r["cell"],)).fetchone()
                    if prev is not None:
                        pp=db.execute("SELECT n,own FROM personal WHERE cell=?",(r["cell"],)).fetchone()
                        pair,origin=[float(pp[0]),float(pp[1]),float(prev["base"]),float(prev["unit"])],prev["proof"]
            if (lv,lane) in independent:
                checked=independent[lv,lane];before=[checked['old'][k] for k in columns]
                if pair is None:pair,origin=before,"identical paid build and current rules, pre-correction defender menu; "+checked['proof']
                elif max(abs(a-b) for a,b in zip(pair,before,strict=True))>1e-10:raise ValueError(('independent Battle Smith pair disagrees',lv,lane))
            record={"level":lv,"lane":lane,"prior_published":was,"current":new,"prior_same_edition_if_available":pair,
                    "prior_same_edition_receipt":origin,"current_receipt":r["proof"]}
            out.append(record);levels[1+(lv>=5)+(lv>=11)+(lv>=17),lane].append(record)
    if len(out)!=len(expected):return {"complete":False,"signed":len(out),"required":len(expected)}
    tiers=[]
    for (tier,lane),items in sorted(levels.items()):
        name="prior_same_edition_if_available";avg=lambda k:fsum(x[k][2] for x in items)/len(items)
        old=avg("prior_published");new=avg("current");paired=avg(name) if all(x[name] for x in items) else None
        tiers.append({"tier":tier,"lane":lane,"previous_published_pct":old,"new_pct":new,"old_grade":grade(lane,old,tier),"new_grade":grade(lane,new,tier),
                      "same_edition_before_pct":paired,"directly_paired_levels":sum(x[name] is not None for x in items)})
    results={"complete":True,"identity":OFFICIAL,"edition":ed,"previous_published_sha256":file_sha(parent),"rule":digest(REVISION),
             "columns":columns,"units":"percentage points of target HP","levels":out,"tiers":tiers,
             "interpretation":"previous_published compares two releases; only nonnull same-edition pairs isolate the shared-hit and movement change."}
    if independent:results['independent_original_menus']={"file":pair_archive,"sha256":file_sha(root/pair_archive),"levels":[9,13,14,15,16]}
    atomic(root/"damage-battle-smith-delta.json",json.dumps(results,ensure_ascii=False,indent=2).encode());return results
