"""After the 11a volley, continue on the live sheets only while the barrier holds."""

import argparse
import json
from pathlib import Path

from . import pursuit_report as prior
from . import pursuit_support as support
from . import shelter_trials as core
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import ROOT, write
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
LAB = core.LAB
SUBJECTS = core.SUBJECTS[:2]


def child(parent):
    files = LAB.base.files(parent)
    cfg = json.loads(files["workshop.json"])
    obj = core.prior.field.burden_sheets.read("spells/spells-xphb.json")["spell"][373]
    require(obj["name"] == "Wall of Force" and obj["source"] == "XPHB", "wall changed")
    cfg["rules"][obj["name"]] = {
        "ref": "5etools-src/data/spells/spells-xphb.json#/spell/373",
        "row": obj,
        "sha256": digest(obj),
    }
    files["workshop.json"] = encode(cfg)
    install(
        files,
        "workshop.mjs",
        [
            (
                "  const veil=cast(",
                (HERE / "shelter_screen.js.inc").read_text() + "  const veil=cast(",
            ),
            ("adapters:[partyHop,", "adapters:[seal,mend,copyHeal,partyHop,"),
            ("return {collect,where,", "return {enclose,collect,where,"),
        ],
    )
    return LAB.base.seal(parent.parent, files)


def driver():
    files = support.driver()
    install(
        files,
        "driver.mjs",
        [
            (
                "    const v=unopened('skulls-in-11a');\n    v.observation.volley={pre,log,after:state(h)};\n    return v;",
                "    return {pre,log,after:state(h)};",
            ),
            (
                "  const before=start(h);",
                (HERE / "shelter_skulls.js.inc").read_text()
                + "  const before=start(h);",
            ),
            (
                "if(prefix.alert?.silence){",
                "if(prefix.alert?.silence&&!prefix.alert.silence.end){",
            ),
            (
                "    const pad=h.where()[id];",
                """    if(q.openCover && prefix.response && id==='wizard' && t.round===q.hold &&
       h.player.view(id).observation.visible.room==='13' && m(id).actor.con==='Wall of Force'){
      assert.ok(spend(find('life-dodge')));h.end();return;
    }
    const pad=h.where()[id];""",
            ),
            ("    if(q.investigate){", "    if(q.investigate&&!prefix.response){"),
            (
                """        h.spendShots(20-arrows);
        prefix.arrows=arrows;prefix.enemies=enemies;
        return salvo();""",
                """        const block=screen(a);
        if(block){
          h.spendShots(20-arrows);
          prefix.arrows=arrows;prefix.enemies=enemies;
          return unopened(block);
        }""",
            ),
            (
                "  prefix.doors.push([now(),'11a-south','open']);",
                "  prefix.doors.push([now(),'11a-south',prefix.response?'already-open':'open']);",
            ),
            (
                "  const begin=start(h);",
                """  if(prefix.response){
    const witness=prefix.response;
    assert.ok(now()<witness.until && m('wizard').actor.con==='Wall of Force');
    witness.start=now();witness.left=witness.until-now();
  }
  const begin=start(h);""",
            ),
            (
                "  for (let i = 0; i < 80; i++) {",
                """  const wallHolds=()=>m('wizard').actor.con==='Wall of Force'&&now()<prefix.response.until;
  for (let i = 0; i < 80; i++) {""",
            ),
            (
                "    if (t.kind === 'ended') break;",
                """    if(prefix.response&&!wallHolds()){
      // Stop at the first loss, even if a later projected turn would
      // have been favourable. Do not authorize any post-loss movement.
      const live=h.result();
      prefix.response.loss={at:live.at,initiative:t.id??null,world:live.world.status,
        disabledAt:live.withdrawal.workshopDisabledAt,positions:h.where(),orders,
        payments:live.payments.map(e=>[e.id,e.actor,e.at,e.cost.slotRank,e.cost.spell]),
        passage:live.turnLog.filter(e=>e.type==='enemy-turn'||e.type==='shield-response')};
      return unopened('wall-lost');
    }
    if (t.kind === 'ended') break;""",
            ),
            (
                "  observation.sites=h.where();",
                """  if(prefix.response)prefix.response.untilCheck=r.at;
  observation.sites=h.where();""",
            ),
        ],
    )
    return files


def schedule():
    for who in SUBJECTS:
        for alarm in ("clash", "normal", "hush"):
            yield who, "two", "pair", alarm
        yield who, "two", "linked", "clash"
        yield who, "two", "pair", "evade"


def sample(*key, n=core.prior.field.N):
    who, gate, method, opt = key
    earlier = "clash" if opt == "evade" else opt
    return [
        {**q, "compact": True, "openCover": opt == "evade"}
        for q in support.sample(who, gate, method, earlier, n=n)
    ]


def run(root, out, workers=1, pilot=False):
    require(
        not out.exists()
        and not root.is_relative_to(ROOT)
        and not out.is_relative_to(ROOT),
        "outside only",
    )
    out.mkdir(parents=True)
    cfg = json.loads((root / "entry/complete.json").read_bytes())
    sealed = json.loads((prior.PUBLIC / "manifest.json").read_bytes())["extra"][
        "versions"
    ]
    dr = LAB.base.seal(out, driver()) / "driver.mjs"
    versions = {}
    for who in SUBJECTS:
        base = root / "all/bases/workshop_exit" / cfg["actors"][who]
        verify_bundle(base, base.name)
        parent = support.version(base)
        require(parent.name == sealed[who], "different book")
        versions[who] = child(parent)
    records = []
    for key in schedule():
        qs = sample(*key, n=3 if pilot else core.prior.field.N)
        rows = core.prior.field.execute(dr, versions[key[0]], qs, workers)
        name = "-".join(key)
        write(out / (name + ".jsonl"), LAB.stone_days.lines(rows))
        records.append([name, digest(rows)])
        print(name, len(rows), sum("goal" in r for r in rows), flush=True)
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
    opt = p.parse_args()
    run(opt.root.resolve(), opt.out.resolve(), opt.workers, opt.pilot)
