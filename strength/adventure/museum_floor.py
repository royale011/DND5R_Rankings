"""Turn-scale V9 approach. One active investigator and optionally one waiting carrier."""

from dataclasses import dataclass
from functools import lru_cache

from . import museum_evidence as e
from . import wing_turn
from .chain_catalog import require
from .handoff_audit import draw

# Alternative positions are controls. They are not weighted as attendance data.
POSTS = {
    "middle": ((4, 10), (6, 10)),
    "side": ((4, 9), (4, 11)),
    "corner": ((3, 9), (3, 11)),
}


@lru_cache(maxsize=65536)
def die(seed, repeat, scope, n=20):
    return draw(["Varkenbluff/approach/v1", seed, repeat, scope], size=n)


@dataclass(frozen=True)
class Party:
    seed: int
    opener: str
    carrier: str
    kit: bool
    start: int
    roster: dict


def party(v, profiles):
    team = {}
    for slot, known, state in v["team"]:
        if state["at"] != "bay":
            continue
        p = profiles[known["name"]]
        require(
            known["selection"] == p["source"]
            and state["hp"] == p["hp"]
            and not state["dead"]
            and state["match"]
            and state["tool"] == known["tools"]
            and p["speed"] == 30,
            "invented resident",
        )
        team[slot] = p | dict(tool=state["tool"])
    o, c = v["route"]["opener"], v["route"]["carrier"]
    require(
        set(team) == {o, c} and v["at"] == v["route"]["departure"] == 7506,
        "wrong staging",
    )
    return Party(v["q"]["seed"], o, c, team[o]["tool"], v["at"], team)


def turncost(path, alt):
    return wing_turn.movement(path, alt)


def wins(actor, party, repeat, room, *, continuing=False):
    key = "case" if continuing else room
    pc = die(party.seed, repeat, key + "/runner") + actor["dex"]
    opposition = die(party.seed, repeat, room + "/group") + 1
    return (
        pc > opposition
        or pc == opposition
        and die(party.seed, repeat, room + "/tie", 2) == 1
    )


def roll_guard(p, n, actor, label):
    return die(p.seed, n, label) + max(actor["saves"]) >= 11


def cabinet(
    p, n, post, door="prior", *, alt=False, quiet=True, glass=False, pursue=True
):
    # Moment of exposure. Quiet attempt is made behind a solid door, not
    # in view in the neck of the gallery. A successful roll does not erase sight.
    require(post in POSTS and door in ("prior", "same"), "unknown gallery")
    who = p.roster[p.opener]
    others = p.opener != p.carrier
    observers = POSTS[post]
    trace = []

    def log(t, event, *details):
        trace.append((t, event, *details))

    t = p.start
    if quiet:
        for j in range(10):
            face = die(p.seed, n, "hide/" + str(j))
            t += 6
            log(t, "hide", face, who["stealth"])
            if face + who["stealth"] >= 15:
                break
        else:
            return dict(events=trace, stop="wait-in-cover")
    # The next routine change is 7800. No knowledge of that boundary for the PC.
    require(t < 7800, "patrol moves again")
    log(t, "open-south", "free")
    if door == "prior":
        t += 6
    # At the very mouth, the wall blocks a look down the passage, except
    # from an angle through BOTH edges of the doorway.
    junction = any(e.from_10(i, e.JUNCTION) for i in observers)
    at_case = any(e.from_10(i, e.GLASS) for i in observers)
    clear = any(e.from_10(i, e.GLASS) and e.from_10(i, e.JADE) for i in observers)
    # The southern door itself can be seen from the close southern
    # corner in V10. Only the unobstructed posture uses this ray.
    exposed = junction or not quiet or any(e.southern_sight(i) for i in observers)
    log(t, "cross-mouth", exposed, at_case, clear)
    begin = t
    tool = p.kit and not glass
    # A guard who sees an intruder can question or approach. Initiate a
    # grab only once the interference is identified. No reaction out of turn.
    lead = wins(who, p, n, "case")
    # The move to the case and the interaction do not consume separate rounds.
    path = [e.SOUTH, e.JUNCTION, e.GLASS]
    log(t, "approach", turncost(path, alt), lead)
    sources = []
    if not tool:
        log(t, "smash", "action")
        sources.append(e.Witness(t, e.GLASS))
    else:
        for attempt in range(1, 11):
            roll = die(p.seed, n, "lock/" + str(attempt))
            log(t, "pick", roll, who["dex"] + 2)
            if roll + who["dex"] + 2 >= 10:
                break
            if exposed:
                log(t, "question", "still at case")
                return dict(events=trace, stop="visible-retry")
            t += 6
        else:
            return dict(events=trace, stop="case-retry")
    # Voices only report personally observed acts. Glass is audible locally,
    # even if a case obscures the person who broke it.
    free = t > begin or door == "prior"
    alert = not tool or exposed
    call = t + 6 * int(not lead)
    if alert:
        # After the runner, same round; before the runner, next round.
        # Only a positive sighting links this person to the incident.
        detail = clear
        log(call, "call", "clothing" if detail else "unspecified")
        sources.append(
            e.Witness(call, observers[0], True, "coat" if detail else "", detail)
        )
    # If the door already cost the free interaction, the jade is still in
    # the case when the guard can act. The first guard occupies the junction.
    blocked = alert and not free
    if blocked:
        log(call, "occupy", turncost([observers[0], (3, 10), e.JUNCTION], alt))
        held = not roll_guard(p, n, who, "case/grab")
        log(call, "grab", held)
        t += 6
        log(t, "take-jade", "free")
        # A successful shove makes the one adjacent guard release the grip.
        # It also clears the occupied square. No passage through an opponent.
        resisted = die(p.seed, n, "case/shove") + 1 >= 10 + who["power"]
        log(t, "shove", resisted)
        if resisted:
            return dict(events=trace, stop="blocked")
    else:
        if not free:
            t += 6
        log(t, "take-jade", "free")
    log(
        t,
        "return",
        turncost(path + path[-2::-1] if free and t == begin else path[::-1], alt),
    )
    # One northbound square remains. The free interaction is already spent
    # picking up the jade. The northern door is still shut.
    if others:
        # The waiting partner takes it as an action, at five feet. If
        # she acted earlier, she readied the interaction for the return.
        carrier = p.roster[p.carrier]
        log(t, "pass-jade", p.opener, p.carrier, "adjacent")
    else:
        carrier = who
        # A guard shoved east can still reach the southern square before the
        # runner leaves it. Crossing to the north leaves that reach.
        if blocked:
            escape = roll_guard(p, n, who, "case/exit")
            log(t, "case-reaction", escape)
            if not escape:
                return dict(events=trace, stop="caught-south")
        log(t, "north-square", 5)
    # One guard can advance down a witnessed route. The second covers
    # the case. No short cut through the opener or an undiscovered door.
    chasing = False
    if pursue and clear and not blocked:
        lane = (observers[0], (3, 10), e.JUNCTION)
        if others:
            # The recipient is behind the opener. Do not target the new carrier.
            log(call, "trail-to-mouth", turncost(lane, alt), p.opener)
            log(call, "hold-opener", not roll_guard(p, n, who, "case/handoff"))
        else:
            feet = turncost((*lane, e.SOUTH), alt)
            require(feet <= 30, "pursuit")
            log(call, "trail-to-south", feet, p.opener)
            if not roll_guard(p, n, who, "case/south"):
                log(call, "held-in-passage")
                return dict(
                    events=sorted(trace, key=lambda event: event[0]), stop="lower-hold"
                )
            chasing = True
    t += 6
    log(t, "north-door", p.carrier)
    if chasing:
        escaped = roll_guard(p, n, who, "case/departing")
        log(t, "pursuit-grab", e.SOUTH, e.NORTH, escaped)
        if not escaped:
            return dict(
                events=sorted(trace, key=lambda event: event[0]), stop="held-in-sight"
            )
    return dict(
        events=sorted(trace, key=lambda event: event[0]),
        stop="",
        at=t,
        actor=carrier,
        alert=alert,
        sources=sources,
        others=others,
        near=blocked,
        lead=lead,
        chasing=chasing,
    )


def legacy(b, v):
    # Historical continuation only: leave the same-second sighting contested.
    z = e.history(v)
    t = z["entered"]
    sources = []
    if z["glass"] is not None:
        sources = [
            e.Witness(z["glass"], e.GLASS),
            e.Witness(z["firstPossibleCall"], e.GLASS, True, "coat", True),
        ]
    return dict(
        events=[],
        stop="",
        at=t,
        actor=b.roster[b.carrier],
        sources=sources,
        alert=bool(sources),
        others=b.opener != b.carrier,
        near=False,
        lead=False,
    )


def signal(
    p,
    c,
    voice,
    *,
    chase=False,
    distinct=True,
    cordon=False,
    known=False,
    observer=e.WEST,
    look=True,
):
    # Public description matches what guards can observe here. A fresh carrier
    # never inherits the original runner's coat. A label is not a true identity.
    t = c["at"]
    marker = "other" if c["others"] else "coat"
    if not distinct:
        marker = "plain"
    trail = ()
    if chase and c["alert"] and not c["others"]:
        trail = (
            (t - 6, marker, "V9", e.NORTH, e.SOUTH, e.WEST, True, True),
            (t, marker, "V9", e.LIP, e.NORTH, e.WEST, True, True),
        )
    sources = c["sources"]
    if cordon:
        from dataclasses import replace

        # Independent control: only an actual observer of the route can
        # call for that particular passage to be held.
        sources = [
            replace(z, screened_exit=True, orders=True) if z.alert and z.detail else z
            for z in sources
        ]
    visible = ()
    if c.get("chasing") and look:
        visible = (
            t,
            marker,
            "V9",
            e.SOUTH,
            e.NORTH,
            observer,
            True,
            True,
            "pursuit-grab",
        )
    return e.decision(
        e.Observation(t, marker, True, trail, True, visible),
        sources,
        voice,
        exit_known=known,
    )


def profiles(root):
    import json

    from . import museum_signal
    from .continuity_edition import opened

    path = museum_signal.build(root)
    card = json.loads(opened(path)["card.json"])
    packet = json.loads(opened(path.parent / card["native"])["packet.json"])[
        "selections"
    ]
    out = {}
    for name in ("Rogue", "Fighter", "Ranger", "Artificer", "Bard", "Wizard", "Cleric"):
        role = card["roles"][name]
        p = packet[name + ":1:0:0:0:0"]["profile"]
        require(
            p["level"] == 1
            and p["speed"] == 30
            and role["dex"] == p["stat"][1]
            and role["power"] == p["stat"][0],
            "not the reviewed profile",
        )
        # The packet carries no Acrobatics column. The limited actor may use
        # the raw ability for an untrained escape, or its actual Athletics total.
        out[name] = dict(
            speed=p["speed"],
            dex=role["dex"],
            power=role["power"],
            skill=role["sleight"],
            saves=p["save"][:2],
            source=role["selection"],
            hp=p["hp"],
            escape=max(p["skills"][0], role["dex"]),
            stealth=p["skills"][1],
        )
    return out
