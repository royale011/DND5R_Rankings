"""Append a personal visual recollection to the same living scout's Session."""

from .aid_edition import seal
from .cove_eye_edition import install
from .harbor_trials import clone
from .live_pilot import HERE
from .validation import verify_bundle

NEW = ("wing_memory.mjs", "wing_trip.mjs")
EDITS = (
    "cove_west.mjs",
    "contest_day.mjs",
    "storm_cove.mjs",
    "cove_west_run.mjs",
    "treasury_return.mjs",
    "perch_day.mjs",
    "vigil_relay.mjs",
    "vigil_sequence.mjs",
)


def build(src, out, uid, native):
    clone(src, out, native)
    files = {n: (src / uid / n).read_bytes() for n in verify_bundle(src / uid, uid)}
    files.update({n: (HERE / n).read_bytes() for n in NEW})
    install(
        files,
        "storm_cove.mjs",
        [
            ("    let packet=null;", "    const memory=recall();let packet=null;"),
            (
                "import {layout,",
                "import {recall} from './wing_memory.mjs';\nimport {layout,",
            ),
            (
                "      const r=knows(id)??",
                """      if(memory.known(id)&&['cove','B13-entry','trail-30','trail-60','trail-65'].includes(at(id))){
        // Private referee geometry. The player gets a remembered place,
        // never a numerical vector or a route to the hoard.
        const from=at(id)==='B13-entry'?'cove':at(id);
        const v=anchor(offset,from).vector;
        if(rule.span(v)>limit)return null;
        return {from,to:'B13-entry',offset:v,returnOffset:inverse,basis:'remembered-place'};
      }
      const r=knows(id)??""",
            ),
            ("      watch:vision,reach,pour,", "      memory,watch:vision,reach,pour,"),
        ],
    )
    install(
        files,
        "contest_day.mjs",
        [
            (
                "import {alternative}",
                "import {reenter}from './wing_trip.mjs';\nimport {alternative}",
            ),
            (
                "  const returning=rescue(h,world);",
                "  const wing=reenter(h);const returning=rescue(h,world);",
            ),
            ("homeward:returning.run,", "reenter:wing.run,homeward:returning.run,"),
            (
                "adapters: [...returning.adapters",
                "adapters: [...wing.adapters,...returning.adapters",
            ),
        ],
    )
    install(
        files,
        "treasury_return.mjs",
        [
            (
                "d.companion === guide && d.rank === 4",
                "d.companion === guide && d.rank === 5",
            )
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            (
                "  console.log(JSON.stringify({seed:world.seed,first,probe,retreat}));",
                """  const source={seed:world.seed,first,probe,retreat};
  const trip=s.league.reenter(s,first,probe,retreat,world.situation.wing);
  let visit=null;
  if(trip.stage==='arrived'){
    assert.ok(s.league.add(s,W,null));
    world.situation.covered=world.b13Cover==='total';
    const last=finish(s,{...trip,deadline:first.night},policy);
    const prefix=structuredClone({seed:world.seed,label,...first,next:trip,last});
    visit=['hand-contact','entry-contact','guide-contact'].includes(last.stage)?
       complete(s,prefix,world.situation):{prior:prefix,after:null};
  }
  console.log(JSON.stringify({source,trip,visit}));""",
            )
        ],
    )
    install(
        files,
        "treasury_return.mjs",
        [
            (
                "if (n.departure.heard) return end('shore-alert');",
                "if(n.departure.heard&&n.halt)return end('shore-alert');",
            ),
        ],
    )
    install(
        files,
        "vigil_relay.mjs",
        [
            ("  const enough = (id) =>", "  const enough = (id,fee=id===B?2:1) =>"),
            (
                " >= (id === B ? 2 : 1);",
                """ >= fee;
  const funded=id=>enough(id)||(id===B&&!single&&h.situation.wing.share&&enough(id,1)&&
     available(W)&&at(W)===home&&enough(W));""",
            ),
            ("id===W||enough(id)", "id===W||funded(id)"),
            ("completeRoute:(id)=>enough(id)", "completeRoute:(id)=>funded(id)"),
        ],
    )
    install(
        files,
        "cove_west.mjs",
        [
            ("    !veil &&", "    (!veil||!veil.second) &&"),
            (
                "    at(W) === 'last-mile' &&\n    at(G) === 'last-mile' &&",
                "    at(W)===(veil?'trail-65':'last-mile')&&at(G)===at(W)&&",
            ),
            (
                "      veil = {",
                "      veil = { ...(at(W)==='trail-65'?{second:true}:{}),",
            ),
        ],
    )
    install(
        files,
        "perch_day.mjs",
        [
            (
                "settings.expiry = prior.log.veil.until;",
                "settings.expiry = prior.next.veil?.until??0;",
            )
        ],
    )
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "completeRoute:(id)=>funded(id)",
                "reserve:()=>enough(B),completeRoute:(id)=>funded(id)",
            )
        ],
    )
    install(
        files,
        "vigil_sequence.mjs",
        [
            (
                "backup:v.completeRoute(rider)",
                "backup:v.reserve()&&v.completeRoute(rider)",
            )
        ],
    )
    return seal(out, files)
