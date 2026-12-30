"""Propose commitments for an immediate AND prerequisite. No engine, roster, RNG or score."""

from dataclasses import dataclass
from itertools import product


@dataclass(frozen=True, slots=True)
class Person:
    identity: int
    start: tuple
    meeting: tuple
    speed: int
    free: int
    handle: bool
    attempt: bool


@dataclass(frozen=True, slots=True)
class Need:
    item: str
    owner: int | None
    transfer_load: int
    window: str


@dataclass(frozen=True, slots=True)
class Action:
    actor: int
    handoff_rounds: int
    weight: int


def feet(a, b, alternate):
    v = sorted((abs(x - y) for x, y in zip(a, b, strict=True)), reverse=True)
    if len(v) != 3 or any(d % 5 for d in v):
        raise ValueError("unpriced distance")
    return v[0] + (5 * (v[1] // 10) if alternate else 0)


def supports(team, need, alternate):
    """One person already holds the object or may receive it. Unheld objects require an attempt."""
    if type(need.transfer_load) is not int or need.transfer_load < 0:
        raise ValueError("unpriced object")
    if need.owner is None:
        # Zero additional handoff rounds. The actual attempt (including a failed
        # action or a later backup) is resolved at the engine, never here.
        return tuple(
            Action(p.identity, 0, need.transfer_load)
            for p in team.values()
            if p.attempt
        )
    if need.owner not in team:
        raise ValueError("unknown carrier")
    sender = team[need.owner]
    options = []
    for p in team.values():
        if p.identity == need.owner:
            options.append(Action(p.identity, 0, 0))
        elif (
            sender.handle
            and p.handle
            and feet(sender.meeting, p.meeting, alternate) <= 5
        ):
            options.append(Action(p.identity, 1, need.transfer_load))
    return tuple(options)


def discover(people, needs, required, window, time, alternate):
    """Join only direct inputs of this delivery, never indirectly shared resources."""
    team = {p.identity: p for p in people}
    if (
        len(team) != len(people)
        or not 1 <= len(team) <= 4
        or len({p.meeting for p in people}) != len(team)
        or len({p.start for p in people}) != len(team)
        or type(time) is not int
        or time < 0
        or type(alternate) is not bool
        or len(set(required)) != len(required)
        or not 1 <= len(required) <= 2
    ):
        raise ValueError("outside local scope")
    for p in people:
        if (
            type(p.handle) is not bool
            or type(p.attempt) is not bool
            or type(p.speed) is not int
            or type(p.free) is not int
            or len(p.start) != 3
            or len(p.meeting) != 3
            or p.free < 0
            or p.speed < 0
            or p.start[2] != p.meeting[2]
            or 2 * feet(p.start, p.meeting, alternate) > p.speed
        ):
            raise ValueError("unwitnessed meeting")
    terms = [n for n in needs if n.item in required and n.window == window]
    index = {n.item: n for n in terms}
    if len(index) != len(terms) or set(index) != set(required):
        raise ValueError("missing or ambiguous immediate requirement")
    offers = tuple(supports(team, index[k], alternate) for k in required)
    accepted = []
    examined = 0
    for terms in product(*offers):
        examined += 1
        expense = sum(x.handoff_rounds for x in terms)
        if expense > time:
            continue
        burden = {}
        for a in terms:
            burden[a.actor] = burden.get(a.actor, 0) + a.weight
        if all(z <= team[k].free for k, z in burden.items()):
            accepted.append((*[a.actor for a in terms], expense))
    return offers, examined, tuple(sorted(accepted))
