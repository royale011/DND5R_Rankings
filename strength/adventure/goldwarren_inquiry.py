"""From a rescue debrief to Uzoma's order. Times are elapsed ticks in one declared unit.

Inputs are observed events. Unspecified availability is never converted into a
reaction probability, a one-day deadline, free testimony or an arrest.
"""

from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache

from .chain_catalog import require
from .field_challenges import probability
from .social_actions import PRESS, Visit, assign, chance, first_contact, flags
from .social_evidence import Case, paths


def tick(*times):
    require(all(type(t) is int and t >= 0 for t in times), "non-negative integer clock required")


@dataclass(frozen=True)
class Window:
    # 0 is emergence. A deadline is inclusive. A departure or other actual
    # interruption prevents a hearing *at* that time as well as afterwards.
    report: int = 0
    deadline: int | None = None
    leaves: int | None = None

    def __post_init__(self):
        tick(self.report, *(n for n in (self.deadline, self.leaves) if n is not None))

    def open(self, now):
        tick(now)
        return (self.deadline is None or now <= self.deadline) and (self.leaves is None or now < self.leaves)


@dataclass(frozen=True)
class Witness:
    # No bedside interrogation is inferred from the party's earlier private tip.
    name: str
    ready: int | None
    until: int | None = None
    saw_drawing: bool = True
    describes_suspect: bool = True
    matches_description: bool = True

    def __post_init__(self):
        require(type(self.name) is str and self.name.strip(), "missing witness")
        tick(*(n for n in (self.ready, self.until) if n is not None))
        flags(self.saw_drawing, self.describes_suspect, self.matches_description)


@dataclass(frozen=True)
class Verifier:
    who: str
    available: int | None
    outbound: int
    interview: int
    relay: int
    authorized: bool = False
    trusted: bool = False
    delivered: bool = True
    released: int | None = None

    def __post_init__(self):
        require(self.who in ("Uzoma", "aide", "party"), "unknown checker")
        tick(
            self.outbound,
            self.interview,
            self.relay,
            *(n for n in (self.available, self.released) if n is not None),
        )
        require(self.interview > 0 and (self.who != "Uzoma" or self.relay == 0), "invalid interview")
        flags(self.authorized, self.trusted, self.delivered)

    def official(self):
        return self.who == "Uzoma" or self.who == "aide" and self.authorized and self.trusted


@dataclass(frozen=True)
class Receipt:
    status: str
    verifier: str | None = None
    spoke: int | None = None
    finished: int | None = None
    received: int | None = None

    @property
    def valid(self):
        return self.status == "confirmed"


def verify(window, miner, checker):
    """One authorized channel to the same identified witness. Do not shop for answers."""
    if not window.open(window.report):
        return Receipt("closed")
    if miner is None:
        return Receipt("missing")
    if checker is None or not checker.official():
        return Receipt("unverified")
    if checker.available is None or miner.ready is None:
        return Receipt("pending", checker.who)
    arrive = max(checker.available, window.report) + checker.outbound
    start = max(miner.ready, arrive)
    end = start + checker.interview
    receive = end + checker.relay
    if miner.until is not None and end > miner.until:
        return Receipt("witness-unavailable", checker.who)
    if checker.released is not None and receive > checker.released:
        return Receipt("interrupted", checker.who)
    if not checker.delivered:
        return Receipt("undelivered", checker.who, start, end)
    if not window.open(receive):
        return Receipt("late", checker.who, start, end, receive)
    if not (miner.saw_drawing and miner.describes_suspect and miner.matches_description):
        return Receipt("inconclusive", checker.who, start, end, receive)
    return Receipt("confirmed", checker.who, start, end, receive)


@dataclass(frozen=True)
class Brief:
    # Only things already learned or in the party's possession. No verification,
    # later search, future talk roll or time of the prince's eventual departure.
    cave: bool
    priest_page: bool
    prince_copy: bool
    admission: bool
    attack: bool
    miner_link: bool

    def __post_init__(self):
        flags(self.cave, self.priest_page, self.prince_copy, self.admission, self.attack, self.miner_link)

    def case(self, verified=False):
        return Case(
            self.cave,
            self.priest_page,
            self.prince_copy,
            self.admission,
            self.attack,
            self.miner_link,
            verified,
        )

    def request(self):
        if self.case().routes()["record"]:
            return "present"
        if self.case().routes()["witnesses"]:
            return "confirm"
        return "lead"


@dataclass(frozen=True)
class Order:
    action: str
    result: str
    receipt: Receipt
    hearing: int | None = None

    @property
    def held(self):
        return self.result == "detained"

    @property
    def open_issue(self):
        return self.result in ("lead", "awaiting", "absent")


def decide(brief, window, miner, checker, *, simbon, refuted, available=True):
    """A prior failed defense closes the printed route. A late answer cannot reopen it."""
    flags(simbon, available)
    require(refuted is None or type(refuted) is bool, "missing denial outcome")
    action = brief.request()
    no = Receipt("not-needed")
    if not available:
        return Order(action, "absent", no)
    if not window.open(window.report):
        return Order(action, "closed", no)
    if action == "lead":
        return Order(action, "lead", no)
    receipt = no
    hearing = window.report
    if action == "confirm":
        receipt = verify(window, miner, checker)
        if not receipt.valid:
            return Order(action, "closed" if receipt.status == "late" else "awaiting", receipt)
        hearing = receipt.received
    require(brief.case(receipt.valid).routes()["record"] and window.open(hearing), "no supported allegation")
    require(simbon or refuted is not None, "need the DC 12 response")
    return Order(action, "detained" if simbon or refuted else "left", receipt, hearing)


@dataclass(frozen=True)
class Contact:
    window: Window
    witness: Witness | None
    examiner: Verifier | None
    # Facts heard in the mine are independent of the later interview.
    heard: bool = True
    prior_description: bool = True
    saw_attack: bool = True
    can_press: bool = True
    kirina: bool = True
    simbon: bool = True
    attitude: str = "plain"

    def __post_init__(self):
        flags(self.heard, self.prior_description, self.saw_attack, self.can_press, self.kirina, self.simbon)
        require(self.attitude in ("plain", "hostile", "friendly"), "check attitude")


def persuade(team, skills, dc, attitude, advantage=False):
    i, k = assign(team, skills)
    s = team[i][k]
    return probability(s._replace(advantage=advantage or s.advantage), dc, attitude=attitude)


def support(team, visit, attitude):
    """The friendly opening applies to an ordinary appeal to Simbon, not to another NPC."""
    require(attitude in ("plain", "hostile", "friendly"), "unsupported attitude")
    plain = first_contact(team, visit)
    if attitude == "plain":
        return plain
    # The measured approaches here always hear the insult, with no partial reply.
    require(visit in (Visit(), Visit(public_duty=False), Visit(attends=False)), "unsupported contact")
    if visit.public_duty or not visit.attends:
        return plain
    return persuade(team, ("Persuasion",), 14, attitude)


@lru_cache(32768)
def hearing(team, meeting, visit, simbon_attitude, priest_page, prince_copy):
    """Exact probabilities conditional on arrival. Keep unresolved leads outside confirmed results."""
    flags(priest_page, prince_copy)
    has_miner = meeting.heard
    link = has_miner and meeting.prior_description
    found = F(1) if has_miner else chance(team, "Investigation", 14)
    friend = support(team, visit, simbon_attitude) * meeting.simbon
    totals = {
        k: F()
        for k in (
            "confessed",
            "requested",
            "verified",
            "heard",
            "detained",
            "left",
            "closed",
            "open",
            "delay",
        )
    }
    for cave, x in paths(found):
        basis = meeting.saw_attack or link or cave and (priest_page or prince_copy)
        for backing, y in paths(friend):
            confession = (
                persuade(team, PRESS, 14, meeting.attitude, backing)
                if (meeting.kirina and basis and meeting.can_press)
                else F()
            )
            for admitted, z in paths(confession):
                brief = Brief(cave, priest_page, prince_copy, admitted, meeting.saw_attack, link)
                mass = x * y * z
                totals["confessed"] += mass * admitted
                probe = decide(
                    brief,
                    meeting.window,
                    meeting.witness,
                    meeting.examiner,
                    simbon=backing,
                    refuted=True,
                    available=meeting.kirina,
                )
                totals["requested"] += mass * (
                    probe.action == "confirm" and probe.receipt.status != "not-needed"
                )
                totals["verified"] += mass * probe.receipt.valid
                if probe.hearing is None:
                    totals["open" if probe.open_issue else "closed"] += mass
                    continue
                totals["heard"] += mass
                totals["delay"] += mass * (probe.hearing - meeting.window.report)
                uphold = F(1) if backing else chance(team, PRESS, 12)
                totals["detained"] += mass * uphold
                totals["left"] += mass * (1 - uphold)
    require(sum(totals[k] for k in ("detained", "left", "closed", "open")) == 1, "lost outcome")
    require(totals["detained"] + totals["left"] == totals["heard"], "hearing mismatch")
    return totals
