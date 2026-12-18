"""Pay the actual fare at a visible gathering, or stay on the previous route."""

import argparse
import json
from pathlib import Path

from . import pursuit_report
from . import pursuit_support as support
from . import pursuit_trials as prior
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
LAB = support.LAB
SUBJECTS = prior.SUBJECTS


def chapter(files):
    install(
        files,
        "workshop.mjs",
        [
            (
                "zone(id)==='11a'?'retreat-safe'",
                "['11a','border-south','border-north'].includes(zone(id))?'retreat-safe'",
            ),
            (
                "  const partyHop=cast(",
                (HERE / "shelter_pass.js.inc").read_text() + "  const partyHop=cast(",
            ),
            ("adapters:[partyHop,", "adapters:[borderCast,partyHop,"),
        ],
    )
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "  function recordLoss(",
                (HERE / "shelter_line.js.inc").read_text() + "  function recordLoss(",
            ),
            (
                "observedNorth=world().status==='awake-action-capable';",
                "observedNorth=world().status==='awake-action-capable';sawAwake=observedNorth&&able('rogue');",
            ),
            (
                "  const danger=()=>world().status",
                "  const danger=()=>!beyond('rogue')&&world().status",
            ),
            (
                "    return {sites:c.roster.map(site),",
                "    return {escaped,warning,sites:c.roster.map(site),",
            ),
            (
                "      if(firstClear===null)firstClear=clock();",
                """      if(firstClear===null)firstClear=clock();
      if(escaped && (escaped.side==='north'||(arrived('rogue')&&!danger()))){finish('sheltered');return;}""",
            ),
            (
                "const needsAid=c.roster.some",
                "const canDepart=id==='wizard'&&!!warning&&closing&&!offset&&!escaped&&c.roster.every(k=>arrived(k)&&able(k));\n    const needsAid=c.roster.some",
            ),
            ("||landing(id)||needsAid)?", "||landing(id)||canDepart||needsAid)?"),
            (
                "[...passages,SAFE,'11a','vestibule']",
                "[...passages,SAFE,'11a','vestibule','border-south','border-north']",
            ),
            (
                "    end(){turnDone();},api:",
                "    flight,recordFlight,end(id){reportDanger(id);if(escaped)need(escaped.party.every(beyond),'incomplete crossing');turnDone();},api:",
            ),
        ],
    )
    return files


def child(parent):
    return LAB.base.seal(parent.parent, chapter(LAB.base.files(parent)))


def driver():
    files = support.driver()
    install(
        files,
        "driver.mjs",
        [
            (
                "    const pad=h.where()[id];",
                """    const pad=h.where()[id];
    // The scout speaks on their own turn. No invisible room, opponent's
    // coordinates, shared HP, turn to come or scoring target are surveyed.
    if(q.shelter&&id==='wizard'&&t.round<=q.limit){
      const offer=find('border-flight',x=>x.rank===(x.target==='north'?9:8));
      if(offer && spend(offer)){h.end();return;}
    }""",
            ),
            (
                "['last-sight','north',",
                "['border-flight','scout-warning','last-sight','north',",
            ),
            (
                "  observation.final=state(h);",
                """  if(r.finishState.escaped){
    const v=r.finishState.escaped;
    const step=v.side==='north'?0:q.deploy+q.tail+20-Math.min(...v.along);
    const begin=r.at+6;
    const cost=6*Math.ceil(step/30);
    const before=observation.post.meeting;
    const check=v.side==='south'&&r.next.reason==='sheltered'&&observation.sites.rogue==='11a';
    observation.post.border={step,begin,cost,prior:before,canReturn:check};
    // The complete group changed planes together at 11a, or the southern
    // party walked back in a later, unopposed interval to clear marked pads.
    if(v.side==='north')observation.post.meeting=Math.max(...r.withdrawal.arrivals.map(a=>a.at));
    if(check)observation.post.meeting=begin+cost;
    assert.ok(!check||observation.post.meeting<v.when+28800);
  }
  observation.final=state(h);""",
            ),
        ],
    )
    return files


def schedule():
    for who in SUBJECTS:
        yield (who, "two", "pair", "step")
        yield (who, "now", "linked", "west")
    for who in SUBJECTS[:2]:
        yield (who, "one", "linked", "west")
        yield (who, "two", "pair", "reserve")
        yield (who, "now", "walk", "west")
        yield (who, "two", "pair", "east")


def sample(who, gate, method, opt, n=prior.field.N):
    return [{**v, "shelter": True} for v in support.sample(who, gate, method, opt, n)]


def run(root, out, workers=1, pilot=False, identity=False):
    if identity:
        from . import shelter_identity as scenario

        plans, make, requests = scenario.schedule, scenario.driver, scenario.sample
    else:
        plans, make, requests = schedule, driver, sample
    require(
        not out.exists()
        and not root.is_relative_to(ROOT)
        and not out.is_relative_to(ROOT),
        "external fresh folder",
    )
    out.mkdir(parents=True)
    spec = json.loads((root / "entry/complete.json").read_bytes())
    expected = json.loads((pursuit_report.PUBLIC / "manifest.json").read_bytes())[
        "extra"
    ]["versions"]
    dr = LAB.base.seal(out, make()) / "driver.mjs"
    versions = {}
    for w in SUBJECTS[:1] if pilot else SUBJECTS:
        base = root / "all/bases/workshop_exit" / spec["actors"][w]
        verify_bundle(base, base.name)
        parent = support.version(base)
        require(parent.name == expected[w], "changed sheet")
        versions[w] = child(parent)
    records = []
    for key in plans():
        if key[0] not in versions:
            continue
        actor = versions[key[0]]
        rows = prior.field.execute(
            dr, actor, requests(*key, n=2 if pilot else prior.field.N), workers
        )
        name = "-".join(key)
        write(out / (name + ".jsonl"), LAB.stone_days.lines(rows))
        records.append([name, digest(rows)])
        print(
            name,
            len(rows),
            sum(bool(b["finishState"]["escaped"]) for b in rows),
            flush=True,
        )
    for f in [dr.parent, *versions.values()]:
        verify_bundle(f, f.name)
    write(
        out / "complete.json",
        encode(
            {
                "rankEligible": False,
                "pilot": pilot,
                "driver": dr.parent.name,
                "versions": {w: f.name for w, f in versions.items()},
                "records": records,
            }
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--identity", action="store_true")
    opt = p.parse_args()
    run(opt.root.resolve(), opt.out.resolve(), opt.workers, opt.pilot, opt.identity)
