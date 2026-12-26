"""Give both ordinary couriers the very same opening. No borrowed owl abilities."""

from copy import deepcopy

from . import courier_audit as log
from . import courier_report as controls
from . import courier_walk as road
from . import recognition_sources as signed
from . import signal_ledger as frames
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import sha
from .validation import digest

MODES = ("wait", "dodge", "edge")


def trigger(r):
    return next(
        (x for x in r["route"]["log"] if x["op"] == "walk" and x["n"] == 3), None
    )


def index():
    for k, j, r in controls.archive.restore(
        signed.signed(controls.PUBLIC, "bank"), "bank"
    ):
        yield (k[0], "mixed", "Ref", k[1], k[3]), j, r


def adapt(files):
    install(
        files,
        "courier_room.mjs",
        [
            (
                "import { nodes, cells }",
                "import {segment} from './courier_optics.mjs';\nimport { nodes, cells }",
            ),
            (
                "  const sampleAction = h.action(",
                """  const edgeCheck = h.action('threshold-compare',ref,
    o=>o.actorId===id && able(id) && h.situation.threshold==='edge' &&
       lease() && channelFree(id,'main') && !room && !identified && at(id)==='dens/3' &&
       example && holder(stone)===null && at(stone)===nodes[6] &&
       rule.distance([170,85,0],cells[6])<=40 && segment([172.5,87.5,0],[152.4,112.4,0]) ? [{}] : [],
    ok, ctx=>{
      assert.ok(h.situation.object==='loose');
      identified=true;
      now('edge-check',{token:ctx.actionId,source:example,point:[170,85,0],exposed:[152.4,112.4,0]});
    });
  const sampleAction = h.action(""",
            ),
            ("adapters: [sampleAction,", "adapters: [edgeCheck,sampleAction,"),
        ],
    )
    install(
        files,
        "courier_foot.mjs",
        [
            (
                "  const deliver = chamber(",
                """  let gateStop=null;
  const dodge=h.action('threshold-dodge','5etools-src/data/actions.json#/action/11',
    o=>me(o)&& !back && i===3 && !unit.dodge && h.channelFree(id,'main') ? [{}] : [],
    ok,ctx=>{unit.dodge=true;gateStop.token=ctx.actionId;});
  const deliver = chamber(""",
            ),
            (
                "      board.round = n;",
                """      board.round = n;
      unit.dodge=false;""",
            ),
            (
                "        if (deliver.inside()) return deliver.choose(v, join);",
                """        if (!back && i===3 && hasLight() && !deliver.started()) {
          if (!gateStop) {
            const choice=h.situation.threshold;
            assert.ok(h.channelFree(id,'main') && clear(track[i],[160,90,0]));
            gateStop={i,at:clock(),turn:t().token,choice,spent:t().moved,hp:a.hp,token:null};
            if(choice==='wait')return;
            const op=choice==='edge'?'threshold-compare':dodge.id;
            const next=v.attempts.find(x=>x.adapterId===op);
            assert.ok(next);
            return next;
          }
          if (gateStop.at===clock())return;
        }
        if (deliver.inside()) return deliver.choose(v, join);""",
            ),
            ("      light: lit,", "      light: lit,gateStop,"),
            ("    adapters: [mail.choose,", "    adapters: [dodge,mail.choose,"),
        ],
    )
    return files


def schedule(pilot=False):
    batch = {}
    for key, j, r in index():
        if trigger(r) is None:
            continue
        group = batch.setdefault(key[0], [])
        if pilot and any(k[3] == key[3] for k, _ in group):
            continue
        for order in MODES:
            request = deepcopy(j)
            request[-1]["world"]["situation"]["threshold"] = order
            group.append(((*key, order), request))
    (original,) = frames.values(road.flight.PARENT.read_bytes())
    (patch,) = frames.values(road.PARENT.read_bytes())
    parent = road.apply({n: s.encode() for n, s in {**original, **patch}.items()}, True)
    initial = road.air.prior.edition
    source = initial.prior()
    for m, _, native, u, _ in initial.info():
        earlier = road.manifest(initial.manifest(source[u]), True)
        files = {k: parent[k] for k in ("courier_room.mjs", "courier_foot.mjs")}
        require(all(sha(b) == earlier[k] for k, b in files.items()), "foreign road")
        revision = {**earlier, **{k: sha(v) for k, v in adapt(files).items()}}
        yield "foot", m, native, digest(earlier), digest(revision), batch[m]


def fingerprint(r):
    gate = trigger(r)
    n = next(
        i for i, x in enumerate(r["carrierTest"]["timeline"]) if x[1] == gate["token"]
    )
    return digest(
        [log.prefix(r), r["route"]["join"], r["carrierTest"]["timeline"][: n + 1]]
    )


def verify(key, j, r):
    m, _, role, who, _, order = key
    require(
        role == "Ref"
        and order == j[-1]["world"]["situation"]["threshold"]
        and r["route"]["id"] == who
        and who in ("rogue", "cleric"),
        "wrong walking slot",
    )
    log.check(m, j, r)
    controls.ranges.check(m, r)
    q = r["route"]
    point = trigger(r)
    t = point["time"]
    cargo = r["carrierTest"]
    b = cargo["room"]
    stop = q["gateStop"]
    require(
        stop["i"] == 3
        and stop["at"] == t
        and stop["choice"] == order
        and stop["spent"] == point["paid"] <= 30
        and q["light"] <= t < q["light"] + 3600,
        "unusable torch or pause",
    )
    main = [
        v for v in cargo["timeline"] if v[0] == t and v[2] == who and v[4] == "main"
    ]
    required = {
        "wait": [],
        "dodge": ["threshold-dodge"],
        "edge": ["threshold-compare"],
    }[order]
    require(
        [t[3] for t in main] == required
        and (not stop["token"] if order != "dodge" else stop["token"] == main[0][1]),
        "free reference action",
    )
    sight = [v for v in b["events"] if v["op"] == "edge-check"]
    require(
        bool(sight) == (order == "edge")
        and not (sight and any(e["op"] == "identify" for e in b["events"])),
        "repeated check",
    )
    if sight:
        from fractions import Fraction

        from . import courier_sight

        require(
            len(sight) == 1
            and sight[0]["token"] == main[0][1]
            and sight[0]["at"] == t
            and sight[0]["source"] == b["events"][0]["token"]
            and sight[0]["point"] == [170, 85, 0]
            and sight[0]["exposed"] == [152.4, 112.4, 0],
            "wrong reference location",
        )
        log.grid.consistent(
            courier_sight.rays(
                (Fraction(345, 2), Fraction(175, 2), 0),
                (Fraction(762, 5), Fraction(562, 5), 0),
            )
            and log.board.span(m, [170, 85, 0], [150, 110, 0]) <= 40,
            "unlit stone",
        )
    if b["arrived"]:
        arrival = b["arrived"]
        log.grid.consistent(
            arrival["t"] == t + 6
            and arrival["spent"] == 5
            and arrival["main"]
            and arrival["budget"] == 30,
            "fresh ground movement",
        )
    require(not any(v.get("dodge") for v in b["events"]), "carried Dodge")
    row = controls.summarize(r)
    if sight:
        row["checked"] = 1
    return row


def benchmark(records, errors):
    sources = {k: fingerprint(r) for k, _, r in index() if trigger(r)}
    attempts = {}
    count = 0
    for k, j, r in records:
        count += 1
        require(
            sources.get(k[:-1]) == fingerprint(r) and k not in attempts,
            "changed walker prefix",
        )
        try:
            attempts[k] = verify(k, j, r)
        except log.grid.RangeConflict as exc:
            errors[k[0]][k[4]].append(str(exc))
    require(count == len(sources) * len(MODES) == 420, "missing walking trial")
    rows = []
    goals = {}
    fields = (
        "first",
        "arrived",
        "checked",
        "took",
        "exitedRoom",
        "atCove",
        "installed",
        "down",
    )
    for x in signed.receipt.read_prior(controls.PUBLIC, "delivery"):
        if x["order"] not in ("rogue-bank", "cleric-bank"):
            continue
        who = x["order"].split("-")[0]
        seed = int(x["seed"])
        m = x["grid"]
        key = m, "mixed", "Ref", who, seed
        for mode in ("through", *MODES):
            if errors[m][seed]:
                continue
            case = (
                attempts.pop((*key, mode))
                if mode != "through" and key in sources
                else x
            )
            row = {
                "grid": m,
                "batch": x["batch"],
                "carrier": who,
                "seed": seed,
                "order": mode,
                "eligible": int(key in sources),
                **{name: int(case[name]) for name in fields},
                "end": case["end"],
            }
            rows.append(row)
            goals[m, seed, mode, who] = row["installed"]
    require(
        not attempts or any(x for a in errors.values() for x in a.values()),
        "extra reference",
    )
    return rows, goals, count
