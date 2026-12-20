"""New decisions before the split. Full opening set, not a sample of later losses."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import cordon_reserve as option
from .chain_catalog import read, require
from .cove_eye_edition import install
from .validation import digest, encode, verify_bundle

trial = option.trial
seal = option.link.seal
PLANS = ("rite", "pray", "bare", "wave", "funded", "signal")
HERE = Path(__file__).parent


def edition(base):
    files = seal.files(option.link.version(base))
    cfg = json.loads(files["workshop.json"])
    for i in (224, 269):
        key = f"/spell/{i}"
        ref = read("spells/spells-xphb.json", key)
        cfg["rules"][ref["name"]] = {
            "ref": "5etools-src/data/spells/spells-xphb.json#" + key,
            "row": ref,
            "sha256": digest(ref),
        }
    files["workshop.json"] = encode(cfg)
    install(
        files,
        "workshop.mjs",
        [
            ("import {travel}", "import {face as musterRoll} from './outpost_gate.mjs';\nimport {travel}"),
            (
                "zone:'prior',lastLongRestFinished:null,",
                """zone:'prior',lastLongRestFinished:null,
       ...(id==='warlock'?{cunningHistory:{usedSinceLastLongRest:false,sourceRef:'project:4D-available-at-staging'}}:{}),""",
            ),
            ("  const enclose=()=>", (HERE / "cordon_muster.js.inc").read_text() + "  const enclose=()=>"),
            ("adapters:[early,", "adapters:[...riteEntry.adapters,...fieldAid,early,"),
            (
                "return {enclose,",
                "return {startRite,finishRite,prep:()=>structuredClone(prepLedger),enclose,",
            ),
        ],
    )
    return seal.seal(base.parent, files)


def driver(out):
    files = seal.files(option.driver(out).parent)
    install(
        files,
        "driver.mjs",
        [
            (
                "    if(ally.hp && ally.prepared.has('Mass Heal') && h.party.actors.some(k=>k.actor.hp*2<=k.actor.p.hp)){",
                """    const crisis=!!ally.hp && h.party.actors.some(k=>k.actor.hp*2<=k.actor.p.hp);
    const prayer=['pray','bare'].includes(q.muster);
    if(crisis && q.who==='Cleric' && prayer){
       h.begin('cleric');act('cleric',q.muster==='pray'?'pray':'pray-save',2);h.end();
    }else if(crisis && ally.prepared.has('Mass Heal')){""",
            ),
            (
                "    log.recovered=state(h);",
                """    if(crisis && q.who==='Ref' && (prayer||q.muster==='wave')){
       h.begin('wizard');
       act('wizard',prayer?(q.muster==='pray'?'copy-pray':'copy-save'):'copy-wave',prayer?2:5);
       h.end();
    }
    log.recovered=state(h);""",
            ),
            ("mark('11b-clear');", "mark('11b-clear');if(q.muster==='rite')h.startRite();"),
            (
                "  prefix.search=inspected;",
                "  if(q.muster==='rite')h.finishRite();\n  prefix.muster=h.prep();\n  prefix.search=inspected;",
            ),
        ],
    )
    return seal.seal(out, files) / "driver.mjs"


def run(base, work, out, n, plans, limit=None):
    require(
        not out.exists() and all(not v.resolve().is_relative_to(ROOT.resolve()) for v in (base, work, out)),
        "external folders",
    )
    require(plans and set(plans) <= set(PLANS), "unregistered")
    out.mkdir()
    program = driver(out)
    print("driver", program.parent.name, flush=True)
    for who, origin in trial.parent.entry.actors(base).items():
        actor = edition(origin)
        for plan in plans:
            if who == "Cleric" and plan == "wave":
                continue
            qs = []
            from .recontact_early import questions

            for gate in ("now", "one"):
                qs.extend(
                    {
                        **q,
                        "pursuit": "search",
                        "volley": "spells",
                        "evade": True,
                        "returnAt": {"signal": "call", "funded": "save"}.get(plan, "plain"),
                        "muster": "rite" if plan in ("funded", "signal") else plan,
                        "reserve": plan in ("funded", "signal"),
                    }
                    for q in questions(who, gate)
                )
            rows = trial.execute(program, actor, qs[:limit], n)
            file = who + "-" + plan
            (out / (file + ".json.gz")).write_bytes(gzip.compress(encode(rows), mtime=0))
            print(file, len(rows), digest(rows), flush=True)
        verify_bundle(actor, actor.name)
    verify_bundle(program.parent, program.parent.name)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), int(sys.argv[4]), sys.argv[5:])
