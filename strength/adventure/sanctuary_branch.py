"""Separate the loss-conditional pursuit from a successful defense. Never score a skipped scene twice."""

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as F

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest

if __package__:
    from . import mission_registry as active
else:
    import mission_registry as active

PRIOR = ROOT / "docs/work-notes/continuity-20261220"
BOOK = "adventure/adventure-veor.json"
CITES = {
    "2/7/1/5/3/0": "f5c364ee91553f3154017b9cb1c43c5e7f82111ef279f8a523f59aeb4435ab55",
    "9/4/3": "d8917b23c3ea579782dcb3682ada4f64c5cfb79f904a9e94fd3208d1a033a36a",
    "9/4/5/0": "ee2777e6f9c7ec4ce427248e8b7a99ec4a8364eb0f01537d4fabe3b3e158ba88",
    "9/4/5/1/0": "fb0579533ee80005d025e149ac3f9f2b1a18107ef0b118d276857b832e13aebe",
    "9/4/5/2/3/1": "e3b7bb8490e47dc7e922db2764a2b899ef0ba424efe478f4b8d54e99f30766f5",
    "9/4/5/3/0": "2fba2682c39e2d226f826b6b2fa6d64d93480ab8aebc43305cc3d054bc9e778e",
    "9/4/5/3/2": "81d7150e81c2bc159050f9d9e81e9ecd72a7b4569c52e015437bf22519bdc8ca",
    "9/5/2": "f8b4117e40072d17f255d132693f6f5c4f68a72b93977cd1800751204d7cef08",
    "9/3/3/0": "94f0e63541faef3b9c645a4a0d0cfddfa55814e53ee12e55f858724eb4c0d180",
    "9/5/4/8/1/0": "3ae180988befa1743836ff8ab05375fca059aed8ff810b7defb1bc00af21658b",
    "10/2/2/0": "7e2ff7e1d9d486785dd3a1f6cd1ceaa81724fb272da7fac61caddddd6bbad4e0",
    "10/3/0": "45de567b2e95da7d67051838557e7a55b21c1a67a3df6cdb8c4453591a535fa8",
}


def checked():
    for k, h in CITES.items():
        require(
            digest(read(BOOK, "/adventureData/0/data/" + k.replace("/", "/entries/")))
            == h,
            "changed chapter: " + k,
        )
    return CITES


@dataclass(frozen=True)
class Sanctuary:
    # Recorded results. None is still unresolved. Not seeing a branch isn't False.
    carried_away: bool | None
    arrived_after_theft: bool | None
    defeated_here: bool
    secured_rod: bool
    location_heard: bool
    heard_malaina: bool | None

    def __post_init__(self):
        require(
            all(
                type(t) is bool
                for t in (self.defeated_here, self.secured_rod, self.location_heard)
            )
            and all(
                t is None or type(t) is bool
                for t in (
                    self.carried_away,
                    self.arrived_after_theft,
                    self.heard_malaina,
                )
            ),
            "not an observed verdict",
        )
        require(
            self.carried_away is True or self.arrived_after_theft is None,
            "did not enter pursuit",
        )
        require(
            self.carried_away is not True
            or not (self.defeated_here or self.secured_rod),
            "duplicated artifact or enemy",
        )

    @property
    def prevented(self):
        return (
            self.carried_away is False
            and self.defeated_here
            and self.secured_rod
            and self.location_heard
        )

    def measure(self, allow_early=False):
        require(type(allow_early) is bool, "select a fixed treatment")
        goal = active.current(18, "4E")
        if self.carried_away is True:
            first = self.arrived_after_theft
        elif allow_early and self.prevented:
            first = True
        else:
            # No claim for the conditional incident. Neither defeat nor full success.
            return None
        return goal.value({"pursuit": first, "secret": self.heard_malaina})


def connect(state, *, previous, received):
    """Use only a paid, continuous arrival at the originally scheduled level 19 start."""
    if state.carried_away is not True or state.arrived_after_theft is not True:
        require(previous is None and received is None, "invented link")
        return None
    require(
        previous
        and previous.continuous
        and previous.level == 18
        and previous.key == "4E",
        "unverified arrival",
    )
    return active.continuity_start.begin(
        active.continuity_start.catalogue()["4E", 19],
        previous.party,
        previous.grid,
        previous.seed,
        previous=previous,
        received=received,
        advance=True,
    )


def receipt_tests():
    # Truth cases only; none establishes how often the party is present or wins.
    conditions = {
        "not-yet": (None, None, False, False, False, None),
        "only-keep": (False, None, False, True, False, None),
        "enemy-fled": (False, None, False, True, True, False),
        "did-not-hear": (False, None, True, True, False, None),
        "missing-rod": (False, None, True, False, True, True),
        "early": (False, None, True, True, True, False),
        "early-secret": (False, None, True, True, True, True),
        "early-uncertain-secret": (False, None, True, True, True, None),
        "pursuit": (True, True, False, False, False, False),
        "pursuit-secret": (True, True, False, False, False, True),
        "still-following": (True, None, False, False, False, True),
        "confirmed-lost": (True, False, False, False, False, True),
    }
    out = []
    for label, params in conditions.items():
        state = Sanctuary(*params)
        a, b = state.measure(), state.measure(True)
        out.append(
            {
                "case": label,
                "stolen": params[0] if params[0] is not None else "unresolved",
                "defeated": params[2],
                "retained": params[3],
                "informed": params[4],
                "secret": params[-1] if params[-1] is not None else "unresolved",
                "ridge": params[1]
                if params[1] is not None
                else ("unresolved" if state.carried_away else "not-entered"),
                "oldLow": a.low if a else "",
                "oldHigh": a.high if a else "",
                "alternateLow": b.low if b else "",
                "alternateHigh": b.high if b else "",
                "proceed19": bool(state.arrived_after_theft),
                "automatic19": 0,
                "rankEligible": False,
            }
        )
    return out


def scope():
    paper = json.loads((PRIOR / "audit.json").read_bytes())
    require(paper["rankEligible"] is False, "not formal")

    def table(key):
        [(n, h)] = [(n, h) for f, n, h in paper["tables"] if f == key]
        path = PRIOR / key
        result = data(path)
        require(
            sha(path.read_bytes()) == h and len(result) == n, "different prior input"
        )
        return result

    old = [v for v in table("incoming.csv.gz") if v["cohort"] == "same"]
    links = table("handoff.csv.gz")
    receipts = {q["key"]: q for q in table("tape.csv.gz")}
    seen = set()
    buckets = defaultdict(Counter)
    founders = defaultdict(set)
    for row, link in zip(old, links, strict=True):
        require(
            all(
                row[k] == link[k]
                for k in ("mode", "second", "plan", "seed", "phase", "at")
            )
            and row["arrival"] == link["arrived"]
            and row["rest"] == "0",
            "unmatched hot start",
        )
        a = int(link["arrived"])
        require(
            a in (0, 1)
            and int(row["lost"]) == 1 - a
            and bool(link["proof"]) == bool(a),
            "invalid receipt",
        )
        for treatment in ("current", "wounds", "legacy"):
            token = link[treatment]
            require(bool(token) == bool(a), "unvisited encounter was awarded")
            u = v = 0
            if a:
                q = receipts[token]
                require(
                    q["policy"] == treatment and q["seed"] == row["seed"],
                    "reused charge",
                )
                seen.add(token)
                u, v = int(q["spoke"]), int(q["after"])
            for wave in ("all", "a" if int(row["seed"]) < 90000000 else "b"):
                idx = row["mode"], row["second"], row["plan"], treatment, wave
                buckets[idx].update(
                    cases=1, reached=a, held=1 - a, heard=u, heardAfter=v
                )
                founders[idx].add(row["seed"])
    require(
        seen == set(receipts) and len(links) == 7680 and len(receipts) == 1030,
        "other downstream evidence",
    )
    rows = []
    for idx, amount in sorted(buckets.items()):
        n = len(founders[idx])
        require(
            n == (64 if idx[-1] == "all" else 32)
            and n * 5 == amount["cases"]
            and amount["heard"] <= amount["heardAfter"] <= amount["reached"],
            "not a full paired block",
        )
        rows.append(
            dict(zip(("grid", "position", "plan", "state", "wave"), idx, strict=True))
            | {"starts": n, **dict(amount), "earlyTested": False, "rankEligible": False}
        )
    return rows


def limits():
    # Theoretical exposure, not EV or a prediction about the frequency of early success.
    rows = []
    for n, part in [(18, "pursuit"), (18, "secret"), (19, "location"), (19, "Miska")]:
        price = dict(active.current(n, "4E").parts)[part]
        value = price * active.budget(n, "4E")
        for ratio in (F(0), F(1, 100), F(1, 10), F(1, 2), F(1)):
            rows.append(
                {
                    "level": n,
                    "part": part,
                    "fraction": ratio,
                    "weight": price,
                    "oneTeamChange": ratio * value,
                    "treatment": "exposure-only",
                    "rankEligible": False,
                }
            )
    return rows
