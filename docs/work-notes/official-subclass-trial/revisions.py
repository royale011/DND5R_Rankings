"""锁定实际计算输入，后续可按来源身份复用相同测算。"""
import hashlib,json
from functools import lru_cache
from sourcebook import HERE,BASE,PARTS,SUBS,ROOT,stable,read,CLASSES,all_features
from registry import RULES,MODES,EXTRA_SPELLS,EXPANDED_PICKS,THIRDS,SAVANTS

@lru_cache(None)
def common_sources(cls):
    h=hashlib.sha256();data=ROOT/"5etools-src/data"
    for p in [data/"class"/("class-"+cls.lower()+".json"),data/"items.json",data/"magicvariants.json",data/"feats.json",
              data/"bestiary/bestiary-xmm.json",*sorted((data/"spells").glob("*.json"))]:
        h.update(p.name.encode());h.update(p.read_bytes())
    baseline=[(r["Tier"],r["分项"],r["替补达成%"],r["整卡达成%"],r["实值"]) for r in read(BASE/"base-scores.csv")
              if r["职业"]==CLASSES[cls] and r["单位"]=="缺口补足分"]
    h.update(stable(baseline).encode())
    return h.digest()

@lru_cache(None)
def party_source(cls):
    from days import DAYS
    fields=("Tier","队伍","战斗权重%","起始剩余槽方案","日程","整队%","同队替补%")
    rows=[tuple(r[f] for f in fields) for r in read(BASE/"seat-days.csv")
          if r["职业"]==CLASSES[cls] and r["装备"]=="中心" and r["日程"] in DAYS]
    return stable(sorted(rows)).encode()

@lru_cache(None)
def fingerprint(key,kind):
    s=SUBS[key]
    common=["actor.py","sourcebook.py","trial.py","specialty.py","extra_cases.py","revisions.py"]
    if kind=="aspects":common+=["assess.py"]
    else:common+=["seat_batches.py","door_actions.py"]
    base=["common.py","cards.py","combat.py","mechanics.py","panels.py","corpus.py","gear.py"]
    if kind=="days":
        base+=["days.py","day_damage.py"]
        if s.cls=="Artificer":base.append("elemental_gates.py")
    h=hashlib.sha256()
    for f in [*(HERE/n for n in common),*(BASE/n for n in base),
              ROOT/"docs/work-notes/functional-pilot/recon.py",ROOT/"docs/work-notes/functional-pilot/recon_cards.py",
              ROOT/"dpr/resource_matrix/subclasses/adoption.py"]:
        h.update(f.read_bytes())
    h.update(common_sources(s.cls))
    if kind=="days":h.update(party_source(s.cls))
    h.update(stable([s.record,all_features(key),RULES[key],MODES[key],EXTRA_SPELLS[key],EXPANDED_PICKS.get(key),THIRDS.get(key),SAVANTS.get(key)]).encode())
    return h.hexdigest()

def receipt(key,kind):
    return PARTS/SUBS[key].cls/(hashlib.sha256(key.encode()).hexdigest()[:12]+"-"+kind+".json")
def current(key,kind):
    p=receipt(key,kind)
    if not p.is_file():return False
    doc=json.loads(p.read_text("utf-8"))
    return doc.get("model")==fingerprint(key,kind) and all((p.parent/n).exists() and
        hashlib.sha256((p.parent/n).read_bytes()).hexdigest()==v for n,v in doc["outputs"].items())
def complete(key,kind):
    p=receipt(key,kind);stem=p.name.split("-")[0]
    suffixes=("aspects","checks","witnesses") if kind=="aspects" else ("days","decisions","level-days")
    files=[p.parent/(stem+"-"+s+".csv") for s in suffixes]
    p.write_text(json.dumps({"identity":key,"model":fingerprint(key,kind),"outputs":{f.name:hashlib.sha256(f.read_bytes()).hexdigest() for f in files}},indent=2),"utf-8")
