"""Replay individual route hypotheses without editing any signed observation or engine."""

from __future__ import annotations

import argparse
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
import csv, gzip, json, math, shutil, subprocess, sys, tempfile
import os, sqlite3
from types import SimpleNamespace
from functools import cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from strength.function import FunctionStore
from strength.function.core import packed, sha
from strength.function.replay import packet, options, envelope
from strength.function.scene_remeasure import paid_arms
from strength.function.kernel import materialize
from strength.function.official_plans import apply as apply_plan
from strength.release import hydrate
from strength.storage import PUBLIC, atomic_bytes

EDITION = "v2.41.4-strength-7d59715616171aff"
SCOPE = PUBLIC / "score-tables" / EDITION
TEMP = ROOT / "tmp" / "function-route-audit-20261205"


def inputs():
    return hydrate(
        patterns=(
            "function.sqlite3",
            "function-current.sqlite3",
            "function-l??.sqlite3",
            "baseline.sqlite3",
            "score-basis.sqlite3",
        ),
        version=EDITION,
    )


def instruments(path, variant):
    """The only writes are in a private temporary copy of a materialized program."""

    def edit(name, old, new):
        if (
            name.endswith("jobs.mjs")
            and variant in ("dex", "expert")
            and ("teamhit" not in old or variant != "expert")
        ):
            return
        if name.endswith("actions.mjs") and variant not in ("font", "enhance"):
            return
        p = path / name
        text = p.read_text("utf8")
        if text.count(old) != 1:
            raise ValueError((name, old[:80], text.count(old)))
        p.write_text(text.replace(old, new), "utf8", newline="\n")

    driver = "function_vector_driver.mjs"
    edit(driver, "spec={...supplied,...job};", "spec={...supplied,...job};world.audit=spec.audit;")
    trial = "tier-adventure-days/trial/"
    jobs = "tier-adventure-days/field-trial/jobs.mjs"
    high = trial + "high.mjs"
    edit(
        high,
        "function icecrown(d){",
        """function auditDex(d,a,harm){
  const c=a.p.cls,lv=a.p.level;
  const ready=a.hp>0&&!a.dead&&!a.special?.incapacitated&&!a.incapacitated;
  const use=ready&&d.w.audit==='dex';
  const advantage=use&&c==='Barbarian'&&lv>=2;
  if(advantage)d.w.sceneCount?.('danger');
  let ok=barbsTest(a,d.r,20,a.p.save[1],advantage?1:0);
  if(use&&!ok&&c==='Fighter'&&lv>=9){
    const cap=1+Number(lv>=13)+Number(lv>=17);
    if((a.special.auditIndomitable??0)<cap){
      a.special.auditIndomitable=(a.special.auditIndomitable??0)+1;d.w.sceneCount?.('indomitable');
      ok=barbsTest(a,d.r,20,a.p.save[1]+lv);
    }
  }
  if(use&&lv>=7&&['Monk','Rogue','Expert Sidekick','Gunslinger'].includes(c)){
    d.w.sceneCount?.('evasion');d.w.sceneCount?.('prevented',ok?Math.floor(harm/2):harm-Math.floor(harm/2));
    return ok?0:Math.floor(harm/2);
  }
  return ok?Math.floor(harm/2):harm;
}
function icecrown(d){""",
    )
    edit(
        high,
        "a.hit(barbsTest(a,day.r,20,a.p.save[1])?Math.floor(dam/2):dam,day.r);",
        "a.hit(auditDex(day,a,dam),day.r);",
    )
    edit(
        high,
        "target.hit(barbsTest(target,d.r,20,target.p.save[1])?Math.floor(dam/2):dam,d.r);",
        "target.hit(auditDex(d,target,dam),d.r);",
    )
    edit(
        jobs,
        "const rank=scales(t,[1,3,5,8]);const pay=cast(d,'Dispel Magic');",
        """const rank=scales(t,[1,3,5,8]);
    if(d.w.audit==='upcast'&&t===3){
      const low=a.can('Dispel Magic'), high=a.can('Dispel Magic',rank);
      if(low&&low[1]<rank&&high?.[0]==='slot'&&high[1]>=rank){
        if(!a.pay('Dispel Magic',high))throw Error('dispel budget');
        d.w.sceneCount?.('slot'+high[1]);return 1;
      }
    }
    const pay=cast(d,'Dispel Magic');""",
    )
    edit(
        jobs,
        "const swim=()=>p.flags.terrain?.includes('swim')",
        """const swim=()=>{
      if(d.w.audit==='roving'&&p.cls==='Ranger'&&p.level>=6&&p.speed>=40){
        d.w.sceneCount?.('roving');return true;
      }
      return p.flags.terrain?.includes('swim')""",
    )
    edit(jobs, "||!!cast(d,'Air Bubble');", "||!!cast(d,'Air Bubble');};")
    edit(
        jobs,
        "const starting=missing,maximum=2*missing;",
        """const starting=missing,maximum=2*missing;
  if(d.w.audit==='lay'&&p.cls==='Paladin'&&a.lay&&c){
    // Adopt the exact group-healer positions. From 0 to -45 to 0 to 45.
    let x=0,restored=0;
    for(const dest of [-45,0,45]){
      fresh(d);
      if(!a.bonus||!a.lay||p.speed*2+5<Math.abs(dest-x))break;
      const amount=Math.min(a.lay,missing);a.lay-=amount;a.bonus=false;x=dest;
      d.w.sceneCount?.('dash');d.w.sceneCount?.('lay');d.w.sceneCount?.('hp',amount);
      restored+=amount;
    }
    return restored/(3*missing);
  }""",
    )
    edit(
        jobs,
        "if(!c&&p.flags.teamhit?.length)edge=true;",
        """if(!c&&p.flags.teamhit?.length)edge=true;
    if(d.w.audit==='expert'&&!c&&p.cls==='Expert Sidekick'&&p.level>=6&&a.bonus&&dist<=p.speed+30){
      a.bonus=false;edge=true;d.w.sceneCount?.('help');
      if(p.level>=11){plus+=dice.sum(p.level>=20?2:1,6);d.w.sceneCount?.('inspiring');}
    }""",
    )
    edit(
        jobs,
        "if(r===0&&a.hp<p.hp/3){const before=a.bonus",
        """if(r===0&&d.w.audit==='wind'&&p.cls==='Fighter'&&a.wind&&a.bonus&&a.hp<p.hp){
        a.wind--;a.bonus=false;const gain=Math.min(p.hp-a.hp,d.r.die(10)+p.level);
        a.hp+=gain;d.w.sceneCount?.('wind');d.w.sceneCount?.('hp',gain);
    }
    if(r===0&&a.hp<p.hp/3){const before=a.bonus""",
    )
    # Bonus-action aid must be available before the test. Only change one new
    # route at a time. An existing source of advantage is not stacked.
    edit(
        trial + "actions.mjs",
        "let inspiration=0,portent=0;",
        """if(this.w.audit==='enhance'&&before&&s==='Persuasion'&&edge===0){
      const support=ids.find(j=>this.party[j].hp>0&&!this.party[j].con&&
       !this.party[j].rageOn&&this.party[j].can('Enhance Ability')?.[0]==='slot');
      if(support!==undefined){
        const caster=this.party[support],cost=caster.can('Enhance Ability');
        if(!caster.pay('Enhance Ability',cost))throw Error('ability budget');
        this.w.sceneCount?.('enhance'+cost[1]);edge++;
      }
    }
    let inspiration=0,portent=0;""",
    )
    edit(
        trial + "actions.mjs",
        "if(total<dc&&inspiration)total+=d.die(inspiration);",
        """if(this.w.audit==='font'&&!inspiration&&before&&dc>floor+mod+boost){
      const singer=ids.find(j=>j!==i&&this.party[j].p.cls==='Bard'&&this.party[j].p.level>=5&&
        this.party[j].hp>0&&this.party[j].inspire===0&&this.party[j].bonus&&this.party[j].slots.some(v=>v>0));
      if(singer!==undefined){
        const bard=this.party[singer],slot=bard.slots.findIndex(v=>v>0);
        bard.slots[slot]--;bard.bonus=false;inspiration=bard.p.inspire;
        this.w.sceneCount?.('font'+(slot+1));
      }
    }
    if(total<dc&&inspiration)total+=d.die(inspiration);""",
    )


def init():
    global store
    store = FunctionStore(PUBLIC / "local" / EDITION)


@cache
def mobility_program():
    from strength.resources.cold_cards import modules
    from strength.function.source_programs import register

    os.environ["DND5R_SOURCE_ONLY_ROSTER"] = "1"
    modules()
    with sqlite3.connect(":memory:") as db:
        db.execute("CREATE TABLE executable(id,filename,sha256,compressed,PRIMARY KEY(id,filename))")
        register(db, "mobility")
        return materialize(SimpleNamespace(meta=db, scene_revision=True), "mobility")


def cases():
    roster = list(csv.DictReader((SCOPE / "本职.csv").open(encoding="utf-8-sig")))
    for row in roster:
        k = row["身份"]
        cap = int(row["截止等级"])
        if k == "Artificer":
            continue
        if cap >= 14:
            yield k, 14, "upcast", [(8, 1)]
    for k in (
        "Barbarian",
        "Rogue",
        "Monk",
        "Fighter",
        "base:Expert Sidekick/TCE",
        "base:Gunslinger/ValdaGunslinger",
    ):
        yield k, 18, "dex", [15, 18]
    for k in ("Cleric", "Druid", "Sorcerer", "Wizard"):
        yield k, 18, "enhance", [16]
    for k in ("Cleric", "Druid", "Sorcerer", "Wizard"):
        yield k, 9, "enhance", [7]
    yield "Bard", 9, "font", [7, 9]
    for l in (5, 6, 7, 8, 9, 10):
        yield "Ranger", l, "roving", [(12, 1), (14, 0)]
    for l in (5, 11, 14, 17, 20):
        yield "Paladin", l, "lay", [(11, 1)]
    for l in (5, 10, 14, 17):
        yield "base:Expert Sidekick/TCE", l, "expert", [(9, 0)]
    for l in (5, 9, 14, 18):
        yield "Fighter", l, "wind", [(6, 0), (6, 1)]


def measure(task):
    from strength.function.rules import BANNERS

    k, l, variant, indices = task
    co = store._cohort(k, l)
    day = isinstance(indices[0], int)
    n = 512 if co else 2048
    opt = options(envelope({}))
    if k.startswith("Warlord/") and k.endswith("/KT-CLL"):
        opt["flags"] = set(BANNERS)
    taskname = "day." + str(indices[0]) if day else "field.%s.%s" % indices[0]
    label, spec = packet(
        store,
        k,
        l,
        "standard",
        "mixed",
        opt,
        task=taskname,
        samples=n,
        screen=48 if co else 160 if day else 128,
        trace_samples=0,
        cohort=co,
    )
    ds, fs, _ = store._data(co, k, l, "standard", 2)
    shares = {"candidate": 1}
    if not co and k + "@paid-drops" in store.names:
        if (
            variant == "roving"
            or day
            and any(spec["world"]["cards"][i]["briefing"] == "可过夜准备" for i in indices)
        ):
            # Keep the additional overnight choices separate as well.
            shares = full_arms(k, l, spec)
        else:
            shares = paid_arms(store, k, l, spec)
    if spec.get("official_day_preparation") and day:
        spec = apply_plan(spec, spec["official_day_preparation"])
    jobs = []
    prior = []
    for i in indices:
        if day:
            for team in (0, 1):
                for rep, seed in enumerate((870251, 431887 if co else 1208749)):
                    jobs.append(
                        dict(
                            task=i,
                            days=[i],
                            team=("mixed", "bard")[team],
                            seed=seed,
                            train=913991 if co and rep else 290117,
                        )
                    )
                    prior.append(ds[i, team, rep]["success"])
        else:
            for rep, seed in enumerate((1512201, 8804107)):
                jobs.append(dict(task=i[0], branch=i[1], seed=seed, train=492713))
                prior.append(fs[*i, 0]["ab"[rep]])
    spec.update(jobs=[dict(j, audit=mode) for mode in ("original", variant) for j in jobs], seats=list(shares))
    if k.startswith(("base:Gunslinger/", "base:Expert Sidekick/")) and variant in ("dex", "expert"):
        root = mobility_program()
        from parity_residual_choices import fix_raw

        for index, body in enumerate(spec["profiles"]):
            if body["cls"] not in ("Gunslinger", "Expert Sidekick"):
                continue
            if body["cls"] == "Gunslinger":
                body["publication"].update(residual=True, residualEvasion=True)
            spec["profiles"][index] = fix_raw(body)
    else:
        root = materialize(store, label)
    with tempfile.TemporaryDirectory(dir=TEMP) as folder:
        work = Path(folder)
        shutil.copytree(root, work, dirs_exist_ok=True)
        instruments(work, variant)
        result = subprocess.run(
            ["node", str(work / "function_vector_driver.mjs")], input=packed(spec).encode(), capture_output=True
        )
        if result.returncode:
            raise RuntimeError(result.stderr.decode()[-1600:])
        data = json.loads(result.stdout)
    rows = []
    for i, j in enumerate(jobs):
        arms = [data[a]["seats"] for a in (i, i + len(jobs))]
        u, v = [math.fsum(m * q[seat]["mean"][0] for seat, m in shares.items()) for q in arms]
        costs = Counter()
        for seat, m in shares.items():
            for name, count in arms[1][seat]["costs"].items():
                costs[name] += m * count
        rows.append(dict(job=j, signed=prior[i], before=u, after=v, costs=dict(costs), arms=arms))
    return dict(
        key=k, level=l, variant=variant, engine=root.name, cohort=co, samples=n, shares=shares, rows=rows
    )


def full_arms(k, l, spec):
    shares = paid_arms(store, k, l, spec)
    _, other = packet(
        store,
        k + "@paid-drops",
        l,
        "standard",
        "mixed",
        options(envelope({})),
        task="day.7",
        cohort=0,
        trace_samples=0,
    )
    ix = {packed(v): i for i, v in enumerate(spec["profiles"])}
    weight = shares["paid"]
    for w in (2, 3):
        for stock in range(4):
            keys = {
                tuple(ix[packed(other["profiles"][j])] for j in ids): mass
                for ids, mass in other["families"]["candidate"][w][stock]
            }
            base = []
            for ids, p0 in spec["families"]["candidate"][w][stock]:
                pr = (p0 - weight * keys.get(tuple(ids), 0)) / (1 - weight)
                if pr > 1e-10:
                    base.append([ids, pr])
            assert abs(sum(x[1] for x in base) - 1) < 1e-9
            spec["families"]["base"][w][stock] = base
            spec["families"]["paid"][w][stock] = [[list(ids), m] for ids, m in keys.items()]
    return shares


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--only", default="")
    args = parser.parse_args()
    inputs()
    TEMP.mkdir(exist_ok=True, parents=True)
    batch = [q for q in cases() if not args.only or q[2] == args.only]
    with ProcessPoolExecutor(args.workers, initializer=init) as pool:
        results = []
        for q in pool.map(measure, batch):
            print(
                q["key"],
                q["level"],
                q["variant"],
                max(abs(r["before"] - r["signed"]) for r in q["rows"]),
                flush=True,
            )
            results.append(q)
    record = dict(edition=EDITION, source=sha(Path(__file__)), results=results)
    body = gzip.compress(packed(record).encode(), mtime=0)
    if not args.only and all(abs(r["before"] - r["signed"]) < 1e-8 for q in results for r in q["rows"]):
        atomic_bytes(HERE / "probes.json.gz", body)
    else:
        atomic_bytes(TEMP / ("diagnostic-" + args.only + ".json.gz"), body)


if __name__ == "__main__":
    main()
