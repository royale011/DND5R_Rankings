"""Derive both whole-route 2D runs from the same sealed Guide editions."""

import json

from . import harbor_range, harbor_report
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .grid_policy import MODES
from .live_pilot import HERE, ROOT
from .validation import digest, verify_bundle

RULE = "import {rule} from './grid_rule.mjs';\n"
MAP = "horizon_map.mjs"


def parents():
    dataset = json.loads((harbor_report.PUBLIC / "inputs.json").read_bytes())
    return dataset["pairs"], dataset["aligned"]


def sources():
    src = harbor_range.sources()
    monster = json.loads(
        (ROOT / "5etools-src/data/bestiary/bestiary-xmm.json").read_bytes()
    )["monster"][458]
    require(
        monster["size"] == ["L"]
        and monster["name"] == "Violet Fungus Necrohulk"
        and digest(monster)
        == "4f5502bcb76b8e801dc826b11caed654331cea2eb2dd30ed0be6ddb7a1d18bf3",
        "B12 size",
    )
    return dict(src, watcher=digest(monster))


def replace_block(files, key, start, end, body):
    src = files[key].decode()
    i = src.index(start)
    install(files, key, [(src[i : src.index(end, i)], body)])


def apply(files, mode):
    require(mode in MODES, "unknown grid")
    for key in (
        "grid_geometry.mjs",
        "grid_cove.mjs",
        "grid_stops.mjs",
        "grid_witness.mjs",
    ):
        files[key] = (HERE / key).read_bytes()
    files["grid_rule.mjs"] = (
        "import {grid} from './grid_geometry.mjs';\nexport const rule=grid('"
        + mode
        + "');\n"
    ).encode()
    replace_block(
        files,
        MAP,
        "const feet=",
        "const ground=",
        RULE + """
import {corridor} from './grid_cove.mjs';
const {lanes,passage,points,sensorDistance,report}=corridor(rule);
export {passage,points,report};
const point=([,x,y,z])=>[x,y,z];
const delta=(a,b)=>b.map((x,i)=>x-a[i]);
""",
    )
    replace_block(
        files,
        MAP,
        "function nearest",
        "    if(d>60)",
        """
export function seen(step,condition){
  const record=[];
  for(const name of ['west','east']){
    const d=sensorDistance(step.from,step.to,name);
""",
    )
    install(
        files,
        MAP,
        [
            (
                "Math.ceil(magnitude(delta(point(start),point(stop)))-1e-9)",
                "passage(start[0],stop[0]).feet",
            )
        ],
    )
    for key, edits in {
        "storm_fire.mjs": [
            (
                "Math.hypot(...origins[origin].map((v,i)=>v-caster[i]))",
                "rule.distance(anchor(origins[origin]),caster)",
            ),
            (
                "Math.hypot(...point.map((v,i)=>v-caster[i]))",
                "rule.distance(anchor(point),caster)",
            ),
            (
                "const origins=",
                "import {anchor} from './grid_geometry.mjs';\nconst origins=",
            ),
        ],
        "storm_cove.mjs": [("Math.hypot(...offset)", "rule.span(offset)")],
        "course_notes.mjs": [
            ("Math.hypot(...displacement)", "rule.span(displacement)"),
            ("Math.hypot(...note.feet)", "rule.span(note.feet)"),
        ],
        "course_check.mjs": [
            ("Math.ceil(Math.hypot(...line.vector) - 1e-9)", "rule.span(line.vector)"),
            (
                "export function verifyCourse",
                """import {segments} from './horizon_map.mjs';
const markers=['B5-lock','B9','B12','B13-entry'].map(site=>{
  const index=segments.findIndex(s=>s.to===site); assert.ok(index>=0);return index+1;
});
export function verifyCourse""",
            ),
            ("[12, 22, 25, 33].map", "markers.map"),
        ],
    }.items():
        files[key] = RULE.encode() + files[key]
        install(files, key, edits)
    # Exits describe an independent distance (e.g. a spell). A walking
    # attempt uses this actor's live turn and pays only on application.
    files["storm.mjs"] = RULE.encode() + files["storm.mjs"]
    install(
        files,
        "storm.mjs",
        [
            (
                "const distance=(a,b)=>Math.hypot(...coords[a].map((v,i)=>v-coords[b][i]));",
                """const distance=(a,b)=>rule.distance(coords[a],coords[b]);
  const fare=(from,to,t)=>cuts.charge(to,t.diagonal??0)??passage(from,to,t.diagonal??0)??{feet:link(from,to).ft,carry:t.diagonal??0};""",
            ),
            (
                "function detection(id,zone){",
                "function detection(id,zone,sample=coords[zone]){",
            ),
            (
                "Math.hypot(...g.point.map((v,i)=>v-coords[zone][i]))",
                "rule.between(observer(g,p),[sample])",
            ),
            (
                "const link=(from,to)=>links.find",
                """const cuts=stops(rule,links,points);
  const link=(from,to)=>links.find""",
            ),
            (
                "zones:Object.keys(coords).map(id=>({id,sourceRef:REF})),edges:[...links,",
                "zones:[...Object.keys(coords).map(id=>({id,sourceRef:REF})),...cuts.zones],edges:[...links,...cuts.edges,",
            ),
            (
                "function notice(id,zone){",
                """function notice(id,zone){
    if(alarm||sensingGap)return;
    const stop=cuts.lookup(zone);
    if(stop){
      const v=detection(id,stop.interior,stop.point);
      check(v.seen||v.uncertain,'missing interruption');
      return recordNotice(id,stop.interior,{...v,point:stop.point,leg:[stop.from,stop.to]});
    }""",
            ),
            (
                "const d=detection(id,zone);if(!d.contacts.length)return;",
                """recordNotice(id,zone,detection(id,zone));
  }
  function recordNotice(id,zone,d){
    if(!d.contacts.length)return;""",
            ),
            (
                "const from=at(ctx.actorId),to=ctx.attempt.to,target=carries(ctx.actorId)",
                """const from=at(ctx.actorId),to=cuts.first(from,ctx.attempt.to,(z,p)=>detection(ctx.actorId,z,p)),target=carries(ctx.actorId)""",
            ),
            (
                "const edges=[moveEffect(ids,from,to)];",
                "const edges=[moveEffect(ids,from,to)],price=fare(from,to,lease);",
            ),
            ("e.ft*(carries(id)?2:1)", "fare(at(id),e.to,t).feet*(carries(id)?2:1)"),
            (
                "payload:{ft:link(from,to).ft*(target?2:1)",
                "payload:{price,ft:price.feet*(target?2:1)",
            ),
            (
                "lease.moved+=payload.ft;",
                "lease.diagonal=payload.price.carry; lease.moved+=payload.ft;",
            ),
        ],
    )
    files["storm.mjs"] = (
        b"import {stops} from './grid_stops.mjs';\nimport {passage,points} from './horizon_map.mjs';\nimport {observer} from './grid_cove.mjs';\n"
        + files["storm.mjs"]
    )
    install(
        files,
        "verify.mjs",
        [
            (
                "import {verifyCourse}",
                "import {gridWitness} from './grid_witness.mjs';\nimport {verifyCourse}",
            ),
            (
                "observations:observed(",
                "grid:gridWitness({game,actions,coveDay,hash}),observations:observed(",
            ),
        ],
    )
    for key, body in files.items():
        if key.endswith(".mjs"):
            require(
                b"Math.hypot" not in body and b"Math.sqrt" not in body,
                "mixed ranges " + key,
            )


def build(work, source, stamp, mode):
    require(
        not work.resolve().is_relative_to(ROOT) and source.resolve() != work.resolve(),
        "external child required",
    )
    require(stamp in {g["edition"] for g in parents()[1]["groups"]}, "unbound parent")
    base = source / stamp
    files = {k: (base / k).read_bytes() for k in verify_bundle(base, stamp)}
    apply(files, mode)
    return seal(work, files)
