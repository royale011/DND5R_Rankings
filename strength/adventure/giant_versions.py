"""Same two sorties and real locator. Keep the original route as a control."""

import json
import sys
from collections import defaultdict
from fractions import Fraction
from pathlib import Path

from strength.adventure import formation_march as march
from strength.adventure import formation_metrics as metrics
from strength.adventure import monster_editions as mm
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode, verify_bundle
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/giant-versions-20261227"
MODULE = HERE / "giant_hands.mjs"
TURN = "adventure/steading_turns.mjs"
LABEL = "adventure/steading-binding.json"
CHILDREN = ("reach", "MM", "XMM")
PARENTS = (
    # The route without a briefing, its two-exit control, and the later
    # guide, physical relay and witness version. Apply to complete versions.
    "9494f3c13e74a69753789d132a30d92b923ff2e918a9612c1810ec6112031248",
    "ed55dedb79c54081d84007d873b8e7c9865f3516420990635f962ee2a956c903",
    "17eae17f09401316e3ce16d3fdd7903e5905ce1eaddd340821f9b700ebf7fac7",
)


def binding(raw, kind):
    doc = json.loads(raw)
    require(kind in CHILDREN, "unknown comparison")
    doc["manual"] = kind
    require(
        set(doc["models"])
        == {"Ogre", "Hill Giant", "Dire Wolf", "Warhorse", "Commoner"},
        "check actors",
    )
    if kind != "XMM":
        return encode(doc)
    location = "5etools-src/data/bestiary/bestiary-xmm.json"
    expected = sha((ROOT / location).read_bytes())
    for k, m in doc["models"].items():
        t = mm.ordinary(k, "XMM", source="MM", variant=False)
        ix = list(mm.book("XMM")).index(t["name"].casefold())
        pointer = f"/monster/{ix}"
        ref = location + "#" + pointer
        require(
            m["source"] == "MM" and m["size"] in t["size"] and type(t["ac"][0]) is int,
            "different size or defense",
        )
        m.update(
            source="XMM",
            sourceRef=ref,
            hp=t["hp"]["average"],
            ac=t["ac"][0],
            strength=t["str"],
            init=mm.modifier(t),
            passive=t["passive"],
            speed=t["speed"]["walk"],
            save=[
                int(t.get("save", {}).get(n, (t[n] - 10) // 2))
                for n in ("str", "dex", "con", "int", "wis", "cha")
            ],
            immune=t.get("immune", []),
            resist=t.get("resist", []),
        )
        doc["refs"]["bestiary-xmm:" + k] = {
            "objectSha256": digest(t),
            "path": location,
            "pointer": pointer,
            "sha256": expected,
            "sourceId": ref,
            "visibility": "public",
        }
        del doc["refs"]["bestiary-mm:" + k]
    require(
        [x["name"] for x in mm.book("XMM")["hill giant"]["action"]]
        == ["Multiattack", "Tree Club", "Trash Lob"],
        "new monster actions",
    )
    return encode(doc)


def apply(root, parent, kind):
    require(parent.name in PARENTS, "changed program")
    f = opened(parent)
    f[LABEL] = binding(f[LABEL], kind)
    f["adventure/giant_hands.mjs"] = MODULE.read_bytes()
    install(
        f,
        "adventure/steading.mjs",
        [("steading:{edition,clock", "steading:{seed,edition,clock")],
    )
    f[TURN] = (
        b"import {arsenal,plan as selectStrike,condition,poisoned,finish as endPoison} from './giant_hands.mjs';\n"
        + f[TURN]
    )
    install(
        f,
        TURN,
        [
            (
                "steadingRegistry(day,roster,{edition,clock",
                "steadingRegistry(day,roster,{seed,edition,clock",
            ),
            (
                "  r.e={m,hp:m.hp",
                """  if(kind==='Hill Giant'||kind==='Ogre')r.reserve=arsenal(data.manual,id,seed,kind==='Hill Giant');
  r.e={m,hp:m.hp""",
            ),
            (
                "name:'Javelin',held:false,quantity:1",
                "name:'Javelin',held:false,quantity:r.reserve",
            ),
            (
                "if(a.kind==='Ogre'&&distance(a.xy,b.xy)<=60)",
                "if((a.kind==='Ogre'||a.kind==='Dire Wolf'&&data.manual==='XMM')&&distance(a.xy,b.xy)<=60)",
            ),
            (
                """  const dist=reachDistance(r,target),huge=r.kind==='Hill Giant';let ranged=dist>(huge?10:5),javelin=r.items.find(x=>x.name==='Javelin'&&x.quantity>0);
  if(ranged&&(!javelin||dist>120))return false;
  if(!ranged&&!r.items.some(x=>x.name==='Greatclub'&&x.held))return false;""",
                """  const selected=selectStrike(r,target,data.manual,opportunity);
  if(!selected)return false;
  const {dist,ranged}=selected,huge=r.kind==='Hill Giant',javelin=r.items.find(x=>x.name==='Javelin'&&x.quantity>0);""",
            ),
            (
                "ranged&&dist>30||target.dodge&&seenAttacker",
                """selected.long||target.dodge&&seenAttacker||
   ranged&&pcs.some(other=>able(other.actor)&&!hypnotized(other)&&near(other,r)&&visible(other,r))""",
            ),
            (
                "  if(ranged){need(r.items.filter",
                """  if(ranged){
   need(r.reserve>0,'empty reserve');
   if(Number.isFinite(r.reserve))r.reserve--;
   if(huge)need(r.items.filter(x=>x.held).length<2,'no hand to throw');
  }
  if(ranged&&!huge){need(r.items.filter""",
            ),
            (
                "day.r.sum((huge?3:2)*(q.critical||target.actor.hp===0&&dist<=5?2:1),ranged?6:8)",
                "day.r.sum(selected.dice*(q.critical||target.actor.hp===0&&dist<=5?2:1),selected.die)",
            ),
            (
                "note({action:ranged?'Javelin':'Greatclub',id:r.id",
                "note({action:selected.name,id:r.id",
            ),
            (
                "if(raw)damage(target,raw,{type:ranged?'piercing':'bludgeoning',critical:q.critical||target.actor.hp===0&&dist<=5,cause:r.id});return true;",
                """if(raw)damage(target,raw,{type:ranged&&!huge?'piercing':'bludgeoning',critical:q.critical||target.actor.hp===0&&dist<=5,cause:r.id});
  if(q.hit&&!target.actor.dead)condition(selected.name,target,note,round);
  return true;""",
            ),
            (
                "const dis=r.actor.prone||!rapier",
                "const dis=poisoned(r)||r.actor.prone||!rapier",
            ),
            (
                "const faces=[d.die(20)],adv=!!a.p.adv[skill];if(adv)faces.push(d.die(20));const face=Math.max(...faces)",
                """const faces=[d.die(20)],adv=Number(!!a.p.adv[skill])-Number(poisoned(r));if(adv)faces.push(d.die(20));const face=adv<0?Math.min(...faces):Math.max(...faces)""",
            ),
            (
                "if(!forced&&(!able(r.actor)||r.sleep||hypnotized(r)))return 0;",
                "if(!forced&&(!able(r.actor)||r.actor.prone||r.sleep||hypnotized(r)))return 0;",
            ),
            (
                "if(!forced&&!able(r.actor)||gaps.size)break;",
                "if(!forced&&(!able(r.actor)||r.actor.prone)||gaps.size)break;",
            ),
            (
                "const p=pcs[frame.boundary.index];p.aim=false;",
                "const p=pcs[frame.boundary.index];endPoison(p,note);p.aim=false;",
            ),
            (
                " function npcTurn(_,e){",
                """ function engage(r,t,choice){
  const label=choice.count===2?'Multiattack':'Attack';
  own(r,label,ref(r.kind),()=>{
   for(let i=0;i<choice.count&&able(t.actor);i++)if(!weapon(r,t))break;
  });
 }
 function npcTurn(_,e){""",
            ),
            (
                "own(r,'Multiattack',ref('Hill Giant'),()=>{for(let i=0;i<2&&able(target.actor);i++)weapon(r,target);});",
                "const pick=selectStrike(r,target,data.manual);if(pick)engage(r,target,pick);",
            ),
            (
                """if(gap(r,target)<= (r.kind==='Hill Giant'?10:120))own(r,r.kind==='Hill Giant'?'Multiattack':'Attack',ref(r.kind),()=>{for(let j=0;j<(r.kind==='Hill Giant'?2:1)&&able(target.actor);j++)weapon(r,target);});""",
                """const option=selectStrike(r,target,data.manual);
   if(option)engage(r,target,option);""",
            ),
        ],
    )
    return seal(root, f)


def driver():
    before = march.script()
    anchor = " Object.assign(summary,{sent,receipt:"
    require(before.count(anchor) == 1, "unknown runner")
    return before.replace(
        anchor,
        """ const tally={}, measured=[];
 for(const x of t.referee.registry.history){
   tally[x.action]=(tally[x.action]??0)+1;
   if(['Tree Club','Rock','Trash Lob','Greatclub','Javelin'].includes(x.action)){
    const giant=x.id.includes('hill');
    const max=x.action==='Javelin'?120:['Trash Lob','Rock'].includes(x.action)?240:giant?10:5;
    assert.ok(x.range<=max+1e-8);
    measured.push([x.at,x.action,x.range,x.damage,x.target]);
   }
 }
 Object.assign(summary,{tally,measured,sent,receipt:""",
    )


PAST = ROOT / "docs/work-notes/formation-20261223/receipts.csv.gz"


def jobs():
    # Repeat the two exit layouts on the same untipped intercept plan.
    return [q for q in march.assignments() if "map" not in q]


def setup(work):
    require(not work.resolve().is_relative_to(ROOT.resolve()), "outside")
    work.mkdir(parents=True, exist_ok=True)
    src = work / "original"
    src.mkdir(exist_ok=True)
    if not (work / "baseline").is_file():
        base = Path(march.second.prepare(src, "3A")[1])
        path = march.revise(src, base)
        require(path.name == PARENTS[0], "unmatched approach")
        (work / "baseline").write_text(str(path))
    parent = Path((work / "baseline").read_text())
    require(parent.name == PARENTS[0], "unmatched address")
    units = {kind: apply(work, parent, kind) for kind in CHILDREN}
    code = work / "test.mjs"
    if not code.is_file():
        code.write_text(driver())
    require(code.read_text() == driver(), "different program")
    return units, code


def run(work, n):
    require(1 <= n <= 16, "worker limit")
    units, code = setup(work)
    names = []
    pending = []
    out = work / "observations"
    out.mkdir(exist_ok=True)
    for q in jobs():
        for kind in CHILDREN:
            folder = units[kind]
            key = digest([folder.name, driver(), q])
            dest = out / (key + ".json")
            names.append((kind, q, dest))
            if dest.exists():
                continue
            pending.append(
                Job(
                    key,
                    [
                        "node",
                        "--v8-pool-size=1",
                        str(code),
                        "3A",
                        str(folder),
                        json.dumps(q),
                    ],
                    timeout=1000,
                    env={"UV_THREADPOOL_SIZE": "1", "CONTACT_CONTROL": "continue"},
                )
            )
    for j in range(0, len(pending), n):
        errors = []
        for result in run_jobs(pending[j : j + n], n):
            if (
                result.exitcode
                or result.error
                or result.timed_out
                or result.stdout_truncated
            ):
                errors.append(
                    (
                        result.key,
                        result.error,
                        result.stderr.decode(errors="replace")[-440:],
                    )
                )
                continue
            raw = json.loads(result.stdout)
            require(not raw["rankEligible"], "invalid status")
            (out / (result.key + ".json")).write_bytes(encode(raw))
        print("saved", len(list(out.glob("*.json"))), "of", len(names), flush=True)
        require(not errors, str(errors[:1]))
    records = []
    for kind, q, dest in names:
        row = json.loads(dest.read_bytes())
        require(row["q"] == q, "different assignment")
        records.append((kind, row))
    for path in units.values():
        verify_bundle(path, path.name)
    return records, {k: p.name for k, p in units.items()}


def reference():
    rows = {}
    for item in data(PAST):
        if item["folder"] != "march":
            continue
        k = json.loads(item["record"])
        if "map" in k["q"]:
            continue
        require(
            item["key"] == digest(k["q"])
            and k["program"] == PARENTS[0]
            and k["runner"] == digest(march.script())
            and item["stamp"] == digest(k)
            and k["rankEligible"] is False,
            "unmatched program",
        )
        rows[item["key"]] = k
    require(
        set(rows) == {digest(q) for q in jobs()} and len(rows) == 16, "missing trace"
    )
    return rows


def order(old, t, kind):
    raw = old["prefix"]["ledger"]
    metrics.check_order(old["q"], "post", raw)
    (a,) = raw
    (x,) = t["prefix"]["ledger"]
    require(
        a["draws"] == x["draws"] and len(x["rolls"]) == 26, "changed initiative dice"
    )
    values = [[i, j] for i, j in a["order"] if i < 4]
    for i, (before, after) in enumerate(zip(a["rolls"], x["rolls"], strict=True)):
        add = mm.modifier(
            mm.ordinary(
                before[2], "XMM" if kind == "XMM" else "MM", source="MM", variant=False
            )
        )
        require(after == before[:-1] + [add], "drift in posting or initiative")
        values.append([i + 16, after[4] + add])
    require(
        sorted(values, key=lambda u: (-u[1], u[0])) == x["order"], "incorrect sequence"
    )


def assess(kind, t):
    x = t["summary"]
    q = t["q"]
    check = metrics.road(x)
    done = int(check["first"] == "halted") + int(check["second"] == "halted")
    later = int(check["first"] == "unresolved") + int(check["second"] == "unresolved")
    require(
        not t["rankEligible"] and q["arm"] == "post" and not q.get("map"),
        "unknown control",
    )
    low = 45 * done + 10 * check["receipt"]
    high = (
        low
        + 45 * later
        + 10 * int(not check["receipt"] and bool(x["alive"]) and check["dead"] < 4)
    )
    require(0 <= low <= high <= 100, "range")
    tally = x.get("tally", {})
    attacks = x.get("measured", [])
    if kind != "record":
        for _, name, dist, damage, _ in attacks:
            require(
                name in ("Javelin", "Greatclub", "Tree Club", "Trash Lob", "Rock")
                and damage >= 0
                and dist >= 0,
                "invalid strike",
            )
            require(
                not (
                    kind == "XMM"
                    and name == "Rock"
                    or kind != "XMM"
                    and name in ("Trash Lob", "Tree Club")
                ),
                "other edition",
            )
        require(
            len(attacks)
            == sum(
                tally.get(n, 0)
                for n in ("Javelin", "Greatclub", "Tree Club", "Trash Lob", "Rock")
            ),
            "missing attack",
        )
    count = lambda k: tally.get(k, 0) if kind != "record" else None
    return {
        "version": kind,
        "seed": q["seed"],
        "window": q["window"],
        "batch": q["part"],
        **check,
        "low": low,
        "high": high,
        "zero": sum(v[1] == 0 for v in x["actors"]),
        "stock": sum(sum(v[4]) for v in x["actors"]),
        "throws": count("Trash Lob"),
        "rocks": count("Rock"),
        "javelins": count("Javelin"),
        "tree": count("Tree Club"),
        "club": count("Greatclub"),
        "poison": count("poisoned"),
        "prone": count("knocked-prone"),
        "seal": digest(x),
        "rankEligible": False,
    }


def tables(records):
    original = reference()
    measured = {}
    for kind, t in records:
        key = digest(t["q"])
        require(kind in CHILDREN and (kind, key) not in measured, "unexpected sample")
        order(original[key], t, kind)
        measured[kind, key] = t
    rows = []
    groups = defaultdict(list)
    for key, old in original.items():
        for kind in ("record", *CHILDREN):
            row = assess(kind, old if kind == "record" else measured[kind, key])
            rows.append(row)
            for batch in (row["batch"], "both"):
                groups[kind, row["window"], batch].append(row)
    out = []
    for (kind, window, batch), team in sorted(groups.items()):
        n = len(team)
        require(n == (8 if batch == "both" else 4), "missing opening")
        out.append(
            {
                "version": kind,
                "window": window,
                "batch": batch,
                "n": n,
                **{
                    field: sum(t[field] for t in team)
                    if team[0][field] is not None
                    else None
                    for field in (
                        "both",
                        "receipt",
                        "dead",
                        "zero",
                        "stock",
                        "throws",
                        "rocks",
                        "javelins",
                        "tree",
                        "club",
                        "poison",
                        "prone",
                    )
                },
                "low": Fraction(sum(t["low"] for t in team), n),
                "high": Fraction(sum(t["high"] for t in team), n),
                "rankEligible": False,
            }
        )
    return {"sorties": rows, "summary": out}


def build(out=None, work=None, workers=1):
    meta = {
        "program": sha(Path(__file__).read_bytes()),
        "launcher": digest(driver()),
        "weapons": sha(MODULE.read_bytes()),
        "prior": sha(PAST.read_bytes()),
        "resolver": sha(Path(mm.__file__).read_bytes()),
        "rankEligible": False,
        "stats": {
            k: digest(mm.ordinary(k, "XMM", source="MM", variant=False))
            for k in ("Commoner", "Warhorse", "Ogre", "Hill Giant", "Dire Wolf")
        },
    }
    if out is None:
        reference()
        saved = json.loads((PUBLIC / "evidence.json").read_bytes())
        files = saved.pop("files")
        require(
            set(saved.pop("units")) == set(CHILDREN) and meta == saved,
            "updated field conditions",
        )
        for (n, length, h), (expected, count) in zip(
            files, (("sorties.csv", 64), ("summary.csv", 24)), strict=True
        ):
            require(
                n == expected
                and length == count
                and h == sha((PUBLIC / n).read_bytes())
                and len(data(PUBLIC / n)) == count,
                "different summary",
            )
        return
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and work is not None,
        "external output",
    )
    records, units = run(work, workers)
    meta["units"] = units
    tab = tables(records)
    out.mkdir()
    meta["files"] = [save(out, k, rows) for k, rows in tab.items()]
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["files"])


if __name__ == "__main__":
    if len(sys.argv) == 1:
        build()
    else:
        build(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
