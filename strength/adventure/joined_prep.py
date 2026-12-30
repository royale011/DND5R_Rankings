"""A known mission after rest. Price the spells already selected, without another preparation."""

import argparse
import json
from pathlib import Path

from . import joined_trials as engine
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha
from .validation import digest

ORDERS = {
    "plain": (False, 0, False),
    "coat": (True, 0, False),
    "aid": (False, 2, False),
    "greater": (False, 5, False),
    "ward": (False, 0, True),
    "layered": (True, 5, True),
    "swift": (True, 5, True),
}


def schedule(pilot=False):
    for q in engine.schedule(pilot):
        if q["variant"] != "follow":
            continue
        for option, (armor, rank, ward) in ORDERS.items():
            yield {
                **q,
                "variant": option,
                "request": {
                    **q["request"],
                    "protect": ward,
                    "boost": rank,
                    "armor": armor,
                    "blink": option == "swift",
                },
            }


def scripts():
    files = engine.scripts()
    k = "aftermath_crown_probe.mjs"
    install(files, k, [("    begin,", "    begin,prelude:h.camp,")])
    return files


def bind(base):
    files = engine.native.files(base)
    install(
        files,
        "adventure/rescue_camp.mjs",
        [
            (
                "if (spell === 'Death Ward') assert.equal(handle.frost.space.distance(id, 'Wizard'), 5);",
                """if(spell==='Death Ward')assert.equal(id,'Cleric');
      if(spell==='Aid')for(const t of ['Cleric','Warlock','Rogue'])
        assert.ok(t===id||handle.frost.visible(id,t,30));""",
            ),
            (
                " : ['Wizard'];",
                " : spell==='Aid'?['Cleric','Warlock','Rogue']:['Cleric'];",
            ),
            (
                "        assert.equal(spell, 'Death Ward');",
                """        if(spell==='Aid'){
          const extra=5*(rank-1);
          state.aid={at:ctx.now,expires:ctx.now+28800,extra,patients:recipients.map(t=>{
            const a=actor(t).actor, before=[a.hp,a.p.hp];
            assert.ok(a.hp>0&&handle.frost.space.distance(id,t)<=30);
            a.p.hp+=extra;a.hp+=extra;
            return [t,handle.frost.space.distance(id,t),...before,a.hp,a.p.hp];
          })};
          return;
        }
        assert.equal(spell, 'Death Ward');""",
            ),
            (
                "    state.entry = session.now;",
                """    assert.ok(!options.night&&!options.ward&&session.now===0);
    const mage=actor('Wizard').actor;
    state.initial=party.actors.map(m=>[m.id,m.actor.p.hp,m.actor.p.ac]);
    for(const [at,actorId] of [[0,'Wizard'],[6,'Cleric'],[12,'Cleric']]){
      session.scheduleOwnTurn({at,actorId,sourceRef:'XPHB:23#YourTurn'});
    }
    session.advanceTo(0);
    if(options.armor){
      const [quote]=session.quotes('Wizard',{adapterId:'self-mage-armor'});
      assert.ok(quote&&quote.cost.slotRank===1);
      const key=session.start(quote);session.advanceTo(6);
      assert.ok(session.audit().some(e=>e.actionId===key&&e.type==='completion'));
      state.armor=[key,session.now,mage.p.ac,mage.slots[0]];
    }else session.advanceTo(6);
    const ordained=actor('Cleric').identity==='Cleric';
    if(options.boost&&ordained)assert.ok(perform('Cleric','Aid',options.boost));else session.advanceTo(12);
    if(options.protect&&ordained)assert.ok(perform('Cleric','Death Ward',4));else session.advanceTo(18);
    assert.equal(session.now,18);
    state.turns=party.actors.slice(0,2).map(m=>session.lastOwnTurn(m.id));
    state.entry = session.now;""",
            ),
            (
                "if (state.ward) actor('Wizard').actor.special.f2Ward = state.ward;",
                "if(state.ward)actor('Cleric').actor.special.f2Ward=state.ward;",
            ),
        ],
    )
    install(
        files,
        "adventure/rescue_epilogue.mjs",
        [
            (
                "    plan = { id, target, kind, willing };",
                """    if(['Wizard','Cleric'].includes(id)){
       h.session.scheduleOwnTurn({at:h.session.now,actorId:id,sourceRef:'XPHB:23#YourTurn'});
       h.session.advanceTo(h.session.now);
    }
    plan = { id, target, kind, willing };""",
            ),
        ],
    )
    return engine.native.seal(base.parent, files)


def build(root):
    return {k: bind(p) for k, p in engine.build(root).items()}


def proof():
    refs = {}
    for lang in ("src", "cn"):
        src = ROOT / f"5etools-{lang}/data"
        briefing = json.loads((src / "adventure/adventure-icc.json").read_bytes())[
            "adventureData"
        ][0]["data"][4]["entries"][3]
        spells = json.loads((src / "spells/spells-xphb.json").read_bytes())["spell"]
        require(
            briefing["id"] == "0b8"
            and [spells[i].get("ENG_name", spells[i]["name"]) for i in (1, 91, 216)]
            == ["Aid", "Death Ward", "Mage Armor"],
            "unverified briefing",
        )
        refs[lang] = [digest(briefing), *[digest(spells[i]) for i in (1, 91, 216)]]
    return refs


def label(pilot=False):
    return {
        "rankEligible": False,
        "source": engine.label(False),
        "rules": proof(),
        "pilot": pilot,
        "records": digest(list(schedule(pilot))),
        "branch": sha((HERE / "joined_prep.py").read_bytes()),
        "scripts": {k: sha(b) for k, b in scripts().items()},
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    engine.runner.execute(
        a.out.resolve(),
        a.workers,
        "4A",
        label(a.pilot),
        scripts(),
        build,
        lambda: schedule(a.pilot),
        engine.base.parent.key,
    )
