"""Resolve the aftermath of contact inside a study. No standing up on stabilization alone."""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import court_audit, court_report, handoff_door
from . import court_company as parent
from .captive_report import data
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .live_pilot import sha
from .validation import digest, encode

BOOK = "book/book-xphb.json"
SOURCE = "/bookData/0/data/1/entries/17/entries/9/entries/5"
PUBLIC = court_report.PUBLIC / "recovery.json"


def files_at(prev):
    require(prev.name == court_report.PROGRAMS["company"], "wrong escort")
    files = opened(prev)
    text = read(BOOK, SOURCE)
    require(text["name"] == "Stabilizing a Character", "no stabilization")
    files["medicine.json"] = encode(text)
    change(
        files,
        "doomvault.mjs",
        [
            (
                "  adapters.push(mutation('read-quarter'",
                """  const canGiveAid=id=>id==='wizard'&&!!roomOf(id)&&at('cleric')===at(id)&&able(id)&&
      handFree(id)&&body('cleric').hp===0&&!body('cleric').stable&&!body('cleric').dead;
  ordinary('study-first-aid',ref('Help'),o=>channel(o.actorId,'main')&&canGiveAid(o.actorId)?[{target:'cleric'}]:[],ctx=>{
    need(canGiveAid(ctx.actorId),'no opportunity');
    const die=lane('stabilize',ctx.actorId,'cleric').die(20),a=body(ctx.actorId);
    const modifier=a.p.mod.Medicine-2*a.exhaust;
    need(Number.isSafeInteger(modifier),'missing Medicine');
    return yes([],{die,modifier,stable:die+modifier>=10});
  },(ctx,{payload})=>{
    const a=body('cleric');
    if(payload.stable){
       a.stable=true;a.successes=0;a.failures=0;awaiting.delete('cleric');deathDue.delete('cleric');
    }
    notes('first-aid',{actor:ctx.actorId,target:'cleric',point:at('cleric'),...payload});
  });
  adapters.push(mutation('read-quarter'""",
            ),
        ],
    )
    change(
        files,
        "doomvault_approach.mjs",
        [
            (
                "    waitingHere:pcIds.",
                """    companionHere:id==='wizard'&&at(id).startsWith('shelf-')&&at('cleric')===at(id)
         ?body('cleric').dead?'lost':body('cleric').hp>0?'awake':body('cleric').stable?'stable':'needs aid':null,
    waitingHere:pcIds.""",
            )
        ],
    )
    change(
        files,
        "doomvault_approach_policy.mjs",
        [
            (
                "        const retry=get().attempts.find(is('read-quarter',{door}));",
                """        if(get().visible.companionHere==='needs aid'){
          // A new action is not a new round for the dying ally. Let the
          // current roster and the casualty clock advance on their own cadence.
          for(let tries=0;tries<5&&get().visible.companionHere==='needs aid'&&peaceful();tries++){
            select(p,id,'study-first-aid');
          }
        }
        if(get().visible.companionHere==='lost')return 'fallen escort';
        if(get().visible.companionHere==='stable'){
          const since=p.result().at;
          while(get().visible.companionHere==='stable'&&peaceful()&&p.result().at<since+14400&&p.result().at<28790)p.waitRound();
          if(get().visible.companionHere!=='awake'||!peaceful())return 'unresolved escort';
        }
        if(get().visible.companionHere==='awake'&&p.view('cleric').visible.prone)select(p,'cleric','stand');
        const retry=get().attempts.find(is('read-quarter',{door}));""",
            )
        ],
    )
    return files


def driver():
    s = parent.driver()
    require(s.count("return {q,patrol,") == 1, "wrong observer")
    return s.replace(
        "return {q,patrol,",
        """const treatment=r.history.filter(e=>['first-aid','stable-recovery'].includes(e.kind)&&['wizard','cleric'].includes(e.actor));
 const aidTurns=audit.filter(e=>e.type==='completion'&&e.adapterId==='study-first-aid').map(e=>[e.at,e.actorId,e.channel,e.declaration.target]);
 return {q,treatment,aidTurns,patrol,""",
    )


def cases():
    seen = set()
    for row in data(court_report.PUBLIC / "replays.csv.gz"):
        if row["group"] != "company":
            continue
        x = json.loads(row["payload"])
        if x["q"]["company"] != "pair":
            continue
        candidate = x["stop"] == "study still unsafe"
        if candidate or x["q"]["policy"] not in seen:
            yield x
            if not candidate:
                seen.add(x["q"]["policy"])


def build(root):
    return seal(root / "vault", files_at(parent.build(root)))


def proof(old, v):
    require(
        v["q"] == old["q"]
        and v["rankEligible"] is False
        and v["driver"] == digest(driver()),
        "wrong case",
    )
    court_audit.check(v)
    if old["stop"] != "study still unsafe":
        require(
            all(
                v[k] == old[k]
                for k in (
                    "proof",
                    "actors",
                    "halted",
                    "passed",
                    "care",
                    "at",
                    "final",
                    "activity",
                )
            ),
            "unaffected history",
        )
        return
    require(
        old["decision"] == v["decision"]
        and old["patrol"] == v["patrol"]
        and old["salvos"] == v["salvos"][: len(old["salvos"])]
        and old["care"] == v["care"][: len(old["care"])],
        "changed fight",
    )
    current = next(t for t in old["final"] if t["id"] == "cleric")
    require(
        current["hp"] == 0
        and current["at"] == old["final"][0]["at"]
        and current["at"].startswith("shelf-"),
        "wrong casualty",
    )
    checks = [e for e in v["treatment"] if e["kind"] == "first-aid"]
    require(
        [[e["at"], "wizard", "main", "cleric"] for e in checks] == v["aidTurns"]
        and all(
            e["stable"] == (e["die"] + e["modifier"] >= 10)
            and e["point"] == current["at"]
            and e["at"] >= old["at"]
            for e in checks
        ),
        "free stabilization",
    )
    if current["dead"]:
        require(
            not checks and v["final"][1]["dead"] and not v["passed"], "unpaid revival"
        )
    if v["passed"]:
        wakes = [
            e
            for e in v["treatment"]
            if e["kind"] == "stable-recovery" and e["actor"] == "cleric"
        ]
        require(
            wakes
            and wakes[-1]["amount"] == 1
            and wakes[-1]["at"] <= v["start"]["at"]
            and v["final"][1]["hp"] > 0,
            "no actual recovery",
        )


def pins():
    return dict(
        version="court-aftercare-1",
        rankEligible=False,
        scoresWritten=False,
        code=sha(Path(__file__).read_bytes()),
        parent=sha((court_report.PUBLIC / "evidence.json").read_bytes()),
        source=digest(read(BOOK, SOURCE)),
        script=digest(driver()),
    )


def verify(path=PUBLIC):
    d = json.loads(path.read_bytes())
    rows = d.pop("rows")
    require(d == pins(), "new authority")
    for old, row in zip(cases(), rows, strict=True):
        v = row["record"]
        require(row["stamp"] == digest(v), "wrong certificate")
        proof(old, v)
    return rows


def publish(root, out):
    require(
        not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve())
        and not out.exists(),
        "external",
    )
    ver = build(root)
    rows = []
    for old in cases():
        raw = (root / "recovery" / (digest(old["q"]) + ".json")).read_bytes()
        v = json.loads(raw)
        require(
            v["code"] == ver.name
            and encode(v) == raw
            and b"/tmp/" not in raw
            and b"/home/" not in raw,
            "unverified packet",
        )
        proof(old, v)
        rows.append(dict(stamp=digest(v), record=v))
    out.write_bytes(encode(pins() | dict(rows=rows)) + b"\n")
    print(len(verify(out)))


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    elif sys.argv[1] == "publish":
        publish(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        root = Path(sys.argv[1])
        handoff_door.execute(
            root,
            int(sys.argv[2]),
            build(root),
            driver(),
            "recovery",
            [v["q"] for v in cases()],
        )
