"""Append a consensual support request to the verified H6 visit.
Keep the first visit, original retreat and all preceding recovery immutable.
"""

from pathlib import Path

from strength.adventure import den_reentry_choice as choice
from strength.adventure import mouth_runs as parent
from strength.adventure.convoy_edition import change
from strength.adventure.validation import verify_bundle

HERE = Path(__file__).parent


def source(name):
    return (HERE / name).read_text()


def patch(files):
    book = parent.base.BOOK
    arena = parent.base.ARENA
    report = parent.base.cap.LOG
    files["adventure/care_request.mjs"] = source("care_request.mjs").encode()
    files[book] = (
        b"import {askForCare,answerCare,chooseBearer,resumeWithAid,dose} from './care_request.mjs';\n"
        + files[book]
    )
    files[arena] = (
        b"import {choosePatient,dose} from './care_request.mjs';\n" + files[arena]
    )
    change(
        files,
        book,
        [
            (
                "      const elapsed=startAction(id,d);\n      pause(elapsed);",
                """      const elapsed=startAction(id,d);
      if(key==='rescue-supply')record('care-reach',{id,target:d.target,elapsed,hp:actor(d.target).hp,
        ground:treating.crew.slice(),held:held(chiefBottle),time:s.now});
      pause(elapsed);
      if(key==='rescue-supply'&&lastAction(id)?.status==='failure'){
        const interrupted=actor(d.target);
        need((interrupted.hp>0||interrupted.dead)&&hasSupply(id),'invalid interruption');
        record('care-interrupted',{id,target:d.target,elapsed,hp:interrupted.hp,dead:interrupted.dead,
          held:held(chiefBottle)});
      }""",
            ),
            (
                "  const legTimes=",
                source("care_request_actions.js.inc") + "\n  const legTimes=",
            ),
            (
                "  const roomFor=i=>15*free(i)-worn(i)-10",
                "  const roomFor=i=>15*free(i)-worn(i)-10-(held('chief-draught')===i?0.5:0)",
            ),
            (choice.ACTION, source("care_request_talk.js.inc")),
            (
                "              if(attempt('heal'))continue;",
                "              if(attempt('rescue-supply')||patient.dead||patient.hp||attempt('heal'))continue;",
            ),
            (
                "                if(tryAid('drink-draught')||tryAid('heal'))continue;",
                "                if(tryAid('rescue-supply')||actor(id).dead||actor(id).hp||tryAid('drink-draught')||tryAid('heal'))continue;",
            ),
            (
                "                if(!tryIt('heal')&&!tryIt('stabilize-pc'))break;",
                "                if(!tryIt('rescue-supply')&&!actor(target).hp&&!actor(target).dead&&!tryIt('heal')&&!tryIt('stabilize-pc'))break;",
            ),
            (
                "      record('exchange',{room,group:body(),stock,interior:npc.interior()});",
                """      if(npc.interior().care&&!assistance.spent){
        need(held(chiefBottle)===null,'unspent potion');
        assistance.spent=npc.interior().care;stockpile.chiefPotion=0;
      }
      record('exchange',{room,group:body(),stock,interior:npc.interior()});""",
            ),
            (
                "          if(!able(a)&&(!rescue()||!able(a)))return 'climb-aid-open';",
                """          if(!able(a)&&!a.dead&&assistance.transfer&&!assistance.spent){
            const crew=mobile().filter(k=>!via.below[k]?.ready);
            treating={id,crew};
            try{crew.some(k=>hasSupply(k)&&step(k,'rescue-supply',d=>d.target===id));}
            finally{treating=null;}
          }
          if(!able(a)&&(!rescue()||!able(a)))return 'climb-aid-open';""",
            ),
        ],
    )
    change(
        files,
        arena,
        [
            (
                "    function waitBelow(id){",
                source("care_request_combat.js.inc") + "\n    function waitBelow(id){",
            ),
            (
                "      if(!patient)return;\n      if(i===1){",
                "      if(administer(i,'foot'))return;\n      if(!patient)return;\n      if(i===1){",
            ),
            (
                "      clearMouth(i,rd,ledger);",
                "      administer(i,'upper',ledger);\n      clearMouth(i,rd,ledger);",
                2,
            ),
            (
                "          if(!lost||lost.owner!==id||lost.zone!==zone||held(kind)!==null",
                "          if(frame.events.some(t=>t.detail?.action==='consume-first-aid')||!lost||lost.owner!==id||lost.zone!==zone||held(kind)!==null",
            ),
            (
                "      if(!lost||lost.zone!==zone||lost.owner!==id||held(weapon)!==null||",
                "      if(frame.events.some(t=>t.detail?.action==='consume-first-aid')||!lost||lost.zone!==zone||lost.owner!==id||held(weapon)!==null||",
                int(b"held(weapon)!==null||" in files[arena]),
            ),
        ],
    )
    change(
        files,
        report,
        [
            (
                "  return {q,posts:",
                """  const custody=log.flatMap(e=>(e.effects??[]).filter(z=>z.entityId==='chief-draught').map(z=>[e.at,z]));
  return {q,custody,posts:""",
            ),
            (
                "for(const [name,fork] of Object.entries(arms))histories[name]=during(q.seed,'1A',()=>run({...q,fork})).result;",
                "for(const [name,care] of Object.entries(arms))histories[name]=during(q.seed,'1A',()=>run({...q,care})).result;",
            ),
        ],
    )


def program(folder, root):
    tool = parent.base.cap.old.road.old
    verify_bundle(folder, folder.name)
    files = tool.opened(folder)
    patch(files)
    (root / "programs").mkdir(parents=True, exist_ok=True)
    return tool.seal(root / "programs", files)
