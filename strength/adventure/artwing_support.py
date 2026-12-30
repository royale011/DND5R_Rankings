"""A real, free companion can answer. A spent die no longer aids the response in V13."""

from . import artwing_edition as guest
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import encode


def build(root, label):
    p = guest.build(root, label)
    rows = opened(p)
    power = read("class/class-bard.json", "/classFeature/28")
    require(
        power["source"] == "XPHB"
        and power["name"] == "Bardic Inspiration"
        and "fails" in str(power),
        "changed Bardic Inspiration",
    )
    rows["encouragement.json"] = encode(power)
    # The source roll has to be spent BEFORE any later route is awarded.
    bonus = """const base=face+basis.modifier;
      const augment=rr.encourage==='die';
      let extra=0;
      if(augment){
        need(gift&&gift.target===actor&&gift.spent===null&&gift.until>clock()&&gift.die===6&&base<10,
          'no live bonus');
        for(let i=0;i<64;i++){
          const h=createHash('sha256').update(JSON.stringify(['1C/guest',seed,actor,i])).digest().readUInt32BE();
          if(h<2**32-2**32%6){extra=1+h%6;break}
        }
        need(extra>0,'missing die');
      }
      const total=base+extra;"""
    ops = [
        (
            "able(id)&&available(id)&&contacts.some(e=>e[2]===id);",
            """able(id)&&available(id)&&(contacts.some(e=>e[2]===id)||
       rr.encourage==='companion'&&id===guide&&at(traveler)==='gallery'&&
       at(id)===at(traveler)&&(occupied.get(id)??0)<=clock());""",
        )
    ]
    if "-grasp-" in label:
        ops.extend(
            [
                ("const total=face+basis.modifier;", bonus),
                ("actor,face,basis,total,dc:10", "actor,face,basis,extra,total,dc:10"),
                (
                    "spoken=d.payload;guestLog('appeal',spoken);",
                    """spoken=d.payload;
      if(spoken.extra)gift.spent=[clock(),'appeal',spoken.actor,spoken.extra];
      guestLog('appeal',spoken);""",
                ),
            ]
        )
    change(rows, "museum.mjs", ops)
    return seal(root / "museum-code", rows)


def packet(q, method, uncharged=None):
    x = q
    if method == "die":
        require(
            uncharged and not uncharged["expedition"].get("song"),
            "no post-die comparison",
        )
        # Preserve the paid gift and admission but recompute the later plan
        # with no available inspiration, including the actual hit sequence.
        x = uncharged
        require(
            q["expedition"]["prep"] == x["expedition"]["prep"]
            and q["expedition"]["storage"] == x["expedition"]["storage"],
            "different party",
        )
    scene = x["expedition"] | {"encourage": method}
    if method == "die":
        scene["song"] = q["expedition"]["song"] | {"roll": None}
    return x | {"expedition": scene}


def cases(openings, lookup):
    known = {
        (key, case, arm): q
        for key, case, arm, method, answer, prev, src, label, q, *_ in openings
        if answer == "appeal"
    }
    for key, case, arm, method, answer, prev, src, label, q, *_ in openings:
        if answer != "appeal":
            continue
        seed, n, mode, plan = key
        if case == "interrupt" and method == "exchange":
            yield "companion", key, case, arm, label, q, packet(q, "companion")
        if plan == "grasp":
            response = lookup(label, q)
            spoken = next(
                x
                for x in response["storage"]["response"]["journal"]
                if x["event"] == "appeal"
            )
            if spoken["actor"] == "three" and not spoken["success"]:
                no = known[(seed, n, mode, "none"), case, arm]
                yield "die", key, case, arm, label, q, packet(q, "die", no)
