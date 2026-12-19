"""Decide what can be said from shared facts, before inspecting a DC or a later scene."""

from dataclasses import dataclass, replace
from fractions import Fraction as F
from functools import lru_cache

from .chain_catalog import require
from .field_challenges import probability


def flags(*facts):
    require(all(type(x) is bool for x in facts), "missing observed condition")


PRESS = ("Persuasion", "Intimidation")
LORE = ("Arcana", "Religion")


@lru_cache(16384)
def assign(team, skills):
    """One leader. Prefer the highest expected total, then the safer minimum.

    The party knows its own bonuses, not the DC. A basic check has no Help or
    consumables. Do not select a speaker retrospectively by their actual roll.
    """

    def priority(entry):
        i, k = entry
        s = team[i][k]
        return (40 * s.modifier + s.floor * (s.floor - 1), s.modifier + s.floor)

    return max(((i, k) for i in range(len(team)) for k in skills), key=priority)


def chance(team, skills, dc, *, advantage=False):
    i, k = assign(team, (skills,) if isinstance(skills, str) else skills)
    check = team[i][k]
    return probability(check._replace(advantage=advantage or check.advantage), dc)


@dataclass(frozen=True)
class Conversation:
    """Facts actually perceived by, or conveyed to, this speaker."""

    present: bool = True
    after_library: bool = True
    heard_assessment: bool = True
    heard_doubt: bool = False
    heard_responsibility: bool = False
    envy: bool = False
    priest_hostile: bool = False
    rescue_confirmed: bool = False
    opportunity: str = "none"

    def __post_init__(self):
        flags(
            self.present,
            self.after_library,
            self.heard_assessment,
            self.heard_doubt,
            self.heard_responsibility,
            self.envy,
            self.priest_hostile,
            self.rescue_confirmed,
        )
        require(self.opportunity in ("none", "declined", "completed"), "unverified demonstration")
        require(not self.rescue_confirmed or self.heard_doubt, "missing conversation")
        require(self.opportunity != "completed" or self.heard_doubt, "missing invitation")

    def action(self, policy):
        require(policy in ("regular", "experienced", "check"), "unknown conversation policy")
        if not self.present or not self.after_library:
            return "none"
        if not self.heard_doubt:
            if self.heard_assessment:
                return "ask-assessment"
            if self.priest_hostile or self.envy:
                return "ask-concern"
            return "none"
        if policy != "check":
            if self.heard_responsibility or self.rescue_confirmed:
                return "remind-duty"
            if policy == "experienced" and self.opportunity == "completed":
                return "acknowledge-lead"
        return "encourage"

    def answer(self, *, heard_doubt, confirmed=False):
        # The printed question elicits doubt. A different approach needs its own reply.
        require(self.action("regular") in ("ask-assessment", "ask-concern"), "no open question")
        return replace(self, heard_doubt=heard_doubt, rescue_confirmed=confirmed)


def respond(team, conversation, policy="regular"):
    move = conversation.action(policy)
    if move in ("remind-duty", "acknowledge-lead"):
        return F(1)
    if move == "encourage":
        return chance(team, "Persuasion", 14)
    return F(0)


@dataclass(frozen=True)
class Visit:
    # A question in the text is distinct from a project's optional follow-up.
    public_duty: bool = True
    heard_assessment: bool = True
    attends: bool = True
    followup: str = "unavailable"
    leadership: str = "none"
    policy: str = "regular"

    def __post_init__(self):
        flags(self.public_duty, self.heard_assessment, self.attends)
        require(self.policy in ("regular", "experienced", "check"), "unknown approach")
        require(self.followup in ("unavailable", "doubt", "confirmed"), "unrecorded reply")
        require(self.leadership in ("none", "declined", "completed"), "unrecorded leadership")
        require(
            self.leadership == "none"
            or self.policy == "experienced"
            and self.attends
            and self.heard_assessment
            and not self.public_duty
            and self.followup != "confirmed",
            "need the experienced invitation after hearing doubt",
        )


@lru_cache(8192)
def first_contact(team, visit):
    """Walk, library and private question. No leaked future check or mine result."""
    envy = chance(team, "Insight", 15)
    hostility = chance(team, "Insight", 14)
    total = F()
    for jealous, w in ((True, envy), (False, 1 - envy)):
        for hostile, z in ((True, hostility), (False, 1 - hostility)):
            c = Conversation(
                present=visit.attends,
                heard_assessment=visit.heard_assessment,
                heard_responsibility=visit.public_duty,
                envy=jealous,
                priest_hostile=hostile,
            )
            move = c.action(visit.policy)
            if move == "ask-assessment":
                c = c.answer(
                    heard_doubt=True, confirmed=visit.followup == "confirmed" and (jealous or hostile)
                )
            elif move == "ask-concern" and visit.followup != "unavailable":
                c = c.answer(heard_doubt=True, confirmed=visit.followup == "confirmed")
            if c.heard_doubt and c.action(visit.policy) == "encourage":
                c = replace(c, opportunity=visit.leadership)
            total += w * z * respond(team, c, visit.policy)
    return total


def scholar(caught, *, heard_slip, can_press, insist, roleplay):
    """A brush-off always precedes the second question. Neither route is a confession."""
    flags(caught, heard_slip, can_press, insist, roleplay)
    if not can_press or not (caught or heard_slip):
        return "none"
    if not insist:
        return "brush-off"
    if not roleplay:
        return "intimidate"
    return "ask-about-potions" if caught else "ask-about-blessing"


def early_admission(team, *, present=True, hears=True, can_press=True, insist=True, roleplay=True):
    """All present together. A missed observation triggers the printed mutter."""
    flags(present, hears, can_press, insist, roleplay)
    if not present:
        return {"noticed": F(), "slip": F(), "admitted": F()}
    caught = chance(team, "Insight", 14)
    admitted = F()
    for noticed, w in ((True, caught), (False, 1 - caught)):
        move = scholar(
            noticed, heard_slip=hears and not noticed, can_press=can_press, insist=insist, roleplay=roleplay
        )
        if move == "intimidate":
            admitted += w * chance(team, "Intimidation", 16)
        elif move.startswith("ask-about-"):
            admitted += w
    return {"noticed": caught, "slip": (1 - caught) * hears, "admitted": admitted}
