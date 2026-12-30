"""Bind each fresh V12 decision to the same item, PC, reinforcement and clock."""

from . import museum_attic as attic
from . import museum_credit as receipt
from . import museum_outfit as gear
from . import night_driver as earlier
from . import night_edition as ed
from . import night_grid as g
from . import night_rope as rig
from . import night_second as prefix
from . import night_song as sing
from . import ruling_seat as seat
from . import support_aisle as run
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest


def build(root, music):
    f = opened(sing.build(root) if music else ed.build(root, False))
    if music:
        # The same gift can be saved for a later grapple. Resolve the
        # check while in the correct room, before any subsequent move.
        text = f["museum.mjs"].decode()
        a = text.index("  if(rr.song.roll)timed(")
        b = text.index("  let unlocked=false;", a)
        change(
            f,
            "museum.mjs",
            [
                (
                    text[a:b],
                    """  const pulse=rr.song.roll, beat=()=>timed(pulse[0],'augment','XPHB:5etools-src/data/class/class-bard.json#/classFeature/28');
  if(pulse&&!rr.later)beat();
  for(const [t,key,to]of restOfTrip){
    timed(t,'roof-step',CARD);
    if(pulse&&rr.later&&to==='east-aisle')beat();
  }
""",
                ),
                (
                    "gift.target===traveler&&at(traveler)==='gallery'",
                    "gift.target===traveler&&at(traveler)===(rr.later?'east-aisle':'gallery')",
                ),
            ],
        )
    change(
        f,
        "museum.mjs",
        [
            (
                "  const room=cases(",
                """  const extra='fossils-guard';
  if(rr.assist){
    need(rr.assist.station==='V8-1'&&rr.assist.turn<rr.cross&&rr.assist.turn>=2,'wrong help');
    sceneEdges.push(['fossils','mouth8'],['mouth8','east-aisle']);
    world('shift-V8',CARD,ctx=>{
      need(at(extra)==='fossils-guard-post'&&stages.get(extra).phase==='routine','double assignment');
      return {ok:true,apply:true,effects:[transfer(ctx,extra,'fossils')]};
    },()=>stages.set(extra,{phase:'assigned'}));
    world('leave-V8',CARD,ctx=>{
      need(at(extra)==='fossils','early arrival');
      return {ok:true,effects:[transfer(ctx,extra,'mouth8')]};
    });
    world('arrive-V12',CARD,ctx=>{
      need(at(extra)==='mouth8','through wall');
      return {ok:true,effects:[transfer(ctx,extra,'east-aisle')]};
    });
    timed(7500,'shift-V8',CARD);
    timed(7506+6*(rr.assist.turn-1),'leave-V8',CARD);
    timed(7506+6*rr.assist.turn,'arrive-V12',CARD);
  }
  const room=cases(""",
            ),
            ("night:departure(),gate:", "front:pos(extra),night:departure(),gate:"),
        ],
    )
    return seal(root / "museum-code", f)


def script(music):
    raw = sing.driver() if music else ed.driver(False)
    return raw.replace(
        "'runner-post','aisle-duty'",
        "'runner-post','aisle-duty','shift-V8','leave-V8','arrive-V12'",
    ).replace("night:r.night,", "front:r.front,night:r.night,")


def route(base, n, alt, plan, source, v, cards, subject):
    q = base | dict(subject=subject)
    prep = gear.prepare(q, n, cards, "class", False)
    line = rig.rope(q, n, cards, prep)
    require(
        line["status"] == "ready" and prep["runner"] == "three", "not the same heist"
    )
    path = [[7506, "launch", "gallery"], [7506, "take", "gallery"]]
    cut, first = run.boundary(source)
    history = source["events"][: cut + 1]
    edges = run.course(bool(v["spot"]))
    used = 0
    for t, k, *a in history + v["steps"]:
        if k != "move" or type(a[0]) is not int:
            continue
        start, end = a[:2]
        require(used == start and start <= end, "discontinuous approach")
        for j in range(start, end):
            part = edges[j].part
            if part in attic.PLACES and edges[j - 1].part != part:
                path.append([t, "step", attic.PLACES[part]])
        used = end
    if v["reached"]:
        require(edges[used - 1].to == g.EDGE and v["at"] == g.EDGE, "no egress")
        path.append([v["end"], "release", "street"])
    trace = digest([history, v])
    night = dict(
        steps=earlier.guide_steps(prep["agent"], line, alt),
        until=v["end"],
        response="unfinished",
        trace=trace,
        cost=line["paid"],
        line=line["spans"] * (line["length"] - line["allowance"]),
        feet=None,
        vacant=False,
    )
    post = dict(station=v["spot"], turn=v["arrival"]) if v["spot"] else None
    e = dict(
        prep=prep,
        bird=False,
        trace=trace,
        night=night,
        cut=v["end"],
        stop=v["stop"],
        path=path,
        assist=post,
        cross=v["when"],
        later=bool(v["spent"]),
    )
    if plan == "grasp":
        given = [r for r in history + v["steps"] if r[1] == "inspire"]
        require(len(given) <= 1, "double benefit")
        e["song"] = dict(start=5400, plan=plan, roll=given[0] if given else None)
    return q | dict(
        repeat=n, alternate=alt, method="brush", stock="class", expedition=e
    )


def groups(cards):
    for plan in ("grasp", "none"):
        for alt in (False, True):
            for q in seat.candidates():
                for i in range(seat.batch.RUNS):
                    s = prefix.trial(q, i, cards, alt, climbs=64, inspire=plan)
                    if not run.boundary(s):
                        continue
                    v = run.support(
                        q["seed"], i, alt, s, plan, cards, run.TACTICS["working"]
                    )
                    yield plan, alt, q, i, s, v


def live(root, n, limit=0):
    cards = gear.profiles(root)
    queue = {k: [] for k in ("grasp", "none")}
    for plan, alt, q, i, s, v in groups(cards):
        if limit and len(queue[plan]) >= limit:
            continue
        for name in ("Ref", "Wizard"):
            queue[plan].append(route(q, i, alt, plan, s, v, cards, name))
    for plan, qs in queue.items():
        music = plan == "grasp"
        receipt.execute(root, n, build(root, music), "post-" + plan, script(music), qs)
