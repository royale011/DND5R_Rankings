"""Addressable door repair and optional visible regroup signal. No score import."""

import json
import tempfile
from pathlib import Path

from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

COMM = "5etools-src/data/book/book-xphb.json"
POINTER = "/bookData/0/data/1/entries/16/entries/2/entries/3/entries/2"
SOURCE = "e012cd5ac51554498b2d79f43d28096c2baec18a6ada7fefd14adb8dad45349a"
PARTS = ("occupancy", "movement", "signal")
MOUNT = "adventure/mountain_turns.mjs"
SIGNAL = """
  // An agreed 'all four made it' gesture only. An ally learns nothing
  // about where an absent person is now or what happened to them since.
  function relayArrival(i){
    if(!able(day.party[i])||gear.free(ids[i])<1)return;
    const speaker=ids[i],saw=[...arrivalsSeen.get(speaker).keys()];
    if(saw.length!==ids.length)return;
    for(let j=0;j<ids.length;j++){
      if(i===j||!able(day.party[j])||!companionVisible(j,i)||!companionVisible(i,j))continue;
      const receiver=ids[j],facts=arrivalsSeen.get(receiver),previous=[...facts.keys()];
      const separation=distance(pcPoint(i),pcPoint(j));
      const clear=portal(pcPoint(j),pcPoint(i),pcHeight(j),pcHeight(i)).visibility==='clear';
      if(!reportable(ids,{id:speaker,able:true,free:true,saw},{id:receiver,able:true,saw:previous,clear,distance:separation}))continue;
      const announced=saw.filter(n=>!facts.has(n));
      const sourceRef='SOURCE_ANCHOR';
      for(const subject of announced){
        facts.set(subject,{observer:receiver,subject,at:frame.now,via:'team-signal',speaker,sourceRef});
      }
      record({action:'team-signal',speaker,receiver,previous,saw,announced,separation,clear,sourceRef});
    }
  }
"""
OCCUPIED = """          // Do not close a door through a living actor of either side.
          const friends=rows.filter(n=>n!==r&&n.e.hp>0&&['ramp','fort'].includes(n.zone)&&occupiesGate(n.point,npcWidth(n)));
          if(friends.length){
            record({action:'ally-blocks-door',actorId:r.id,occupants:friends.map(n=>({id:n.id,point:[...n.point]})),sourceRef:ref('door')});
            guardDodge(r,'wait-for-opening');
            return true;
          }
"""


def build(work, base, expected, stage):
    require(
        stage in PARTS and not work.resolve().is_relative_to(ROOT),
        "unknown intervention or local output",
    )
    work.mkdir(parents=True, exist_ok=True)
    rule = json.loads((ROOT / COMM).read_bytes())
    for s in POINTER.split("/")[1:]:
        rule = rule[int(s)] if isinstance(rule, list) else rule[s]
    require(digest(rule) == SOURCE, "communication rule changed")
    files = {k: (base / k).read_bytes() for k in verify_bundle(base, expected)}
    files["adventure/gatehouse.mjs"] = (HERE / "gatehouse.mjs").read_bytes()
    files[MOUNT] = (
        b"import {occupiesGate,reportable} from './gatehouse.mjs';\n" + files[MOUNT]
    )
    install(
        files,
        MOUNT,
        [
            (
                "          npcMain(r,'close-and-bar'",
                OCCUPIED + "          npcMain(r,'close-and-bar'",
            )
        ],
    )
    if stage in ("movement", "signal"):
        key = "adventure/mountain_policy.mjs"
        files[key] = b"import {nextLeg} from './gatehouse.mjs';\n" + files[key]
        install(
            files,
            key,
            [
                (
                    "const travel=Math.abs(result.goal-v.point)",
                    "const travel=Math.abs(nextLeg(v,result.goal)-v.point)",
                )
            ],
        )
    if stage == "signal":
        install(
            files,
            MOUNT,
            [
                (
                    "  function pcTurn(_,i){",
                    SIGNAL.replace("SOURCE_ANCHOR", COMM + "#" + POINTER)
                    + "  function pcTurn(_,i){",
                ),
                (
                    "    const observed=view(i);",
                    "    relayArrival(i);\n    const observed=view(i);",
                ),
                (
                    "trackLife(frame.now);observeArrivals(frame.now);nativeThrough=",
                    """trackLife(frame.now);observeArrivals(frame.now);
          if(frame.boundary.kind==='turn'&&frame.boundary.index<4)relayArrival(frame.boundary.index);
          nativeThrough=""",
                ),
            ],
        )
    manifest = encode({k: sha(v) for k, v in files.items()})
    dest = work / sha(manifest)
    if not dest.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            for k, v in files.items():
                write(Path(tmp) / "pack" / k, v)
            write(Path(tmp) / "pack/manifest.json", manifest)
            (Path(tmp) / "pack").rename(dest)
    verify_bundle(dest, dest.name)
    return dest
