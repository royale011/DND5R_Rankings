"""V13, second efforts under pressure. Never treat a successful escape as detention."""

from . import museum_evidence as evidence
from . import museum_flight as prior
from . import museum_floor as floor
from . import museum_outfit as kit
from . import museum_threshold as gate
from . import night_grid as g
from .chain_catalog import require
from .museum_floor import die
from .museum_follow import Tail


def trial(
    q,
    i,
    cards,
    alt,
    *,
    climbs=3,
    opened=True,
    regular=True,
    inspire="none",
    granted=5406,
    pace="now",
    warn=False,
):
    require(pace in ("now", "ledge"), "unsupported pace")
    seed = q["seed"]
    traveler = kit.roles(q, False, cards)[0]
    role = cards[kit.roster(q)[traveler]]
    require(role["name"] == "Ranger" and 1 <= climbs <= 64, "scope")
    p = floor.Party(seed, traveler, traveler, False, 7506, {traveler: role})
    initial = gate.cross(
        p,
        i,
        dict(at=7506, actor=role, stop="", jade=False),
        evidence.decision(evidence.Observation(7506, "carrier", True), [], "blocked"),
        alt=alt,
    )
    require(inspire in ("none", "first", "climb", "grasp"), "unknown encouragement")
    log = list(initial["events"])
    spent = False
    t = 7506
    course = prior.path(False, False)
    attempts = 0
    broke = not initial["got"] and initial["stop"] == "freed-at-door"
    in_hand = False
    idx = 0

    def finish(stop):
        return dict(
            at=t,
            stop=stop,
            broke=broke,
            attempts=attempts,
            events=log,
            index=idx,
            hasEgg=in_hand,
        )

    def missed(label, bonus, dc):
        nonlocal spent
        face = die(seed, i, label)
        if face + bonus >= dc:
            return False
        if (
            spent
            or inspire == "none"
            or t >= granted + 3600
            or t < granted
            or label.startswith("V12")
        ):
            return True
        climb = label.startswith("vent/climb")
        if inspire == "grasp" and climb or inspire == "climb" and not climb:
            return True
        extra = die(seed, i, "night/bardic/three", 6)
        spent = True
        log.append(
            [t, "inspire", label, face, bonus, dc, extra, face + bonus + extra >= dc]
        )
        return face + bonus + extra < dc

    def held(label):
        return missed(label, max(role["saves"]), 11)

    def escape(label):
        return not missed(label, max(role["athletics"], role["acrobatics"]), 11)

    if inspire != "none" and not initial["first"]:
        # Re-evaluate only when the prior sentry has a real action.
        # A spent Reaction stays spent even on an augmented save.
        log = []
        stop = False
        for kind in ("first", "leaving"):
            stop = held("wing/west/" + kind)
            log.append(
                [
                    t,
                    "grapple",
                    "west",
                    kind,
                    "action" if kind == "first" else "reaction",
                    (1, 7),
                    (2, 7 if kind == "first" else 6),
                    not stop,
                ]
            )
            if stop:
                break
        broke = stop and escape("wing/escape")
        initial["got"] = not stop
        if stop:
            log.append([t, "escape", "west", broke])
        else:
            log.append([t, "walk-in", prior.movement(prior.SOUTH, alt)])
            hold = held("wing/east/ready")
            log.append(
                [t, "grapple", "east", "ready", "reaction", (5, 5), (5, 4), not hold]
            )
            log.append([t, "snatch", 0, False])
    caught = []
    if not initial["got"]:
        if not broke:
            return finish("held-at-door")
        # The west sentry gets at most one Reaction. A grab already
        # made as an opportunity attack cannot be repeated before refresh.
        attacks = [a for a in log if a[1] == "grapple"]
        if not any(a[4] == "reaction" for a in attacks):
            hold = held("wing/west/leaving")
            log.append([t, "new-reaction", "west", hold])
            if hold:
                return finish("caught-again")
        charged = g.cost(tuple((x, y, 0) for x, y in prior.SOUTH), alt)
        require(charged <= 30, "approach too long")
        log.append([t, "finish-approach", charged])
        if not opened or not regular:
            return finish("needs-next-action")
        # One ordinary interaction for a person with free hands, only
        # where the door was already open. No second action for Dash.
        log.append([t, "take-after-escape", "free"])
        ready = held("wing/east/ready")
        log.append([t, "east-ready", ready])
        if ready:
            caught.append("east")
    else:
        if any(x[1] == "grapple" and x[2] == "east" and not x[-1] for x in log):
            caught.append("east")
    in_hand = True
    for name in ("west", "east"):
        if name in caught:
            continue
        h = held("wing/" + name + "/stone")
        log.append([t if initial["first"] else t + 6, "grab", name, h])
        if h:
            caught.append(name)
    t += 6
    if len(caught) > 1:
        return finish("double-hold")
    if caught:
        free = escape("after-door/escape" if broke else "wing/escape")
        log.append([t, "escape", free])
        if not free:
            return finish("held-with-egg")
    avoid = not caught
    log.append([t, "depart", "disengage" if avoid else "escape"])
    tail = Tail(course, seed, i, role, log)
    watcher = False
    wall = False
    contests = 0
    pos = g.STAND
    while t < 8142:
        if wall:
            hit = []
            contests += 1
            suffix = "" if contests == 1 else "/" + str(contests)
            for name in ("west", "east"):
                h = held("vent/wall/" + name + suffix)
                log.append([t, "wall-grab", name, h])
                if h:
                    hit.append(name)
            if len(hit) > 1:
                return finish("wall-holds")
            avoid = not hit
            if hit:
                free = escape("vent/wall-release" + suffix)
                log.append([t, "wall-release", free])
                if not free:
                    return finish("wall-hold")
            log.append([t, "wall-action", "disengage" if avoid else "escape"])
        budget = 30 if idx == 0 or wall else tail.stride() * 2
        left = budget
        started = idx
        odd = False
        failed = False
        while idx < len(course):
            e = course[idx]
            if pace == "ledge" and idx == 6 and left < 50 and idx > started:
                # The runner knows the distance through the duct and
                # down to the floor. Do not inspect the next sentry.
                log.append([t, "wait-near-lip", left])
                break
            fee, parity = e.debit(pos, odd, alt)
            if e.part == "drop":
                fee = 0
            if fee > left:
                break
            if idx == 1 and not avoid:
                for guard in ("west", "east"):
                    h = held("wing/" + guard + "/return")
                    log.append([t, "reaction", guard, pos, h])
                    if h:
                        return finish("caught-leaving")
            if e.part == "scale" and pos[2] == 0:
                label = (
                    "vent/climb" if not attempts else "vent/climb/" + str(attempts + 1)
                )
                face = die(seed, i, label)
                attempts += 1
                log.append([t, "scale", face, role["athletics"], attempts])
                if missed(label, role["athletics"], g.VENT.resolve("climb")[0]):
                    # A failed attempt spends this turn's chance to
                    # ascend. Guards act before the next attempt.
                    log.append([t, "no-purchase", pos, left])
                    failed = True
                    break
            if wall and e.part == "scale" and e.to[2] == 2 and not avoid:
                for guard in ("west", "east"):
                    h = held("vent/last/" + guard)
                    log.append([t, "wall-reaction", guard, h])
                    if h:
                        return finish("caught-on-wall")
            if watcher and e.part == "lower" and e.to[2] == 1:
                h = held("V12/ready")
                log.append([t, "catch-descent", h])
                if h:
                    return finish("caught-descending")
            if e.part == "drop" and pos == g.EDGE:
                log.append([t, "release-at-edge", pos])
            left -= fee
            idx += 1
            odd = parity
            pos = e.to
        log.append([t, "move", started, idx, budget, budget - left, pos])
        require(idx > started or failed, "no progress")
        if failed and attempts >= climbs:
            return finish("needs-climb")
        if pos == g.GROUND:
            t += 6
            return finish("street")
        wall = idx < 7 and pos[2] < 2
        if warn and idx == 6:
            watcher = True
            log.append([t, "heard-direction", idx])
        if wall:
            log.append([t, "pursuit-to-wall", pos, [(2, 6), (2, 7)]])
        if idx >= 8:
            if pos[2] > 0 and idx == 8:
                watcher = True
                log.append([t, "ready-below", pos, (-2, 6, 0), 25])
            else:
                hit = tail.follow(t, idx, watcher)
                if hit:
                    return finish(hit)
        t += 6
    raise ValueError("too many rounds")
