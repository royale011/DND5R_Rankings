"""Keep each original map and movement rule. Project only identical actor snapshots."""

import json
import sys
from pathlib import Path

import field
import procession
import sites

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import install, opened, seal
from strength.adventure.validation import encode
from strength.storage import ROOT

HERE = Path(__file__).parent


def watch(files):
    install(
        files,
        "adventure/reseal.mjs",
        [
            (
                "  return Object.freeze({party,seat:id=>",
                "  "
                + (HERE / "rest.inc").read_text()
                + "\n  return Object.freeze({party,observeRest,watchReport:()=>structuredClone(segments),seat:id=>",
            )
        ],
    )
    install(
        files,
        "adventure/reseal_policy.mjs",
        [
            (
                """for(let i=0;i<=3600&&!roster.some(id=>scene.seat(id).view().visible.target)&&scene.now()<rest.due;i++)
        scene.advance(scene.now()+1);""",
                "scene.observeRest(rest.due);",
            )
        ],
    )


def small_read(files, shadow):
    host = "adventure/plague-cavern-host.mjs"
    # Reuse the actual visibility test and the exact projection from publicView.
    old = files[host].decode()
    q = old[old.index("visibleBodies=[...ids,...npc.keys()]") + len("visibleBodies=") :]
    body = q[: q.index(";\n    return copy({cavern:")]
    install(
        files,
        "adventure/plague-session.mjs",
        [
            (
                "  view(actorId) {",
                "  ownRead(actorId){return data({state:this.#snapshot(actorId).state});}\n  view(actorId) {",
            )
        ],
    )
    body = body.replace("x!==id&&visible(id,x)", "x===target&&x!==id&&visible(id,x)")
    require("x===target" in body, "unreviewed sight")
    install(
        files,
        host,
        [
            ("session?session.position(id).at:npcRows", "session?session.zoneOf(id):npcRows"),
            (
                "  function publicView(id){",
                """  const readCount={position:0,body:0,state:0};
  function peek(id,part,target){
    need(ids.includes(id),'not a player');
    readCount[part]++;
    let answer;
    if(part==='position')answer=copy(actorPosition(id));
    else if(part==='state')answer=session.ownRead(id).state;
    else if(part==='body')answer=copy((BODY)[0]??null)??undefined;
    else throw Error('unknown observation');
    if(AUDIT){
      const all=publicView(id);
      const check=part==='position'?all.position:part==='state'?all.own.state:all.visibleBodies.find(x=>x.id===target);
      if(!sameRead(answer,check))throw Error('different public observation');
    }
    return answer;
  }
  function publicView(id){""".replace("BODY", body).replace("AUDIT", str(shadow).lower()),
            ),
            (
                "publicView,report,choices:",
                "publicView,peek,readStats:()=>({...readCount}),report,choices:",
            ),
        ],
    )
    files[host] = b"import {isDeepStrictEqual as sameRead} from 'node:util';\n" + files[host]
    install(
        files,
        "adventure/plague_cavern_policy.mjs",
        [
            ("h.publicView(id).own.state", "h.peek(id,'state')"),
            ("h.publicView(id).visibleBodies.find(x=>x.id===target)", "h.peek(id,'body',target)"),
            ("h.publicView(id).position", "h.peek(id,'position')"),
        ],
    )


def build(code, unit, phase="all"):
    require(
        unit.name == field.PINS[code] and not unit.resolve().is_relative_to(ROOT.resolve()),
        "unreviewed source",
    )
    content = opened(unit)
    root = unit.parent
    if code == "2B":
        binding = json.loads(content["binding.json"])
        files = opened(root / binding["native"])
    else:
        files = content
    if phase != "time":
        procession.actor_values(files)
        session = {"2B": "session.mjs", "3B": "plague-session.mjs", "3C": "session.mjs"}.get(
            code, "session_core.mjs"
        )
        procession.kernel(files, "adventure/" + session)
        if code == "2B":
            binding["native"] = seal(root, files).name
            content["binding.json"] = encode(binding)
    if code == "4E@19" and phase != "shared":
        watch(files)
    if code == "3B" and phase in ("all", "test"):
        small_read(files, phase == "test")
    return seal(root, content)


if __name__ == "__main__":
    for k, z in sites.prepare(Path(sys.argv[1])).items():
        print(k, build(k, z).name, flush=True)
