"""Which comparisons can these receipts actually support? Not a policy for a campaign."""

from dataclasses import dataclass, replace
from pathlib import Path
import sys, json
from strength.adventure.impact import Cause, Change, Decision, plan
from strength.storage import ROOT, checksum
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode


@dataclass(frozen=True)
class Offer:
    # These are proved or declared conditions, never preferences inferred from a win.
    cleric_ready: bool
    audible_quote: bool
    same_side: bool
    skilled: bool
    can_help: bool
    next_turn_started: bool
    cantrip_chosen: bool | None
    available_action: bool
    willing: bool
    touch: bool
    verbal: bool
    somatic: bool
    willing_to_concentrate: bool
    dispelled: bool
    maintained_until: int
    roll_at: int


def allowed(v):
    # A changed action order or a lost opening is outside this controlled contrast.
    require(v.roll_at == 42, "replay the new schedule")
    can_talk = v.cleric_ready and v.audible_quote and v.same_side
    help_action = can_talk and v.skilled and v.can_help and not v.next_turn_started
    cast = all(
        x is True
        for x in [
            v.cantrip_chosen,
            v.cleric_ready,
            v.willing,
            v.touch,
            v.verbal,
            v.somatic,
            v.willing_to_concentrate,
            v.available_action,
        ]
    )
    # A spell countered after the decision still occupies the action. No such
    # damaged prefix may be replaced with an unchanged no-cast trajectory.
    valid = cast and v.maintained_until > v.roll_at and not v.dispelled
    missing = (
        "separate-loadout"
        if v.cantrip_chosen is False
        else "unknown-selection"
        if v.cantrip_chosen is None
        else None
    )
    return dict(
        help=bool(help_action),
        attempt=cast,
        effective=valid,
        coverage=missing or ("replay" if cast and not valid else "controlled"),
        actions=int(cast) + int(bool(help_action)),
        reusableSuffix=not cast or valid,
        rankEligible=False,
    )


def affected(*, has_spell):
    cast = "Guidance:timing"
    take = "Guidance:choice"
    data = [
        Decision(
            "select",
            "build",
            frozenset({take}),
            frozenset({cast}),
            frozenset({"cleric"}),
        ),
        Decision(
            "assign",
            "assignment",
            frozenset({cast}),
            frozenset({"speaker"}),
            frozenset({"warlock", "cleric", "soulknife", "replacement"}),
        ),
        Decision(
            "plan",
            "reserve",
            frozenset({"speaker"}),
            frozenset({"touch", "concentration"}),
            frozenset({"cleric"}),
        ),
        Decision(
            "declare",
            "action",
            frozenset({"touch", "concentration"}),
            frozenset({"offer"}),
            frozenset({"cleric"}),
        ),
        Decision(
            "roll",
            "resolution",
            frozenset({"offer", "speaker"}),
            frozenset({"payment", "knack"}),
            frozenset({"warlock", "soulknife"}),
        ),
        Decision(
            "deliver",
            "resolution",
            frozenset({"payment"}),
            frozenset({"receipts"}),
            frozenset({"wizard", "warlock", "cleric", "soulknife", "replacement"}),
        ),
    ]
    return plan(
        [
            Change(
                "spell-before-help",
                Cause.STRATEGY,
                frozenset({cast if has_spell else take}),
            )
        ],
        data,
        complete=True,
    )


def audit():
    data = ROOT / "strength/adventure/bard_selection"
    files = [
        data / "community-evidence.json",
        data / "candidates.json",
        ROOT
        / "docs/work-notes/adventure-policy-evidence/wizard-selection-candidates.json",
    ]
    community, paths, wizard = [json.loads(p.read_bytes()) for p in files]
    require(
        paths["probabilityModel"] is None and wizard["population_weights"] is None,
        "review available weights",
    )
    records = community["sources"]
    require(
        all(
            v["actualSamplingPeriod"] is None
            and v["independentCharacterCount"] is None
            and v["populationProbability"] is None
            for v in records
        ),
        "sample provenance changed",
    )
    case = Offer(
        cleric_ready=True,
        audible_quote=True,
        same_side=True,
        skilled=True,
        can_help=True,
        next_turn_started=False,
        cantrip_chosen=True,
        available_action=True,
        willing=True,
        touch=True,
        verbal=True,
        somatic=True,
        willing_to_concentrate=True,
        dispelled=False,
        maintained_until=84,
        roll_at=42,
    )
    checks = {"declared": allowed(case)}
    for name in (
        "cleric_ready",
        "audible_quote",
        "same_side",
        "skilled",
        "can_help",
        "next_turn_started",
        "cantrip_chosen",
        "available_action",
        "willing",
        "touch",
        "verbal",
        "somatic",
        "willing_to_concentrate",
        "dispelled",
    ):
        checks["toggle-" + name] = allowed(
            replace(case, **{name: not getattr(case, name)})
        )
    checks["expired"] = allowed(replace(case, maintained_until=42))
    checks["unknown"] = allowed(replace(case, cantrip_chosen=None))
    return dict(
        files={p.name: checksum(p) for p in files},
        sources=len(records),
        known=community["accessedOn"],
        tracks=len(paths["candidates"]),
        rates={s: None for s in ("new", "held", "used")},
        assignment=affected(has_spell=True),
        growth=affected(has_spell=False),
        checks=checks,
        rankEligible=False,
    )


if __name__ == "__main__":
    Path(sys.argv[1]).write_bytes(encode(audit()))
