"""Matched opportunity tests; a player never presses the panel because of a hidden clue."""

from dataclasses import replace
from fractions import Fraction as F
from functools import lru_cache

from .chain_catalog import require
from .goldwarren_floor import Floor, acquisition
from .goldwarren_inquiry import Contact, Verifier, Window, Witness, hearing
from .social_actions import Visit
from .social_evidence import Library, library, paths

# Durations are probes in minutes, not text in the adventure.
OWN = Verifier("Uzoma", 0, 1, 2, 0)
AIDE = Verifier("aide", 0, 1, 2, 2, authorized=True, trusted=True)
WAIT = Witness("Zihaya", 30)
OPEN = Contact(Window(), WAIT, AIDE)
PRIVATE = replace(OPEN, examiner=None)
PANEL = Floor("panel")
NEUTRAL = Visit()
DOUBT = Visit(public_duty=False)
TAKE = Library("take")
LEAVE = Library()


def timelines():
    return {
        "self": replace(OPEN, examiner=OWN),
        "delegate": OPEN,
        "busy": replace(OPEN, examiner=replace(OWN, available=45)),
        "ready": replace(OPEN, witness=replace(WAIT, ready=0)),
        "pending": replace(OPEN, witness=replace(WAIT, ready=None)),
        "untrusted": replace(OPEN, examiner=replace(AIDE, trusted=False)),
        "messageLost": replace(OPEN, examiner=replace(AIDE, delivered=False)),
        "private": PRIVATE,
        "disagrees": replace(OPEN, witness=replace(WAIT, matches_description=False)),
        "own32": replace(OPEN, examiner=OWN, window=Window(deadline=32)),
        "delegate32": replace(OPEN, window=Window(deadline=32)),
        "delegate34": replace(OPEN, window=Window(deadline=34)),
        "busy34": replace(OPEN, examiner=replace(OWN, available=45), window=Window(deadline=34)),
        "gone34": replace(OPEN, window=Window(leaves=34)),
        "gone35": replace(OPEN, window=Window(leaves=35)),
    }


@lru_cache(16384)
def conclude(team, meeting, visit, manner, page, copy):
    """The same party can pass on first-hand observations while reunited."""
    total = {}
    for have_page, a in paths(page):
        for have_copy, b in paths(copy):
            for k, v in hearing(team, meeting, visit, manner, have_page, have_copy).items():
                total[k] = total.get(k, F()) + a * b * v
    return total


def resolve(seats, meeting, scene, *, feet, desk=LEAVE, visit=NEUTRAL, manner="friendly"):
    team = tuple(s.actor for s in seats)
    early = library(team, desk)
    paper = acquisition(seats, scene, feet)
    decision = conclude(team, meeting, visit, manner, early["page_match"], paper["kept"])
    return {**paper, **decision, "dismissed": early["dismissed"]}


@lru_cache(None)
def survey(seats, near, reach, rubble):
    team = tuple(s.actor for s in seats)
    cache = {}

    def trial(meeting, scene=PANEL, feet=near, desk=LEAVE, visit=NEUTRAL, manner="friendly"):
        if (scene, feet) not in cache:
            cache[scene, feet] = acquisition(seats, scene, feet)
        loot = cache[scene, feet]
        return conclude(team, meeting, visit, manner, library(team, desk)["page_match"], loot["kept"])

    plain = trial(OPEN, Floor())
    record = trial(OPEN)
    private = trial(PRIVATE)
    table = cache[PANEL, near]
    timed = replace(OPEN, window=Window(deadline=32))
    narrow = trial(timed)
    # Holding all non-paper facts constant isolates the effect of physical evidence.
    require(
        record["detained"] == plain["detained"] and private["detained"] == narrow["detained"],
        "unexpected closure on witness route",
    )

    def gate(scene, feet):
        return trial(PRIVATE, scene, feet)["detained"]

    both = trial(OPEN, desk=TAKE)
    doubt = trial(OPEN, visit=DOUBT)
    return {
        "noDrop": plain["detained"],
        "noDropWait": plain["delay"],
        "drop": table["drop"],
        "spotted": table["noticed"],
        "heldCopy": table["kept"],
        "paper": private["detained"],
        "paperOpen": private["open"],
        "supported": record["detained"],
        "awaited": record["verified"],
        "wait": record["delay"],
        "closed32": narrow["closed"],
        "open": record["open"],
        "self": trial(replace(OPEN, examiner=OWN))["detained"],
        "noReport": trial(replace(OPEN, examiner=replace(AIDE, delivered=False)))["detained"],
        "untrusted": trial(replace(OPEN, examiner=replace(AIDE, trusted=False)))["detained"],
        "kirinaFirst": gate(replace(PANEL, before=False), near),
        "separateRecovery": gate(replace(PANEL, before=False, saw_recovery=True, steal_later=True), near),
        "opportunity": gate(Floor("opportunity"), near),
        "dim": gate(replace(PANEL, light="dim"), near),
        "dark": gate(replace(PANEL, light="dark"), near),
        "observerFalls": gate(replace(PANEL, observer_on_table=True), reach),
        "reach": gate(PANEL, reach),
        "spentBonus": gate(replace(PANEL, bonus_free=False), reach),
        "dashBonus": acquisition(seats, PANEL, reach)["bonus"],
        "dash": gate(replace(PANEL, spare_action=True), reach),
        "rubble": gate(PANEL, rubble),
        "bothSources": both["detained"],
        "bothWait": both["delay"],
        "pageOnly": trial(PRIVATE, Floor(), desk=TAKE)["detained"],
        "dismissed": library(team, TAKE)["dismissed"],
        "noMiner": trial(replace(OPEN, witness=None, heard=False))["detained"],
        "noAttack": trial(replace(OPEN, saw_attack=False))["detained"],
        "noAttackOpen": trial(replace(OPEN, saw_attack=False))["open"],
        "doubt": doubt["detained"],
        "left": doubt["left"],
        "plainDoubt": trial(OPEN, visit=DOUBT, manner="plain")["detained"],
        "hostile": trial(replace(OPEN, attitude="hostile"))["detained"],
        "friendly": trial(replace(OPEN, attitude="friendly"))["detained"],
    }
