"""Bard and Wizard meet in V15 after closing. Delay work at the skylight."""

import json

from . import museum_credit as credit
from . import museum_outfit as kit
from . import night_driver as pilot
from . import night_edition as ed
from . import ruling_flight as air
from . import ruling_seat as seat
from .chain_catalog import require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .museum_floor import die


def build(root):
    f = opened(ed.build(root, True))
    change(
        f,
        "museum.mjs",
        [
            ("staging.actions[rig-1][0]:close", "staging.actions[rig-1][0]:close+18"),
            (
                "  for(const [t]of rr.path)timed(t,'roof-step',CARD);",
                (ed.HERE / "night_owl.js.inc").read_text(),
            ),
            ("return {night:departure(),gate:", "return {song,night:departure(),gate:"),
        ],
    )
    return seal(root / "museum-code", f)


def driver():
    s = ed.driver(True)
    return (
        s.replace(
            "  while(take(p,guide,",
            """  assert.ok(take(p,traveler,'bring-out'));
  assert.ok(take(p,guide,'inspire-owl'));
  assert.ok(take(p,traveler,'return-to-pocket'));
  while(take(p,guide,""",
        )
        .replace("const packet={q,night:", "const packet={q,song:r.song,night:")
        .replace(
            "'night-step','runner-post'", "'night-step','resist-hold','runner-post'"
        )
    )


def flight(seed, i, method, alt):
    trial = air.contest(seed, i, air.PLANS[method], alt)
    log = trial["events"]
    # Roll only on the familiar's own failed save, never on an enemy hit.
    if not any(e[1] == "ready-grab" and e[2] for e in log):
        return trial, None
    face = die(seed, i, "owl/hold")
    extra = die(seed, i, "night/bardic/owl", 6)
    t = next(e[0] for e in log if e[1] == "take")
    gift = [t, face, extra]
    if face + 1 + extra < 11:
        return trial, gift
    next(e for e in log if e[1] == "ready-grab")[2] = False
    if trial["stop"] == "dropped-in-V13":
        return trial, gift
    require(trial["stop"] == "held-in-V13", "bad release")
    edges = air.path(True)

    def throw(guard, source, point, reason):
        dist = air.grid.span(source, point, alt)
        dice = [die(seed, i, f"spear/{guard}/{r}") for r in range(1 + int(dist > 20))]
        hit = min(dice) + 3 >= 14
        log.append([t, "spear", guard, source, point, reason, dist, dice, hit, 14])
        if hit:
            log.append([t, "drop", point])
        return hit

    idx = 0
    pos = air.grid.INSIDE
    while idx < len(edges):
        trial["moves"] += 1
        begin = idx
        budget = 60 if not idx else 120
        spent = 0
        odd = False
        while idx < len(edges):
            e = edges[idx]
            cost, parity = e.debit(pos, odd, alt)
            if spent + cost > budget:
                break
            idx += 1
            pos = e.to
            spent += cost
            odd = parity
            if e.part == "emerge" and method == "warn-both":
                if throw("aisle", (-1, 3, 0), pos, "ready") or throw(
                    "partner", (-2, 6, 0), pos, "ready"
                ):
                    log.append([t, "move", begin, idx, budget, spent, pos])
                    return trial | dict(
                        at=t, feet=spent, stop="dropped-in-V12", location=pos
                    ), gift
        trial["feet"] += spent
        log.append([t, "move", begin, idx, budget, spent, pos])
        if not begin and method != "warn-both":
            if throw("aisle", (-2, 2, 0), pos, "turn") or throw(
                "partner", (-2, 6, 0), pos, "turn"
            ):
                return trial | dict(at=t, stop="dropped-in-hall", location=pos), gift
        t += 6
    return trial | dict(at=t, stop="street", location=pos), gift


def boosted(base, n, alt, cards, spell):
    q = seat.launch(base, n, alt, cards, spell)
    method = q["method"]
    v, gift = flight(base["seed"], n, method, alt)
    if v["stop"] != "street":
        return None
    if q["expedition"]["stop"] != "street":
        old = q["expedition"]
        q = seat.trip.route(
            base | dict(subject="Wizard"), n, cards, spell, method, alt, "class", v
        )
        q["expedition"]["study"] = old["study"]
    e = q["expedition"]
    p = e["prep"]
    p["at"] += 18
    for z in p["actions"]:
        z[0] += 18
    e["owlDie"] = gift
    return pilot.request(q, cards)


def packets(cards, spell):
    for q in seat.candidates():
        for alt in (False, True):
            for i in range(seat.batch.RUNS):
                r = boosted(q, i, alt, cards, spell)
                if r:
                    yield r


def run(root, workers):
    qs = list(
        packets(kit.profiles(root), json.loads((root / "wizard.json").read_bytes()))
    )
    credit.execute(root, workers, build(root), "pet", driver(), qs)
