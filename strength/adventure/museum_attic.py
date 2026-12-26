"""Bind observed route crossings to physical custody without finishing the unresolved pursuit."""

import sys
from pathlib import Path

from . import museum_credit as credit
from . import museum_flight as flight
from . import museum_outfit as outfit
from . import museum_signal as base
from .continuity_edition import seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent


def build(root):
    f = credit.bind(base.build(root))
    # A single non-creature container. Nested items still consume their own
    # ledger slots, and only the two registered pieces of gear can use it.
    change(
        f,
        "session.mjs",
        [
            (
                "['actor', 'passenger'].includes(e?.kind), 'invalid holder'",
                """(['actor', 'passenger'].includes(e?.kind)||
        (e?.kind==='item'&&e.id==='loan-bag'&&['rope','hook'].includes(id))), 'invalid holder'""",
            )
        ],
    )
    change(
        f,
        "museum.mjs",
        [
            ("seed=924,focus,", "seed=924,expedition,focus,"),
            (
                "  let unlocked=false;",
                (HERE / "museum_attic.js.inc").read_text() + "\n  let unlocked=false;",
            ),
            ("entities:[...stock,", "entities:[...gear,...stock,"),
            (
                "ctx.positions.filter(p=>p.id===id||p.holder===id)",
                "ctx.positions.filter(p=>p.id===id||p.holder===id||p.holder==='loan-bag'&&find(ctx.positions,'loan-bag').holder===id)",
            ),
            (
                "  return {card:'1C',purpose:",
                "  return {gate:{progress,milestones,clearance,rig,fixed,picked,lifted,briefed,peered,hook:pos('hook'),rope:pos('rope'),owl:rr.bird?pos('owl'):null},card:'1C',purpose:",
            ),
        ],
    )
    return seal(root / "museum-code", f)


def driver():
    raw = base.script()
    cut = raw.index("  // The displayed stones")
    raw = raw[:cut]
    raw = raw.replace(
        "  const {ids,talents}=p;",
        """  const {ids,talents}=p;
  const {runner:traveler,agent:guide,street:receiver}=x.expedition.prep;""",
    )
    raw = raw.replace(
        "  const preferred=alone?ids[0]:priority('sleight')[0];",
        "  const preferred=traveler;",
    )
    raw = raw.replace(
        "  const opener=alone?ids[0]:picks[0]??preferred;", "  const opener=guide;"
    )
    return (
        raw
        + """  for(const i of ids)if(local(i).at==='ore')assert.ok(move(i,'gallery','public-visit'));
"""
        + (HERE / "museum_street.js.inc").read_text()
    )


PLACES = {
    "duct": "vent",
    "emerge": "east-aisle",
    "V14": "upper-hall",
    "V15": "stair",
    "attic": "loft",
    "skylight": "pane",
    "outside": "roof",
    "edge": "rim",
}


def route(q, n, crew, mode, alt, stock="class", attempts=None, adv=False):
    bird = mode in flight.BIRD
    prep = outfit.prepare(q, n, crew, stock, bird, attempts, adv)
    physical = flight.contest(q, n, crew, mode, alt)
    course = flight.path(bird, *flight.grid.course_for(mode))
    ticks = []
    i = 0

    def tick(t, tag, to):
        ticks.append([t, tag, to])

    def travel(t, j):
        nonlocal i
        while i < j:
            key = course[i].part
            if key in PLACES and (i == 0 or course[i - 1].part != key):
                tick(t, "step", PLACES[key])
            i += 1

    # Only milestones actually reached. The role and dice are fixed before the result.
    for t, tag, *a in physical["events"]:
        if tag == "magic-return":
            tick(t, "launch", "gallery")
        if tag == "return-in-passage":
            tick(t, "launch", "bay")
        if tag == "fly-in":
            tick(t, "step", "gallery")
        if tag in ("snatch", "take"):
            if not bird:
                tick(t, "launch", "gallery")
            tick(t, "take", "gallery")
        if tag == "move" and type(a[0]) is int:
            travel(t, a[1])
        if tag == "drop":
            if a[0] != flight.grid.INSIDE:
                location = next(
                    j + 1 for j, edge in enumerate(course) if edge.to == a[0]
                )
                travel(t, location)
            tick(t, "lose", None)
    if physical["stop"] == "street":
        tick(physical["at"], "release", "street")
    # The plan is timed; it cannot use a failed preparation to predict
    # trouble in the next room or walk through the closed skylight.
    held = False
    path = []
    for entry in ticks:
        if (
            entry[2] == "pane"
            and not bird
            and not any(a[1] == "climb" and a[0] <= entry[0] for a in prep["actions"])
        ) or (
            entry[2] == "roof" and (prep["status"] != "open" or prep["at"] > entry[0])
        ):
            held = True
            break
        path.append(entry)
    stop = "skylight-pending" if held else physical["stop"]
    return dict(
        prep=prep,
        path=path,
        bird=bird,
        stop=stop,
        trace=digest(physical),
        cut=max(prep["at"], path[-1][0] if held else physical["at"]),
    )


def bound(q, n, crew, mode, alt, proof, stock="class"):
    r = route(q, n, crew, mode, alt, stock)
    if r["bird"]:
        r["casting"] = outfit.ritual(proof)
    return q | dict(repeat=n, method=mode, alternate=alt, stock=stock, expedition=r)


def approaches():
    return [q for q in base.plans() if q["visit"] == "pair"]


def examples(crew, proof, small=False):
    # Fixed first roll in every opening. Separately exercise available
    # alternate equipment and the entire life of the same physical egg.
    served = set()
    for q in approaches():
        methods = ("appear", "fly", "care") if q["team"] == "learned" else ()
        for mode in (*methods, "avoid", "sprint"):
            for alt in (False, True):
                yield bound(q, 0, crew, mode, alt, proof)
        if small:
            return
        for mode in ("avoid", "sprint"):
            yield bound(q | dict(rotate=True), 0, crew, mode, False, proof, "cash")
        if q["subject"] == "Rogue" and q["team"] == "learned":
            # Paired custody witnesses. Preserve the same opening and rolls,
            # not the same job assignment. Selection is never a rate estimate.
            alternate = q | dict(rotate=True)
            ref = alternate | dict(subject="Ref")
            for rep in range(1, 129):
                rogue = bound(alternate, rep, crew, "avoid", False, proof, "cash")
                if rogue["expedition"]["stop"] != "street":
                    continue
                other = bound(ref, rep, crew, "avoid", False, proof, "cash")
                if other["expedition"]["stop"] != "street":
                    yield rogue
                    yield other
                    break
        if q["seed"] not in (29122310, 30122310):
            continue
        for mode in (*methods, "avoid", "sprint"):
            for stock in ("class", "cash"):
                for number in range(1, 65):
                    packet = bound(q, number, crew, mode, False, proof, stock)
                    if packet["expedition"]["stop"] == "street":
                        yield packet
                        if mode not in served:
                            served.add(mode)
                            for test in ("nobody", "unidentified"):
                                yield packet | dict(control=test)
                            yield bound(q, number, crew, mode, False, proof, "no-catch")
                            yield bound(q, number, crew, mode, False, proof, "short")
                        break
            if mode in ("appear", "avoid") and q["subject"] == "Ref":
                yield bound(q, 65, crew, mode, False, proof, "owned")


def run(root, n, tiny=False):
    cards = outfit.profiles(root)
    cast = outfit.summon(root)
    (root / "wizard.json").write_bytes(encode(cast))
    code = build(root)
    credit.execute(root, n, code, "attic", driver(), examples(cards, cast, tiny))


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), len(sys.argv) > 3)
