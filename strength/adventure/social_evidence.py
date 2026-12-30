"""Two printed evidence chains. Conditional on the specified encounters, never an adventure-day score."""

from dataclasses import dataclass
from fractions import Fraction as F
from functools import lru_cache

from .chain_catalog import require
from .chain_windows import copy_note, evidence_count, hearing
from .social_actions import (
    LORE,
    PRESS,
    Visit,
    assign,
    chance,
    early_admission,
    first_contact,
    flags,
)


@dataclass(frozen=True)
class Library:
    # Constraints on this visit, not a guess at the popularity of theft.
    order: str = "leave"
    page_minutes: int = 15
    matching: bool = True
    rumor: bool = True
    scorpions: bool = True
    alley: bool = True

    def __post_init__(self):
        flags(self.matching, self.rumor, self.scorpions, self.alley)
        require(self.order in ("leave", "press-first", "take"), "unknown library action")
        require(type(self.page_minutes) is int and self.page_minutes >= 0, "invalid study window")


def take_page(*, recognized, reason, order, clean):
    """An attempt at theft must precede dismissal, even on a successful visit."""
    require(order in ("take", "leave", "press-first"), "unknown sequence")
    flags(recognized, reason, clean)
    attempt = recognized and reason and order == "take"
    return copy_note(attempt, clean)


@lru_cache(4096)
def library(team, scene):
    # Separate short procedures from the hour of inquiries and the 10-minute walk.
    fast = chance(team, "Persuasion", 14)
    lore = chance(team, LORE, 12)
    alley = chance(team, "Investigation", 14) * scene.alley
    summons = 1 - (1 - scene.scorpions * lore) * (1 - alley * lore)
    recognized = any(a[k].trained for a in team for k in LORE)
    reason = F(1) if scene.rumor else summons
    page = dismissed = F()
    if recognized and reason and scene.order == "take":
        quiet = chance(team, "Sleight", 12)
        for clean, weight in ((True, quiet), (False, 1 - quiet)):
            receipt = take_page(recognized=recognized, reason=True, order=scene.order, clean=clean)
            page += reason * weight * receipt["hasPage"]
            dismissed += reason * weight * receipt["dismissed"]
    study = page * (scene.page_minutes >= 15)
    return {
        "hour": 1 - fast,
        "alley": alley,
        "summons": summons,
        "recognized": F(recognized),
        "page": page,
        "dismissed": dismissed,
        "study": study,
        "understood": study * chance(team, LORE, 14),
        "page_match": page * scene.matching,
    }


@dataclass(frozen=True)
class Mine:
    # Missed the initial Perception check != witnessed the prince recover his paper.
    drop: str = "none"
    reachable: bool = True
    saw_recovery: bool = False
    take_from_person: bool = False
    survivor: bool = True
    witnessed_attack: bool = True
    can_press: bool = True
    prince_present: bool = True
    described_priest: bool = True
    keep_page: bool = True
    keep_copy: bool = True
    all_observe: bool = False
    # The miners are carried off for treatment. A private hint is not a public deposition.
    account: str = "private"

    def __post_init__(self):
        flags(
            self.reachable,
            self.saw_recovery,
            self.take_from_person,
            self.survivor,
            self.witnessed_attack,
            self.can_press,
            self.prince_present,
            self.described_priest,
            self.keep_page,
            self.keep_copy,
            self.all_observe,
        )
        require(self.drop in ("none", "prone", "unconscious", "opportunity"), "unknown paper event")
        require(self.account in ("private", "requested", "verified"), "missing witness disposition")
        require(self.survivor or self.account == "private", "no surviving witness")
        require(not self.saw_recovery or self.drop != "none", "no paper to recover")


def notice(team, scene):
    if scene.drop == "none":
        return F()
    if scene.all_observe:
        miss = F(1)
        for a in team:
            miss *= 1 - chance((a,), "Perception", 12)
        first = 1 - miss
    else:
        first = chance(team, "Perception", 12)
    return first


def paper(team, scene):
    # A look is not an interaction. Even a quick observer can be too far away.
    first = notice(team, scene) * scene.reachable
    later = chance(team, "Sleight", 14) if scene.saw_recovery and scene.take_from_person else F()
    return first + (1 - first) * later


@dataclass(frozen=True)
class Case:
    """What is in hand *before* Uzoma's order. A private denial of a charge is not proof."""

    cave: bool
    priest_page: bool
    prince_copy: bool
    admission: bool
    attack: bool
    miner_link: bool
    verified: bool

    def __post_init__(self):
        flags(
            self.cave,
            self.priest_page,
            self.prince_copy,
            self.admission,
            self.attack,
            self.miner_link,
            self.verified,
        )

    def routes(self):
        # 'record' is a proposal, never the result of rolling/averaging different DMs.
        match = self.cave and (self.priest_page or self.prince_copy)
        direct = match and self.admission
        pair = self.cave and self.priest_page and self.prince_copy
        corroboration = self.cave and self.admission and self.attack and self.miner_link
        return {
            "admission": direct,
            "inference": direct or (match and self.miner_link and self.attack),
            "witnesses": direct or corroboration,
            "twoPapers": direct or pair,
            "record": direct or pair or (corroboration and self.verified),
        }


def paths(prob):
    if prob:
        yield True, prob
    if prob != 1:
        yield False, 1 - prob


REGULAR = Visit()


@lru_cache(16384)
def gold(team, visit=REGULAR, desk=Library(), scene=Mine()):
    """All four can confer. The party has reached G5, left it and can speak to Uzoma.

    Full admission establishes responsibility. Compare proof rules *on the same
    actions*. Neither the post-arrest search nor the GM's private synopsis helps.
    """
    early = first_contact(team, visit)
    backing = early * scene.prince_present
    records = library(team, desk)
    copy = paper(team, scene)
    sheet = records["page_match"] * scene.keep_page
    notes = 1 - (1 - sheet) * (1 - copy * scene.keep_copy)
    find = chance(team, "Investigation", 14)
    runes = F(1) if scene.survivor else find
    lead = scene.survivor and scene.described_priest
    # G5 attack or a visible lead makes a question possible, not necessarily convincing.
    common = bool(scene.witnessed_attack or lead)
    results = {
        k: F()
        for k in (
            "pressed",
            "admission",
            "inference",
            "witnesses",
            "twoPapers",
            "record",
            "disputed",
            "believed",
        )
    }
    for aid, a in paths(backing):
        deny = F(1) if aid else chance(team, PRESS, 12)
        for note, b in paths(sheet):
            for slip, c in paths(copy * scene.keep_copy):
                for seen, d in paths(runes):
                    w = a * b * c * d
                    basis = common or ((note or slip) and seen)
                    testimony = chance(team, PRESS, 14, advantage=aid) if scene.can_press and basis else F()
                    results["pressed"] += w * testimony
                    for confessed, t in paths(testimony):
                        case = Case(
                            seen,
                            note,
                            slip,
                            confessed,
                            scene.witnessed_attack,
                            lead,
                            scene.account == "verified",
                        )
                        rules = case.routes()
                        if rules["record"]:
                            results["believed"] += w * t
                        for rule, backed in rules.items():
                            if backed:
                                results[rule] += w * t * deny
                        if any(rules.values()) and not rules["admission"]:
                            results["disputed"] += w * t * deny
    return dict(
        **records,
        encouraged=early,
        noticed=notice(team, scene),
        copy=copy,
        found=find,
        pointed=(1 - find) * scene.survivor,
        runes=runes,
        matched=runes * notes,
        **results,
    )


@dataclass(frozen=True)
class Custody:
    """Net inventory at the audience. The scholar's early answer is deliberately absent."""

    potions: int = 0
    scales: int = 0
    alchemist: bool = False
    spy: bool = True
    shelves: bool = True
    papers_retained: bool = True
    local: bool = False
    help_search: bool = False

    def __post_init__(self):
        flags(self.alchemist, self.spy, self.shelves, self.papers_retained, self.local, self.help_search)
        require(
            type(self.potions) is int
            and 0 <= self.potions <= 3
            and type(self.scales) is int
            and self.scales >= 0,
            "invalid inventory",
        )

    def items(self, found):
        flags(found)
        require(not found or self.shelves, "absent documents")
        return (
            ("potion",) * self.potions
            + ("scale",) * int(self.scales > 0)
            + ("alchemist",) * self.alchemist
            + ("papers",) * (found and self.papers_retained)
        )


def open_cabinet(*, identified, disarmed, save):
    # If the trap is noticed, it still needs a real countermeasure or a save.
    require(
        type(identified) is bool
        and type(disarmed) is bool
        and (save is None if disarmed else type(save) is int),
        "cabinet save",
    )
    return {"detected": identified, "incapacitated_rounds": 0 if disarmed or save >= 18 else 10, "potions": 3}


def release_dragon(*, key, tools, check):
    require(
        type(key) is bool
        and type(tools) is bool
        and (type(check) is int if not key and tools else check is None),
        "shackles procedure",
    )
    return key or (tools and check >= 18)


@lru_cache(8192)
def dynasty(team, custody=Custody(), *, roleplay=True, hears=True):
    """Conditional on reaching S3 and the audience, with explicitly retained S4 exhibits."""
    exchange = early_admission(team, roleplay=roleplay, hears=hears)
    lead, _ = assign(team, ("Investigation",))
    helper = custody.help_search and any(i != lead and a["Investigation"].trained for i, a in enumerate(team))
    found = chance(team, "Investigation", 12, advantage=helper) * custody.shelves
    background = F(1) if custody.local else chance(team, "History", 12)
    confession = chance(team, PRESS, 18) if custody.spy else F()
    appeal = chance(team, "Persuasion", 20)
    automatic = full = argued = win = F()
    for success, w in ((True, found), (False, 1 - found)):
        if not w:
            continue
        n = evidence_count(custody.items(success))
        # Distinguish sufficient items from the effort of getting a reluctant witness.
        enough = n >= 3
        automatic += w * enough
        full += w * confession * (not enough)
        argued += w * ((1 - confession) * (n == 2) + confession * (n == 1))
        win += w * hearing(n, confession, appeal)
    return dict(
        **exchange,
        helped=F(helper and custody.shelves),
        documents=found,
        history=found * background,
        kept=found * custody.papers_retained,
        sufficient=automatic,
        full=full,
        appeal=argued,
        accepted=win,
        other_appeal_open=1 - win,
    )
