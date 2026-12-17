"""Build two matched parties from the verified parent editions."""

from . import signal_ledger as store
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode, verify_bundle

PARENT = HERE / "placement_parent.json"


def sources(tag):
    return (
        "courier_room.mjs",
        "wing_flight.mjs" if tag == "air" else "courier_foot.mjs",
    )


def export(paths):
    rows = {}
    for tag, m, folder in paths:
        signature = verify_bundle(folder, folder.name)
        key = tag + "/" + m
        rows[key] = [signature, {n: (folder / n).read_text() for n in sources(tag)}]
    return store.block([encode(rows)])


def cut(files, name, left, right, replacement):
    body = files[name].decode()
    require(body.count(left) == 1 and body.count(right) == 1, "ambiguous source")
    start, end = body.index(left), body.index(right)
    require(start < end, "inverted source")
    files[name] = (body[:start] + replacement + body[end:]).encode()


def adapt(files, tag):
    if tag == "moon":
        from .placement_moon import apply

        return apply(adapt(files, "air"))
    files["placement_rule.mjs"] = (HERE / "placement_rule.mjs").read_bytes()
    room = "courier_room.mjs"
    cut(
        files,
        room,
        "  // Only the version" if tag == "air" else "  const edgeCheck =",
        "  const sampleAction =",
        (HERE / "placement_room.js.inc").read_text(),
    )
    cut(
        files,
        room,
        "  function examine(token) {",
        "  const survey =",
        """  function examine(token){ compare(token,pc.point,false); }
""",
    )
    cut(
        files,
        room,
        "    if (stop || completed || !able(id)) return;",
        "    if (depth === 6 && high()",
        """    if(stop || completed || !able(id))return;
    if(room.attached(pc).length){stop='attached';return;}
    if (!identified) {
      // Walk just far enough to see the middle of the pile. This is the
      // same movement decision whatever is actually lying on that square.
      if(depth===0)return find(v,fly.id);
      if(room.dark(pc.point)||room.dark(cells[6])||!room.breathing(pc)){stop='obscured';return;}
      return find(v,survey.id);
    }
""",
    )
    install(
        files,
        room,
        [
            (
                "import {segment}",
                "import {locate,inspect,approach as pickPlan} from './placement_rule.mjs';\nimport {segment}",
            ),
            (
                "if (!ableTo(o) || !identified || landed",
                "if (!ableTo(o) || (!identified && depth!==0) || landed",
            ),
            (
                "    adapters: ["
                + ("outside, guarded, " if tag == "air" else "edgeCheck,")
                + "sampleAction,",
                "    chooseAtOpening,adapters: [outside,sampleAction,",
            ),
            (
                "    if (['match', 'hold'].includes(policy) && legible()) examine(null);",
                "    assert.equal(policy,'search');",
            ),
        ],
    )
    if tag == "air":
        flight = "wing_flight.mjs"
        cut(
            files,
            flight,
            "  const orderAtGate=",
            "  function enter(){",
            """  let stopAt=null;
  function stepAside(v,k){
    if(i!==3||direction!==-1||haul.started()||!picture)return false;
    const check=haul.chooseAtOpening(v,recognizable(rule,pointAt(i,true),gate),mind.read().records.at(-1).view);
    if(check && !stopAt){
      const t=lease();
      stopAt={at:clock(),k,i,turn:t.token,point:pointAt(i,true),hp:a.hp,temp:a.temp,wild:a.wild,resumed:null};
    }
    return check;
  }
""",
        )
        install(
            files,
            flight,
            [
                ("[brace,...haul.adapters", "[...haul.adapters"),
                (
                    "              assert.ok(!defence(stopAt.token && stopAt,{ownTurn:lease().token,speed:lease().movement,save:'dex'}).dexterity);",
                    "              assert.ok(stopAt.turn!==lease().token && stopAt.at+6===clock());",
                ),
                (
                    "import {approach as approachGate,defence} from './threshold_choice.mjs';",
                    "",
                ),
            ],
        )
    else:
        install(
            files,
            room,
            [
                (
                    "if(depth===0)return find(v,fly.id);",
                    "if(depth===0)return channelFree(id,'main') ? find(v,fly.id) : undefined;",
                )
            ],
        )
        foot = "courier_foot.mjs"
        cut(
            files,
            foot,
            "  let gateStop=null;",
            "  const deliver = chamber(",
            """  let gateStop=null, recent=0, worst=0, previous=0;
""",
        )
        cut(
            files,
            foot,
            "        if (!back && i===3 && hasLight()",
            "        if (deliver.inside())",
            """        if(!back && i===3 && hasLight() && !deliver.started()){
          const loss=recent+log.slice(previous).reduce((n,x)=>n+(x.op==='harm'?x.value:0),0);
          const choice=deliver.chooseAtOpening(v,clear(track[i],[160,90,0]),{loss,peak:Math.max(worst,loss)});
          if(choice){
            gateStop??={at:clock(),turn:t().token,i,hp:a.hp,spent:t().moved};
            return choice===true?undefined:choice;
          }
        }
""",
        )
        install(
            files,
            foot,
            [
                ("      unit.dodge=false;", ""),
                (
                    "      if (acid(track[i])) burn('start');",
                    """      recent=log.slice(previous).reduce((n,x)=>n+(x.op==='harm'?x.value:0),0);
      worst=Math.max(worst,recent);
      previous=log.length;
      if (acid(track[i])) burn('start');""",
                ),
                ("[dodge,mail.choose", "[mail.choose"),
            ],
        )
    return files


def engine(tag, m, uid):
    (original,) = store.values(PARENT.read_bytes())
    family = "air" if tag == "moon" else tag
    manifest, body = original[family + "/" + m]
    require(
        digest(manifest) == uid
        and set(body) == set(sources(family))
        and all(sha(s.encode()) == manifest[n] for n, s in body.items()),
        "changed threshold program",
    )
    revised = adapt({n: s.encode() for n, s in body.items()}, tag)
    return digest({**manifest, **{n: sha(b) for n, b in revised.items()}})
