"""Keep the prior western approach sealed. Add only a response after a new cue."""

from .aid_edition import seal
from .cove_eye_edition import install
from .harbor_trials import clone
from .live_pilot import HERE
from .validation import verify_bundle

FILES = ("treasury_floor.mjs", "treasury_response.mjs")
EDITS = ("storm.mjs", "cove_attention.mjs", "cove_west.mjs", "cove_west_run.mjs")


def add(files):
    files.update({k: (HERE / k).read_bytes() for k in FILES})
    install(
        files,
        "cove_attention.mjs",
        [
            (
                "const view = ev.area !== 'inside' &&",
                "const view = (ev.area !== 'inside'||(guard.point[0]===305&&guard.point[1]===230)) &&",
            ),
        ],
    )
    install(
        files,
        "cove_west.mjs",
        [
            (
                "import { attention }",
                """import {graph,cellOf,nextZone} from './treasury_floor.mjs';
import {investigate} from './treasury_response.mjs';
import { attention }""",
            ),
            (
                "  index(a) >= 0 && index(b) >= 0 ?",
                """  (a.startsWith('floor-')||b.startsWith('floor-'))?
    rule.cost(index(a)<0?cellOf(a):points[index(a)],index(b)<0?cellOf(b):points[index(b)],debt):
    index(a) >= 0 && index(b) >= 0 ?""",
            ),
            (
                "\n}\nexport function westRoom(h) {",
                "\n  graph(lane,points,coords,paths,rule);\n}\nexport function westRoom(h) {",
            ),
            (
                "  const room = attention(",
                "  const follow=investigate({mode:mode.response,guards,seed,rule});\n  const room = attention(",
            ),
            (
                "    const a = index(e.from),",
                """    if(!outbound && (e.to.startsWith('floor-')||index(e.to)>=start) &&
       follow.occupied(e.to.startsWith('floor-')?cellOf(e.to):points[index(e.to)]))return false;
    const a = index(e.from),""",
            ),
            ("    i <= lip +", "    i<0?'cross':i <= lip +"),
            ("      point: points[i],", "      point: i<0?cellOf(at(G)):points[i],"),
            (
                "    if (id !== G || !west || i < 0 || halted) return;",
                """    if(id!==G||!west||halted|| (i<0&&!at(id).startsWith('floor-')))return;
    if(i>=0&&i<start)return;
    if(follow.report().cue){
      follow.begin(state(i),room.report().contacts.at(-1));
      if(follow.contact()){halted=true;stop('occupied');return;}
      if(follow.alarm()){found('B6');return;}
    }""",
            ),
            (
                "    if (i < 0) return;",
                "    if(i<0&&!at(id).startsWith('floor-'))return;",
            ),
            (
                "    if (i < start || !west) return;",
                "    if ((i>=0&&i < start) || !west) return;",
            ),
            (
                "    if (room.alarmed()) found('B6');",
                "    if(key==='swing')follow.offer(room.report());\n    if (room.alarmed()) found('B6');",
            ),
            (
                "    valid,\n    adapters:",
                """    valid,route:(wait)=>nextZone(leaseFor(G),at(G),lane,points,follow,rule,clock(),wait),
    posted:follow.posted,visit:follow.report,
    adapters:""",
            ),
        ],
    )
    install(
        files,
        "storm.mjs",
        [
            (
                "if(westLane.includes(zone))return;",
                "if(westLane.includes(zone)||zone.startsWith('floor-'))return;",
            )
        ],
    )
    install(
        files,
        "cove_west_run.mjs",
        [
            ("    let acted = false,", "    let waited=false;\n    let acted = false,"),
            (
                "      assert.ok(i >= 0);",
                "      assert.ok(i >= 0||taken&&zone.startsWith('floor-'));",
            ),
            (
                "      const to = lane[i + (taken ? -1 : 1)];",
                """      const to=taken?s.west.route(policy.wait):lane[i+1];
      if(!to){
        if(s.west.posted())stop='exit-posted';
        else waited=true;
        return null;
      }""",
            ),
            ("    if (!acted && !stop)", "    if (!acted && !stop && !waited)"),
            (
                "    initial,\n    rankEligible:",
                "    visit:s.west.visit(),initial,\n    rankEligible:",
            ),
        ],
    )


def build(source, work, uid, native):
    clone(source, work, native)
    files = {
        k: (source / uid / k).read_bytes() for k in verify_bundle(source / uid, uid)
    }
    add(files)
    return seal(work, files)
