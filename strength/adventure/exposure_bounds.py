"""Credited harm requires evidence. Compare the same supported placement in both replays."""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from strength.adventure import foundry_window as fight
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/exposure-20261226"


@dataclass(frozen=True)
class Exposure:
    """Receipts supplied by the scenario adjudicator, never by a player's declaration.

    Unproved example cells are diagnostics. A complete set of possible
    outcomes may itself prove the verdict (e.g. the entire exit is covered).
    """

    observed: bool | None = None
    basis: str = "unlocated"

    def __post_init__(self):
        require(
            (self.observed is None and self.basis == "unlocated")
            or (
                type(self.observed) is bool
                and self.basis in ("source", "actual-path", "whole-region")
            ),
            "no reliable placement",
        )

    def settle(self, inside, outside, *, trials):
        require(
            isinstance(trials, dict)
            and len(trials) > 0
            and all(type(v) is bool for v in trials.values()),
            "no conditional evidence",
        )
        if self.observed is None:
            # Include no exposure even when every chosen sample was hit. Do
            # not infer safety from hand-picked samples that all happened to miss.
            return frozenset((inside, outside))
        return frozenset((inside if self.observed else outside,))


def paired(before, after):
    require(
        type(before) is type(after) is dict
        and before.keys() == after.keys()
        and before
        and all(type(t) is bool for v in (before, after) for t in v.values()),
        "unmatched geometry",
    )
    changes = [int(after[i]) - int(before[i]) for i in before]
    return min(changes), max(changes)


PLANS = {
    "spread": {},
    "short": {"help_mode": "short"},
    "leave": {"help_mode": "leave"},
    "leave-ward": {"help_mode": "leave", "guarded": True},
    "spare-tie": {"spare": True},
    "early-short": {"preposition": True, "help_mode": "short"},
    "midturn": {"midturn": True},
    "mid-short": {"midturn": True, "help_mode": "short"},
    "mid-leave": {"midturn": True, "help_mode": "leave"},
    "mid-ward": {"midturn": True, "help_mode": "leave", "guarded": True},
}


def parent(s):
    return {
        "short": "spread",
        "leave": "spread",
        "leave-ward": "leave",
        "spare-tie": "spread",
        "early-short": "spread",
        "mid-short": "midturn",
        "mid-leave": "midturn",
        "mid-ward": "mid-leave",
    }.get(s, s)


def calculate():
    # The two sample sites are paired diagnostics only. No initial square
    # was certified by the book. The broad control gives the bystander a
    # chance to stay clear, not a general exemption from area effects.
    source = fight.PUBLIC
    proof = json.loads((source / "evidence.json").read_bytes())
    file, _, h = proof["table"]
    require(
        file == "contact.csv"
        and sha((source / file).read_bytes()) == h
        and proof["source"] == sha(Path(fight.__file__).read_bytes())
        and proof["actors"] == fight.crew(),
        "changed opening",
    )
    old = {
        (c["grid"], c["decision"], c["position"], c["wave"]): c
        for c in fight.gate.jobs.data(source / file)
    }
    allrows = []
    show = {}
    markers = []
    for mode in fight.grid.MODES:
        sums = {}
        detail = {}
        for i, seed in enumerate(fight.SEEDS):
            wave = "a" if i < len(fight.SEEDS) // 2 else "b"
            groups = {}
            for plan, args in PLANS.items():
                observed = {
                    pos: fight.volley(seed, mode, pos, **args)
                    for pos in ("inline", "aside")
                }
                groups[plan] = observed
                locations = {k: v["caught"] for k, v in observed.items()}
                outcomes = Exposure().settle("resolve-area", "clear", trials=locations)
                require(len(outcomes) == 2, "diagnostic cells replaced scene evidence")
                for position, r in observed.items():
                    for w in ("all", wave):
                        detail.setdefault((mode, plan, position, w), Counter()).update(
                            {
                                k: int(r[k])
                                for k in (
                                    "caught",
                                    "dead",
                                    "protected",
                                    "helperDown",
                                    "defeated",
                                )
                            }
                        )
                for metric in ("caught", "dead", "protected", "helperDown", "defeated"):
                    a = {k: r[metric] for k, r in groups[parent(plan)].items()}
                    b = {k: r[metric] for k, r in observed.items()}
                    lo, hi = paired(a, b)
                    # Body and caster risk can be correlated. No synthetic
                    # hit can consume a slot or turn in the underlying replay.
                    if metric == "dead":
                        require(
                            all(
                                not r["dead"] or r["caught"] for r in observed.values()
                            ),
                            "unearned death",
                        )
                    if min(b.values()) != max(b.values()):
                        show.setdefault((mode, plan, metric), [seed, a, b])
                    markers.append(
                        (
                            mode,
                            seed,
                            plan,
                            metric,
                            tuple(a.values()),
                            tuple(b.values()),
                            lo,
                            hi,
                        )
                    )
                    for w in ("all", wave):
                        n = sums.setdefault((plan, metric, w), Counter())
                        n.update(
                            starts=1,
                            siteLow=int(min(b.values())),
                            siteHigh=int(max(b.values())),
                            disagreement=int(len(set(b.values())) > 1),
                            deltaLow=lo,
                            deltaHigh=hi,
                        )
        for key, counts in detail.items():
            require(
                all(t == int(old[key][k]) for k, t in counts.items()),
                "unreproduced case",
            )
        for (name, metric, w), c in sorted(sums.items()):
            require(
                c["siteHigh"] - c["siteLow"] == c["disagreement"], "crossed branches"
            )
            allrows.append(
                dict(
                    grid=mode,
                    plan=name,
                    comparedWith=parent(name),
                    metric=metric,
                    batch=w,
                    **dict(c),
                    actualPlaceKnown=False,
                    rankEligible=False,
                )
            )
    return allrows, [[*k, *v] for k, v in show.items()], digest(markers)


def run(directory=None):
    rows, example, h = calculate()
    meta = {
        "rankEligible": False,
        "source": sha(Path(__file__).read_bytes()),
        "previous": sha((fight.PUBLIC / "evidence.json").read_bytes()),
        "examples": digest(example),
        "sample": h,
    }
    if directory is not None:
        require(
            not directory.exists()
            and not directory.resolve().is_relative_to(ROOT.resolve()),
            "outside only",
        )
        directory.mkdir()
        meta["table"] = save(directory, "bounds", rows)
        (directory / "examples.json").write_bytes(encode(example))
        (directory / "evidence.json").write_bytes(encode(meta))
    else:
        prior = json.loads((PUBLIC / "evidence.json").read_bytes())
        f, n, h = prior.pop("table")
        require(
            prior == meta
            and f == "bounds.csv"
            and len(rows) == n
            and sha((PUBLIC / f).read_bytes()) == h
            and (PUBLIC / "examples.json").read_bytes() == encode(example)
            and fight.gate.jobs.data(PUBLIC / f)
            == [{k: str(v) for k, v in row.items()} for row in rows],
            "unverified sample",
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
